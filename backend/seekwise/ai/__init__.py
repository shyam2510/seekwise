"""Bring-your-own-AI connector.

Every call goes through `AIClient.json()`, which:
  1. checks the daily token budget before spending anything,
  2. calls the provider the user picked (cloud or local),
  3. validates that the answer is JSON with the keys we need, retrying once,
  4. logs feature, model, tokens and estimated cost to the `ai_calls` table.

With provider "demo" no AI is called: each feature supplies a rule-based fallback,
so the whole app can be tried without any key.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Callable

import httpx

from ..config import DEFAULT_AI, PROVIDER_DEFAULTS, get_secret
from ..db import Database, now_iso, today


class AIError(RuntimeError):
    pass


class BudgetExceeded(AIError):
    pass


class NotConfigured(AIError):
    pass


@dataclass
class RawResult:
    text: str
    tokens_in: int
    tokens_out: int


def _approx_tokens(s: str) -> int:
    return max(1, len(s) // 4)


def extract_json(text: str) -> Any:
    """Pull the first JSON object or array out of a model answer (handles ``` fences and chatter)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try:
        return json.loads(t)
    except Exception:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start = t.find(open_c)
        end = t.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(t[start : end + 1])
            except Exception:
                continue
    raise AIError("The model did not return valid JSON")


class AIClient:
    def __init__(self, db: Database, transport: httpx.BaseTransport | None = None):
        self.db = db
        self._transport = transport  # tests inject a mock transport

    # ---------- settings ----------
    @property
    def cfg(self) -> dict[str, Any]:
        cfg = {**DEFAULT_AI, **(self.db.get_setting("ai", {}) or {})}
        defaults = PROVIDER_DEFAULTS.get(cfg["provider"], {})
        for k in ("base_url", "model_fast", "model_write"):
            if not cfg.get(k):
                cfg[k] = defaults.get(k, "")
        return cfg

    @property
    def is_demo(self) -> bool:
        return self.cfg["provider"] == "demo"

    def used_today(self) -> int:
        row = self.db.one("SELECT COALESCE(SUM(tokens_in + tokens_out), 0) AS t FROM ai_calls WHERE day = ?", (today(),))
        return int(row["t"])

    def budget_left(self) -> int:
        return int(self.cfg["daily_token_budget"]) - self.used_today()

    # ---------- main entry ----------
    def json(
        self,
        feature: str,
        system: str,
        prompt: str,
        *,
        required: list[str],
        kind: str = "fast",
        job_id: int | None = None,
        demo: Callable[[], dict] | None = None,
        max_tokens: int = 1200,
    ) -> dict:
        if self.is_demo:
            if demo is None:
                raise NotConfigured("This needs an AI provider. Pick one in Settings.")
            return demo()

        cfg = self.cfg
        if self.budget_left() <= 0:
            raise BudgetExceeded(f"Daily token budget of {cfg['daily_token_budget']:,} reached. The agent pauses until tomorrow.")

        model = cfg["model_write"] if kind == "write" else cfg["model_fast"]
        sys_msg = system + "\nAnswer with one JSON object only. No prose, no code fences."
        last_err: Exception | None = None
        user_msg = prompt
        for attempt in range(2):
            raw = self._call(cfg, model, sys_msg, user_msg, max_tokens)
            ok = True
            try:
                data = extract_json(raw.text)
                if not isinstance(data, dict):
                    raise AIError("Expected a JSON object")
                missing = [k for k in required if k not in data]
                if missing:
                    raise AIError(f"Missing keys: {', '.join(missing)}")
            except AIError as e:
                ok, last_err = False, e
            self._log(feature, cfg, model, raw, job_id, ok)
            if ok:
                return data
            user_msg = f"{prompt}\n\nYour previous answer was not valid ({last_err}). Return only the JSON object with keys: {', '.join(required)}."
        raise AIError(f"{feature}: the model's answer could not be used ({last_err}). A stronger model may help.")

    def ping(self) -> dict:
        """Cheap connection test used by Settings."""
        if self.is_demo:
            return {"ok": True, "message": "Demo mode: rule-based, no AI calls, no cost."}
        cfg = self.cfg
        raw = self._call(cfg, cfg["model_fast"], "Reply with the JSON {\"ok\": true}.", "ping", 20)
        self._log("Connection test", cfg, cfg["model_fast"], raw, None, True)
        return {"ok": True, "message": f"Connected to {cfg['provider']} ({cfg['model_fast']})."}

    # ---------- logging ----------
    def _log(self, feature: str, cfg: dict, model: str, raw: RawResult, job_id: int | None, ok: bool) -> None:
        cost_usd = raw.tokens_in / 1e6 * float(cfg["price_in_per_mtok_usd"]) + raw.tokens_out / 1e6 * float(cfg["price_out_per_mtok_usd"])
        self.db.execute(
            "INSERT INTO ai_calls(ts, day, feature, provider, model, tokens_in, tokens_out, cost_inr, job_id, ok) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (now_iso(), today(), feature, cfg["provider"], model, raw.tokens_in, raw.tokens_out, round(cost_usd * float(cfg["usd_to_inr"]), 4), job_id, int(ok)),
        )

    # ---------- providers ----------
    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=httpx.Timeout(90.0, connect=10.0), transport=self._transport)

    def _call(self, cfg: dict, model: str, system: str, prompt: str, max_tokens: int) -> RawResult:
        provider = cfg["provider"]
        key = get_secret("ai_api_key") or ""
        base = cfg["base_url"].rstrip("/")
        if provider in ("openai", "gemini", "claude") and not key:
            raise NotConfigured(f"Add your {provider} API key in Settings.")
        try:
            with self._client() as c:
                if provider == "gemini":
                    return self._gemini(c, base, key, model, system, prompt, max_tokens)
                if provider == "claude":
                    return self._claude(c, base, key, model, system, prompt, max_tokens)
                return self._openai_compatible(c, base, key, model, system, prompt, max_tokens, json_mode=(provider == "openai"))
        except httpx.HTTPStatusError as e:
            body = e.response.text[:300]
            raise AIError(f"{provider} answered {e.response.status_code}: {body}") from e
        except httpx.HTTPError as e:
            hint = " Is the local model server running?" if provider in ("ollama", "lmstudio") else ""
            raise AIError(f"Could not reach {provider} at {base}.{hint} ({e})") from e

    @staticmethod
    def _openai_compatible(c, base, key, model, system, prompt, max_tokens, json_mode) -> RawResult:
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        r = c.post(f"{base}/chat/completions", json=body, headers=headers)
        r.raise_for_status()
        d = r.json()
        text = d["choices"][0]["message"]["content"] or ""
        u = d.get("usage") or {}
        return RawResult(text, u.get("prompt_tokens") or _approx_tokens(system + prompt), u.get("completion_tokens") or _approx_tokens(text))

    @staticmethod
    def _gemini(c, base, key, model, system, prompt, max_tokens) -> RawResult:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens, "responseMimeType": "application/json"},
        }
        r = c.post(f"{base}/models/{model}:generateContent", json=body, headers={"x-goog-api-key": key})
        r.raise_for_status()
        d = r.json()
        parts = d.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts)
        u = d.get("usageMetadata") or {}
        return RawResult(text, u.get("promptTokenCount") or _approx_tokens(system + prompt), u.get("candidatesTokenCount") or _approx_tokens(text))

    @staticmethod
    def _claude(c, base, key, model, system, prompt, max_tokens) -> RawResult:
        body = {"model": model, "max_tokens": max_tokens, "temperature": 0.2, "system": system, "messages": [{"role": "user", "content": prompt}]}
        r = c.post(f"{base}/messages", json=body, headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
        r.raise_for_status()
        d = r.json()
        text = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
        u = d.get("usage") or {}
        return RawResult(text, u.get("input_tokens") or _approx_tokens(system + prompt), u.get("output_tokens") or _approx_tokens(text))
