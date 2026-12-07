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


def version_of(name: str) -> float:
    """First version number in a model name: gemini-2.5-flash -> 2.5, gpt-4o-mini -> 4, claude-sonnet-4-5 -> 4.5."""
    m = re.search(r"(\d+)(?:[.-](\d)(?!\d))?", name)
    return float(f"{m.group(1)}.{m.group(2) or 0}") if m else 0.0


def natural_key(name: str):
    """Sort 'gemini-2.10' after 'gemini-2.9' (numbers compared as numbers)."""
    return [(1, int(t), "") if t.isdigit() else (0, 0, t) for t in re.split(r"(\d+)", name.lower())]


class BudgetExceeded(AIError):
    pass


class NotConfigured(AIError):
    pass


def quota_details(response: httpx.Response) -> str:
    """Pull the useful part out of a 429: which quota, and when it resets."""
    try:
        err = response.json().get("error", {})
    except Exception:
        return response.text[:200]
    bits = []
    for d in err.get("details", []) or []:
        for v in d.get("violations", []) or []:
            q = v.get("quotaId") or v.get("quotaMetric")
            if q and q not in bits:
                bits.append(q)
        if d.get("retryDelay"):
            bits.append(f"retry after {d['retryDelay']}")
    return "; ".join(bits) or (err.get("message") or "")[:200]


class QuotaError(AIError):
    def __init__(self, provider: str, model: str, details: str):
        self.details = details
        free_search = "search" in details.lower() or "grounding" in details.lower()
        hint = ("Google's free tier doesn't include web search for this model, or today's free searches are used up. "
                "Wait until tomorrow, or turn on billing for your key in Google AI Studio (searches then have a free daily allowance)."
                if provider == "gemini" and (free_search or "free_tier" in details.lower() or "freetier" in details.lower())
                else "The provider's limit for this key is reached. Wait a while or check your plan.")
        super().__init__(f"{provider} said the quota for {model} is used up. {hint} (Details: {details})")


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
            try:
                raw = self._call(cfg, model, sys_msg, user_msg, max_tokens)
            except AIError as e:
                if attempt == 0 and re.search(r"answered 404|not found|does not exist|model_not_found|is not supported", str(e), re.I):
                    cfg = self.auto_models()  # the model was retired: pick today's models and try again
                    model = cfg["model_write"] if kind == "write" else cfg["model_fast"]
                    raw = self._call(cfg, model, sys_msg, user_msg, max_tokens)
                else:
                    raise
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
        raw = self._call(cfg, cfg["model_fast"], "Reply with the JSON {\"ok\": true}.", "ping", 64)
        self._log("Connection test", cfg, cfg["model_fast"], raw, None, True)
        return {"ok": True, "message": f"Connected to {cfg['provider']} ({cfg['model_fast']})."}

    # ---------- web search through the user's AI ----------
    SEARCH_PROVIDERS = ("gemini", "openai", "claude")

    @property
    def can_search(self) -> bool:
        return self.cfg["provider"] in self.SEARCH_PROVIDERS

    def web_search(self, feature: str, prompt: str) -> tuple[str, list[str]]:
        """Ask the AI to search the web (Gemini: Google Search grounding; OpenAI and Claude: their web search tool).
        Returns the answer text and the source URLs the provider reports. Budgeted and logged like every other call."""
        cfg = self.cfg
        if not self.can_search:
            raise NotConfigured("Searching the web for jobs needs Gemini, OpenAI or Claude. Pick one in Settings.")
        if self.budget_left() <= 0:
            raise BudgetExceeded(f"Daily token budget of {cfg['daily_token_budget']:,} reached. The agent pauses until tomorrow.")
        key = get_secret("ai_api_key") or ""
        if not key:
            raise NotConfigured(f"Add your {cfg['provider']} API key in Settings.")
        base, model, provider = cfg["base_url"].rstrip("/"), cfg["model_fast"], cfg["provider"]
        try:
            with httpx.Client(timeout=httpx.Timeout(180.0, connect=10.0), transport=self._transport) as c:
                if provider == "gemini":
                    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "tools": [{"google_search": {}}],
                            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 8192}}
                    r = c.post(f"{base}/models/{model}:generateContent", json=body, headers={"x-goog-api-key": key})
                    r.raise_for_status()
                    d = r.json()
                    cand = (d.get("candidates") or [{}])[0]
                    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
                    urls = [ch.get("web", {}).get("uri") for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks", [])]
                    u = d.get("usageMetadata") or {}
                    raw = RawResult(text, u.get("promptTokenCount") or _approx_tokens(prompt), (u.get("candidatesTokenCount") or 0) + (u.get("thoughtsTokenCount") or 0) or _approx_tokens(text))
                elif provider == "openai":
                    r = c.post(f"{base}/responses", json={"model": model, "input": prompt, "tools": [{"type": "web_search"}]}, headers={"Authorization": f"Bearer {key}"})
                    r.raise_for_status()
                    d = r.json()
                    text, urls = "", []
                    for item in d.get("output", []):
                        for part in item.get("content", []) or []:
                            if part.get("type") == "output_text":
                                text += part.get("text", "")
                                urls += [a.get("url") for a in part.get("annotations", []) if a.get("url")]
                    u = d.get("usage") or {}
                    raw = RawResult(text, u.get("input_tokens") or _approx_tokens(prompt), u.get("output_tokens") or _approx_tokens(text))
                else:  # claude
                    body = {"model": model, "max_tokens": 4096, "messages": [{"role": "user", "content": prompt}],
                            "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": 5}]}
                    r = c.post(f"{base}/messages", json=body, headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
                    r.raise_for_status()
                    d = r.json()
                    text = "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
                    urls = [res.get("url") for b in d.get("content", []) if b.get("type") == "web_search_tool_result"
                            for res in (b.get("content") or []) if isinstance(res, dict) and res.get("url")]
                    u = d.get("usage") or {}
                    raw = RawResult(text, u.get("input_tokens") or _approx_tokens(prompt), u.get("output_tokens") or _approx_tokens(text))
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                raise QuotaError(provider, model, quota_details(e.response)) from e
            raise AIError(f"{provider} web search answered {e.response.status_code}: {e.response.text[:200]}") from e
        except httpx.HTTPError as e:
            raise AIError(f"Couldn't reach {provider} for the web search ({e.__class__.__name__}).") from e
        self._log(feature, cfg, model, raw, None, bool(raw.text))
        return raw.text, [x for x in urls if x]

    def web_search_any(self, feature: str, prompt: str) -> tuple[str, list[str]]:
        """web_search, but when the provider says a model's quota is used up, try its other fast models once."""
        try:
            return self.web_search(feature, prompt)
        except QuotaError as first:
            tried = {self.cfg["model_fast"]}
            try:
                others = [m["id"] for m in self.list_models(self.cfg["provider"])["models"] if m["fast"] and not m["pricey"] and m["id"] not in tried]
            except AIError:
                others = []
            saved = {**DEFAULT_AI, **(self.db.get_setting("ai") or {})}
            for alt in others[:3]:
                try:
                    self.db.set_setting("ai", {**saved, "model_fast": alt})
                    result = self.web_search(feature, prompt)
                    return result  # keep the model that works
                except QuotaError:
                    continue
                except AIError:
                    continue
            self.db.set_setting("ai", saved)
            raise first

    # ---------- available models (for the Settings drop-downs) ----------
    FAST_HINTS = ("flash", "mini", "haiku", "nano", "lite", "small", "8b", "7b", "3b")
    SKIP_HINTS = ("lyria", "music", "robotics", "native-audio", "-live", "nano-banana", "codex", "instruct", "gpt-3.5", "chatgpt", "deep-research", "guard", "embed", "embedding", "tts", "audio", "image", "imagen", "veo", "whisper", "dall-e", "moderation",
                  "realtime", "transcribe", "search", "aqa", "learnlm", "vision-preview", "babbage", "davinci", "computer-use")

    def list_models(self, provider: str, api_key: str | None = None, base_url: str | None = None) -> dict:
        """Ask the provider which models this key can use. Free; no tokens are spent."""
        if provider == "demo":
            return {"ok": True, "models": []}
        defaults = PROVIDER_DEFAULTS.get(provider, {})
        base = (base_url or "").strip().rstrip("/") or defaults.get("base_url", "")
        key = (api_key or "").strip() or get_secret("ai_api_key") or ""
        if provider in ("openai", "gemini", "claude") and not key:
            raise NotConfigured("Paste your API key first, then load the models.")
        try:
            with self._client() as c:
                if provider == "gemini":
                    names, token = [], None
                    for _ in range(5):
                        params = {"pageSize": 200, **({"pageToken": token} if token else {})}
                        r = c.get(f"{base}/models", params=params, headers={"x-goog-api-key": key})
                        r.raise_for_status()
                        d = r.json()
                        for m in d.get("models", []):
                            n = m["name"].split("/", 1)[-1]
                            # Gemini text models only: Lyria (music), Imagen, Veo and similar also answer generateContent
                            if "generateContent" in (m.get("supportedGenerationMethods") or []) and n.startswith("gemini-"):
                                names.append(n)
                        token = d.get("nextPageToken")
                        if not token:
                            break
                elif provider == "claude":
                    r = c.get(f"{base}/models", params={"limit": 100}, headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
                    r.raise_for_status()
                    names = [m["id"] for m in r.json().get("data", [])]
                elif provider == "ollama" and "/v1" in base:
                    r = c.get(base.replace("/v1", "") + "/api/tags")
                    r.raise_for_status()
                    names = [m["name"] for m in r.json().get("models", [])]
                else:  # OpenAI, LM Studio, any OpenAI-compatible server
                    r = c.get(f"{base}/models", headers={"Authorization": f"Bearer {key}"} if key else {})
                    r.raise_for_status()
                    names = [m["id"] for m in r.json().get("data", [])]
        except httpx.HTTPStatusError as e:
            code = e.response.status_code
            if code in (400, 401, 403):
                raise AIError("The key was refused. Check that you copied the whole key.") from e
            raise AIError(f"{provider} answered {code} when asked for its models.") from e
        except httpx.HTTPError as e:
            hint = " Is the app running?" if provider in ("ollama", "lmstudio") else " Check your internet connection."
            raise AIError(f"Couldn't reach {provider}.{hint}") from e

        names = [n for n in dict.fromkeys(names) if n and not any(h in n.lower() for h in self.SKIP_HINTS)]
        # drop dated snapshots (gpt-4o-2024-08-06) when the plain alias is also offered
        plain = set(names)
        names = [n for n in names if not (re.search(r"-\d{4}-?\d{2}-?\d{2}$", n) and re.sub(r"-\d{4}-?\d{2}-?\d{2}$", "", n) in plain)]
        names.sort(key=lambda n: (version_of(n), natural_key(n)), reverse=True)

        def has(n: str, hints) -> bool:  # whole-word match, so "gemini" does not count as "mini"
            return any(re.search(rf"(?<![a-z]){re.escape(h)}(?![a-z])", n.lower()) for h in hints)
        models = [{"id": n, "fast": has(n, self.FAST_HINTS), "preview": has(n, ("preview", "exp", "experimental", "latest")),
                   "pricey": provider == "openai" and has(n, ("pro",))} for n in names]
        return {"ok": True, "models": models}

    def pick_models(self, provider: str, api_key: str | None = None, base_url: str | None = None, verify: bool = True) -> tuple[str, str]:
        """Choose a fast model for scoring and a stronger one for writing, from what the provider offers today.
        Each choice is checked with a tiny real request, so a model that can't write text is never picked."""
        models = [m for m in self.list_models(provider, api_key, base_url)["models"] if not m["pricey"]]
        if not models:
            raise AIError(f"{provider} offered no text models for this key." + (" Pull one first, e.g. ollama pull llama3.1:8b" if provider == "ollama" else ""))
        stable = [m for m in models if not m["preview"]] or models
        fast = [m for m in stable if m["fast"]]
        fast_full = [m for m in fast if not re.search(r"(?<![a-z])(lite|nano)(?![a-z])", m["id"].lower())] or fast
        strong = [m for m in stable if not m["fast"]]

        cfg = {**self.cfg, "provider": provider}
        if base_url:
            cfg["base_url"] = base_url
        elif cfg.get("provider") != (self.db.get_setting("ai") or {}).get("provider"):
            cfg["base_url"] = PROVIDER_DEFAULTS.get(provider, {}).get("base_url", "")
        tried: dict[str, bool] = {}
        errors: list[str] = []

        def works(model_id: str) -> bool:
            if not verify:
                return True
            if model_id not in tried:
                try:
                    raw = self._call(cfg, model_id, "Reply with the JSON {\"ok\": true}.", "ping", 64, api_key=api_key)
                    tried[model_id] = True
                    self._log("Model check", cfg, model_id, raw, None, True)
                except AIError as e:
                    tried[model_id] = False
                    errors.append(f"{model_id}: {e}")
            return tried[model_id]

        def first_working(*groups) -> str | None:
            for group in groups:
                for m in group[:3]:
                    if works(m["id"]):
                        return m["id"]
            return None

        pick_fast = first_working(fast_full, fast, stable)
        if not pick_fast:
            raise AIError("None of the offered models answered a test request. " + (errors[0][:220] if errors else "Check the key, or try again in a minute."))
        pick_write = first_working(strong, [m for m in fast_full if m["id"] == pick_fast]) or pick_fast
        return pick_fast, pick_write

    def auto_models(self) -> dict:
        """Pick models for the saved provider and store them. Falls back to the built-in defaults if listing fails."""
        cur = {**DEFAULT_AI, **(self.db.get_setting("ai") or {})}
        if cur["provider"] == "demo":
            return cur
        try:
            fast, write = self.pick_models(cur["provider"], None, cur.get("base_url") or None)
        except AIError:
            d = PROVIDER_DEFAULTS.get(cur["provider"], {})
            fast, write = cur.get("model_fast") or d.get("model_fast", ""), cur.get("model_write") or d.get("model_write", "")
        cur.update(model_fast=fast, model_write=write)
        self.db.set_setting("ai", cur)
        return self.cfg  # with the provider's address filled in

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

    def _call(self, cfg: dict, model: str, system: str, prompt: str, max_tokens: int, api_key: str | None = None) -> RawResult:
        provider = cfg["provider"]
        key = (api_key or "").strip() or get_secret("ai_api_key") or ""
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
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": max(max_tokens * 4, 4096), "responseMimeType": "application/json"},
        }
        r = c.post(f"{base}/models/{model}:generateContent", json=body, headers={"x-goog-api-key": key})
        r.raise_for_status()
        d = r.json()
        parts = d.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts)
        if not text:
            reason = d.get("candidates", [{}])[0].get("finishReason") or (d.get("promptFeedback") or {}).get("blockReason") or "no text"
            raise AIError(f"gemini returned no text ({reason}).")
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
