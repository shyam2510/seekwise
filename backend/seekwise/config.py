"""Paths, default settings and secret storage."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]          # project root
FRONTEND_DIR = ROOT / "frontend"
DATA_DIR = Path(os.environ.get("SEEKWISE_DATA", ROOT / "data"))
DB_PATH = DATA_DIR / "seekwise.db"

DEFAULT_PREFERENCES: dict[str, Any] = {
    "roles": [],                       # what the user says they want, e.g. ["QA engineer", "manual testing"]
    "cities": [],                      # e.g. ["Bengaluru", "Chennai", "Remote"]
    "expected_ctc_lpa": None,          # lower bound of expectation, lakhs per annum
    "notice_days": None,
    "experience_years": None,
    "company_types": ["Any"],
    "blacklist": [],
    "country": "in",                   # Adzuna country code; "de" for Germany
    "goal_mode": "pick",               # pick | apply | exceptional
    "goal_target": 5,
    "schedule_enabled": False,         # nothing runs on its own until the user chooses a schedule
    "run_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    "run_time": "07:30",
    "notify": False,                   # desktop notification after a run, while the dashboard is open
    "min_score": 70,                   # what counts as a strong match
    "ai_mode": "api",   # "api": Seekwise calls the AI with a key; "mcp": the user's AI app calls Seekwise
    "job_sites": ["Company career pages"],   # where the AI searches; job boards are link-only (sources/sites.py)
    "posted_within_days": 30,          # only jobs posted in the last 1, 7 or 30 days
}

DEFAULT_AI: dict[str, Any] = {
    "provider": "demo",                # demo | openai | gemini | claude | ollama | lmstudio | custom
    "base_url": "",                    # for ollama / lmstudio / any OpenAI-compatible endpoint
    "model_fast": "",                  # scoring
    "model_write": "",                 # resumes and messages
    "daily_token_budget": 50000,
    "price_in_per_mtok_usd": 0.0,      # user-editable price list for the cost estimate
    "price_out_per_mtok_usd": 0.0,
    "usd_to_inr": 84.0,
}

DEFAULT_SOURCES: dict[str, Any] = {
    "email": {"enabled": False, "host": "imap.gmail.com", "user": "", "days": 14},
}

PROVIDER_DEFAULTS = {
    "openai": {"base_url": "https://api.openai.com/v1", "model_fast": "gpt-4o-mini", "model_write": "gpt-4o"},
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta", "model_fast": "gemini-2.0-flash", "model_write": "gemini-2.0-flash"},
    "claude": {"base_url": "https://api.anthropic.com/v1", "model_fast": "claude-haiku-4-5", "model_write": "claude-sonnet-4-5"},
    "ollama": {"base_url": "http://localhost:11434/v1", "model_fast": "llama3.1:8b", "model_write": "llama3.1:8b"},
    "lmstudio": {"base_url": "http://localhost:1234/v1", "model_fast": "local-model", "model_write": "local-model"},
    "custom": {"base_url": "", "model_fast": "", "model_write": ""},
    "demo": {"base_url": "", "model_fast": "demo-rules", "model_write": "demo-rules"},
}


# ---------- secrets: OS keychain first, local file as a fallback ----------
_SERVICE = "seekwise"
_FALLBACK = DATA_DIR / "secrets.json"


def _keyring():
    if os.environ.get("SEEKWISE_NO_KEYRING"):
        return None
    try:
        import keyring
        from keyring.backends import fail
        if isinstance(keyring.get_keyring(), fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def set_secret(name: str, value: str | None) -> str:
    """Store a secret. Returns where it went: 'keychain' or 'file'."""
    kr = _keyring()
    if kr:
        try:
            if value:
                kr.set_password(_SERVICE, name, value)
            else:
                try:
                    kr.delete_password(_SERVICE, name)
                except Exception:
                    pass
            return "keychain"
        except Exception:
            pass
    data = _read_fallback()
    if value:
        data[name] = value
    else:
        data.pop(name, None)
    _FALLBACK.parent.mkdir(parents=True, exist_ok=True)
    _FALLBACK.write_text(json.dumps(data), encoding="utf-8")
    try:
        os.chmod(_FALLBACK, 0o600)   # only this user can read it (no effect on Windows, where the user folder is already private)
    except OSError:
        pass
    return "file"


def get_secret(name: str) -> str | None:
    env = os.environ.get(f"SEEKWISE_{name.upper()}")
    if env:
        return env
    kr = _keyring()
    if kr:
        try:
            v = kr.get_password(_SERVICE, name)
            if v:
                return v
        except Exception:
            pass
    return _read_fallback().get(name)


def _read_fallback() -> dict[str, str]:
    try:
        return json.loads(_FALLBACK.read_text(encoding="utf-8"))
    except Exception:
        return {}
