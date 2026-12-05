import httpx
import pytest

from conftest import RESUME, FakeOpenAI
from seekwise import profile, tailor
from seekwise.ai import AIClient, BudgetExceeded, extract_json
from seekwise.config import set_secret
from seekwise.db import Database


def make(tmp_data, answers, budget=50000):
    db = Database(tmp_data / "a.db")
    fake = FakeOpenAI(answers)
    ai = AIClient(db, transport=httpx.MockTransport(fake))
    db.set_setting("ai", {"provider": "openai", "daily_token_budget": budget, "price_in_per_mtok_usd": 0.15, "price_out_per_mtok_usd": 0.6, "usd_to_inr": 84})
    set_secret("ai_api_key", "sk-test")
    return db, ai, fake


def test_extract_json_handles_fences_and_chatter():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! Here you go: {"a": 2} hope it helps') == {"a": 2}


def test_calls_are_logged_with_tokens_and_cost(tmp_data):
    db, ai, _ = make(tmp_data, {"recruiter": {"score": 80, "reasons": ["x"], "gaps": []}})
    ai.json("Match scoring", "You are a careful recruiter", "p", required=["score"])
    row = db.one("SELECT * FROM ai_calls")
    assert row["feature"] == "Match scoring" and row["tokens_in"] == 1000 and row["tokens_out"] == 200
    assert row["cost_inr"] == pytest.approx((1000 * 0.15 + 200 * 0.6) / 1e6 * 84, rel=1e-3)


def test_invalid_json_is_retried_once_then_fails(tmp_data):
    db, ai, fake = make(tmp_data, {"recruiter": "not json at all"})
    with pytest.raises(Exception):
        ai.json("Match scoring", "You are a careful recruiter", "p", required=["score"])
    assert len(fake.calls) == 2
    assert db.one("SELECT COUNT(*) n FROM ai_calls WHERE ok = 0")["n"] == 2


def test_budget_stops_calls(tmp_data):
    db, ai, fake = make(tmp_data, {"recruiter": {"score": 1, "reasons": [], "gaps": []}}, budget=1500)
    ai.json("Match scoring", "You are a careful recruiter", "p", required=["score"])  # uses 1200
    ai.json("Match scoring", "You are a careful recruiter", "p", required=["score"])  # 2400 > 1500 after this
    with pytest.raises(BudgetExceeded):
        ai.json("Match scoring", "You are a careful recruiter", "p", required=["score"])
    assert len(fake.calls) == 2


def test_tailor_drops_invented_lines_and_asks_questions(tmp_data):
    db, ai, _ = make(tmp_data, {})
    db.set_setting("ai", {"provider": "demo"})
    profile.build_profile(db, ai, RESUME)
    facts = profile.facts(db)
    exp = [f for f in facts if f["section"] == "experience"]
    db.set_setting("ai", {"provider": "openai", "daily_token_budget": 50000})
    job_id = db.execute("INSERT INTO jobs(fingerprint, source, title, company, description, found_at, last_seen_at) VALUES ('f','t','QA Automation','Kaveri','Selenium Jenkins Kubernetes','x','x')")
    answer = {"lines": [
        {"section": "Experience", "text": exp[0]["text"], "fact_ids": [exp[0]["id"]], "change": "same"},
        {"section": "Experience", "text": "Ran Kubernetes clusters for test environments.", "fact_ids": [exp[0]["id"]], "change": "reworded"},
        {"section": "Experience", "text": "Led a team of 12 testers.", "fact_ids": [], "change": "reworded"},
        {"section": "Experience", "text": "Something", "fact_ids": [99999], "change": "same"},
    ], "questions": [{"skill": "Jenkins", "question": "Have you used Jenkins?"}, {"skill": "Selenium", "question": "Selenium?"}]}
    ai._transport = httpx.MockTransport(FakeOpenAI({"tailor a resume": answer}))
    res = tailor.tailor(db, ai, job_id)
    texts = [l["text"] for l in res["lines"]]
    assert texts == [exp[0]["text"]]
    assert len(res["dropped"]) == 3
    qs = db.query("SELECT skill FROM resume_questions")
    assert [q["skill"] for q in qs] == ["Jenkins"]  # Selenium is already on the resume


def test_answering_yes_adds_a_sourced_fact(tmp_data):
    db, ai, _ = make(tmp_data, {})
    db.set_setting("ai", {"provider": "demo"})
    profile.build_profile(db, ai, RESUME)
    job_id = db.execute("INSERT INTO jobs(fingerprint, source, title, company, description, found_at, last_seen_at) VALUES ('f','t','QA Automation','Kaveri','Selenium and Jenkins pipelines','x','x')")
    tailor.tailor(db, ai, job_id)
    q = db.one("SELECT * FROM resume_questions WHERE skill='Jenkins'")
    tailor.answer(db, ai, q["id"], True, "Set up nightly Jenkins jobs for the regression suite")
    f = db.one("SELECT * FROM profile_facts WHERE text LIKE '%nightly Jenkins%'")
    assert f["source"].startswith("Your answer")
    lines = tailor.latest(db, job_id)["lines"]
    assert any("Jenkins" in l["text"] for l in lines)
    assert tailor.to_docx(db, job_id)[:2] == b"PK"
