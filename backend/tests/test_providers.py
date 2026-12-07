"""Each provider's request/response shape, and a full run with a (fake) real AI."""
import json

import httpx
import pytest

import conftest
from conftest import RESUME, FakeOpenAI
from seekwise import pipeline, profile, tailor, outreach
from seekwise.ai import AIClient
from seekwise.config import set_secret
from seekwise.db import Database


def test_gemini_and_claude_shapes(tmp_data):
    db = Database(tmp_data / "p.db")
    set_secret("ai_api_key", "k")
    seen = {}

    def handler(req: httpx.Request):
        seen["url"], seen["headers"], seen["body"] = str(req.url), req.headers, json.loads(req.content)
        if "generativelanguage" in seen["url"]:
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"message": "hi"}'}]}}], "usageMetadata": {"promptTokenCount": 11, "candidatesTokenCount": 4}})
        return httpx.Response(200, json={"content": [{"type": "text", "text": '{"message": "hi"}'}], "usage": {"input_tokens": 12, "output_tokens": 5}})

    ai = AIClient(db, transport=httpx.MockTransport(handler))
    db.set_setting("ai", {"provider": "gemini"})
    assert ai.json("Drift suggestions", "s", "p", required=["message"]) == {"message": "hi"}
    assert ":generateContent" in seen["url"] and seen["headers"]["x-goog-api-key"] == "k"
    db.set_setting("ai", {"provider": "claude"})
    ai.json("Drift suggestions", "s", "p", required=["message"])
    assert seen["url"].endswith("/v1/messages") and seen["headers"]["anthropic-version"] and seen["body"]["system"]
    rows = db.query("SELECT provider, tokens_in, tokens_out FROM ai_calls ORDER BY id")
    assert [(r["provider"], r["tokens_in"], r["tokens_out"]) for r in rows] == [("gemini", 11, 4), ("claude", 12, 5)]


def test_local_model_needs_no_key(tmp_data):
    db = Database(tmp_data / "l.db")
    seen = {}

    def handler(req):
        seen["url"], seen["auth"] = str(req.url), req.headers.get("authorization")
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"message": "ok"}'}}]})  # no usage block

    ai = AIClient(db, transport=httpx.MockTransport(handler))
    db.set_setting("ai", {"provider": "ollama"})
    ai.json("Drift suggestions", "s", "p", required=["message"])
    assert seen["url"] == "http://localhost:11434/v1/chat/completions" and seen["auth"] is None
    assert db.one("SELECT tokens_in FROM ai_calls")["tokens_in"] > 0  # estimated when the server reports none


def test_outreach_limit_is_enforced_even_if_the_model_ignores_it(tmp_data):
    db = Database(tmp_data / "f.db")
    db.set_setting("ai", {"provider": "demo"})
    profile.build_profile(db, AIClient(db), RESUME)
    fake = FakeOpenAI({"LinkedIn messages": {"text": "x" * 400}})
    ai = AIClient(db, transport=httpx.MockTransport(fake))
    db.set_setting("ai", {"provider": "openai", "daily_token_budget": 100000})
    set_secret("ai_api_key", "sk")
    jid = db.execute("INSERT INTO jobs(fingerprint, source, title, company, found_at, last_seen_at) VALUES ('f','t','QA','Co','x','x')")
    assert len(outreach.draft(db, ai, jid)["text"]) <= 200
