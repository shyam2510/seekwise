import httpx

from conftest import RESUME, FakeOpenAI
from seekwise import profile, resume_rules, tailor
from seekwise.ai import AIClient
from seekwise.config import set_secret
from seekwise.db import Database


def test_flags_ai_words_and_cliches_but_not_inside_other_words():
    flags = resume_rules.check_text("Leveraged Python to build a robust, results-driven test suite. Used ECU-Test.")
    keys = {f["key"]: f for f in flags}
    assert set(keys) == {"leveraged", "robust", "results-driven"}
    assert keys["leveraged"]["swap"] == "used" and keys["results-driven"]["kind"] == "cliche"
    assert resume_rules.check_text("Enhancement requests and a delveopment typo") == []
    assert resume_rules.check_text("Leveraged Python", keep=["leveraged"]) == []


def test_swap_keeps_capitals_and_tidies():
    assert resume_rules.swap_word("Leveraged Python for CI.", "Leveraged", "used") == "Used Python for CI."
    assert resume_rules.swap_word("Passionate tester who wrote 40 scripts.", "Passionate", "") == "Tester who wrote 40 scripts."


def test_detect_profile():
    assert resume_rules.detect_profile({"title": "Test Engineer", "company": "BMW", "city": "Munich"})[0] == "de"
    assert resume_rules.detect_profile({"title": "Tester", "company": "Vector Informatik GmbH", "city": ""})[0] == "de"
    assert resume_rules.detect_profile({"title": "QA", "company": "Tata Consultancy Services", "city": "Chennai"})[0] == "in_service"
    assert resume_rules.detect_profile({"title": "QA", "company": "KPIT Technologies", "city": "Pune"})[0] == "in_service"
    key, why = resume_rules.detect_profile({"title": "SDET", "company": "Zerodha", "city": "Bengaluru"})
    assert key == "in_product" and why


def test_number_question_only_when_no_number():
    assert resume_rules.number_question({"section": "Experience", "text": "Wrote ECU-Test packages for screenshot comparison against reference images"})
    assert resume_rules.number_question({"section": "Experience", "text": "Maintain the nightly CI run of about 2,000 test cases"}) is None
    assert resume_rules.number_question({"section": "Skills", "text": "Python, Selenium, Bazel, Zuul, Git, JIRA"}) is None


def test_checklist_page_limit_by_profile():
    lines = [{"section": "Summary", "text": "Tester.", "fact_ids": [1]}] + [{"section": "Experience", "text": "word " * 40, "fact_ids": [1]}] * 14
    de = resume_rules.checklist(lines, resume_rules.PROFILES["de"], 0)
    prod = resume_rules.checklist(lines, resume_rules.PROFILES["in_product"], 0)
    assert all(c["ok"] for c in de)
    assert not next(c for c in prod if "page" in c["item"])["ok"]


def test_tailor_flags_words_asks_for_numbers_and_user_fixes(tmp_data):
    db = Database(tmp_data / "r.db")
    fake = FakeOpenAI({})
    ai = AIClient(db, transport=httpx.MockTransport(fake))
    db.set_setting("ai", {"provider": "demo"})
    profile.build_profile(db, ai, RESUME)
    text = "Wrote ECU-Test packages for screenshot comparison against reference images"
    fid = profile.add_fact(db, "experience", text, "Your resume")
    db.set_setting("ai", {"provider": "openai", "daily_token_budget": 50000})
    set_secret("ai_api_key", "sk-test")
    answer = {"lines": [{"section": "Experience", "text": "Leveraged ECU-Test packages for screenshot comparison against reference images",
                         "fact_ids": [fid], "change": "reworded"}], "questions": []}
    ai._transport = httpx.MockTransport(FakeOpenAI({"tailor a resume": answer}))
    job_id = db.execute("INSERT INTO jobs(fingerprint, source, title, company, city, description, found_at, last_seen_at) VALUES ('f','t','QA','Zerodha','Bengaluru','Testing','x','x')")

    res = tailor.tailor(db, ai, job_id)
    assert res["lines"][0]["flags"][0]["key"] == "leveraged"
    rv = tailor.review(db, db.one("SELECT * FROM jobs WHERE id=?", (job_id,)))
    assert rv["profile"]["key"] == "in_product" and not rv["ready"]
    q = db.one("SELECT * FROM resume_questions WHERE skill LIKE 'number:%'")
    assert q and "no number" in q["question"]

    out = tailor.fix_word(db, job_id, 0, "leveraged", "swap")
    assert out["line"]["text"].startswith("Used ") and out["line"]["flags"] == []

    try:
        tailor.answer(db, ai, q["id"], True, "quite a lot")
        assert False, "an answer without a number is refused"
    except ValueError:
        pass
    tailor.answer(db, ai, q["id"], True, "about 40 test cases")
    facts = [f["text"] for f in profile.facts(db)]
    assert any("(about 40 test cases)" in t for t in facts) and text not in facts
