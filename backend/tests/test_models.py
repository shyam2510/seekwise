import httpx
import pytest

from seekwise.ai import AIClient, AIError
from seekwise.db import Database


def client(tmp_data, handler):
    return AIClient(Database(tmp_data / "m.db"), transport=httpx.MockTransport(handler))


def test_gemini_models_are_filtered_to_text_models(tmp_data):
    def h(req):
        assert req.headers["x-goog-api-key"] == "k"
        return httpx.Response(200, json={"models": [
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/imagen-3", "supportedGenerationMethods": ["predict"]},
        ]})
    res = client(tmp_data, h).list_models("gemini", "k")  # imagen/embedding dropped
    ids = [m["id"] for m in res["models"]]
    assert ids == ["gemini-2.5-pro", "gemini-2.5-flash"]
    assert [m["fast"] for m in res["models"]] == [False, True]


def test_ollama_lists_installed_models(tmp_data):
    def h(req):
        assert str(req.url) == "http://localhost:11434/api/tags"
        return httpx.Response(200, json={"models": [{"name": "llama3.1:8b"}, {"name": "qwen2.5:14b"}]})
    assert {m["id"] for m in client(tmp_data, h).list_models("ollama")["models"]} == {"llama3.1:8b", "qwen2.5:14b"}


def test_bad_key_gives_a_plain_message(tmp_data):
    with pytest.raises(AIError, match="key was refused"):
        client(tmp_data, lambda r: httpx.Response(401)).list_models("openai", "bad")


def test_picks_fast_and_strong_models_automatically(tmp_data):
    def h(req):
        return httpx.Response(200, json={"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]} for n in
            ["gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.5-pro", "gemini-3-pro-preview"]]})
    assert client(tmp_data, h).pick_models("gemini", "k", verify=False) == ("gemini-2.5-flash", "gemini-2.5-pro")


def test_openai_skips_snapshots_and_pro(tmp_data):
    def h(req):
        return httpx.Response(200, json={"data": [{"id": n} for n in
            ["gpt-4o", "gpt-4o-2024-08-06", "gpt-4o-mini", "o1-pro", "text-embedding-3-small", "gpt-3.5-turbo"]]})
    assert client(tmp_data, h).pick_models("openai", "k", verify=False) == ("gpt-4o-mini", "gpt-4o")


def test_retired_model_is_replaced_and_retried(tmp_data):
    from seekwise.config import set_secret
    calls = []

    def h(req):
        if req.method == "GET":
            return httpx.Response(200, json={"models": [{"name": "models/gemini-9-flash", "supportedGenerationMethods": ["generateContent"]}]})
        calls.append(str(req.url))
        if "gemini-old" in str(req.url):
            return httpx.Response(404, json={"error": {"message": "models/gemini-old is not found"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"message": "ok"}'}]}}]})
    ai = client(tmp_data, h)
    ai.db.set_setting("ai", {"provider": "gemini", "model_fast": "gemini-old", "model_write": "gemini-old"})
    set_secret("ai_api_key", "k")
    assert ai.json("Drift suggestions", "s", "p", required=["message"]) == {"message": "ok"}
    assert "gemini-9-flash" in calls[-1] and ai.cfg["model_fast"] == "gemini-9-flash"


def test_music_and_odd_models_are_never_picked_and_choices_are_checked(tmp_data):
    listed = ["gemini-omni-1.2-flash", "lyria-3.5", "gemini-3.8-flash", "gemini-3.5-pro", "imagen-4", "gemini-3.5-pro-tts"]
    posted = []

    def h(req):
        if req.method == "GET":
            return httpx.Response(200, json={"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]} for n in listed]})
        model = str(req.url).split("/models/")[1].split(":")[0]
        posted.append(model)
        if model == "gemini-3.5-pro":
            return httpx.Response(400, json={"error": {"message": "not available on free tier"}})
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]})
    fast, write = client(tmp_data, h).pick_models("gemini", "k")
    assert fast == "gemini-3.8-flash"            # newest Flash, not the odd "omni" one, never Lyria
    assert write == "gemini-3.8-flash"           # the Pro model failed its check, so it falls back
    assert "lyria-3.5" not in posted and "imagen-4" not in posted
