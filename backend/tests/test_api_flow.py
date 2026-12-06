"""End-to-end through the HTTP API in demo mode (no AI key), with fake job sources."""
import httpx

import conftest
from conftest import RESUME
from seekwise import emailwatch, pipeline


def setup_user(client):
    r = client.post("/api/profile/resume", data={"text": RESUME})
    assert r.status_code == 200, r.text
    client.post("/api/preferences", json={"roles": "QA engineer, manual testing", "cities": "Bengaluru, Chennai, Remote", "expected_ctc_lpa": 14, "notice_days": 60})
    client.post("/api/settings/sources", json={"career_pages": {"enabled": True, "companies": "greenhouse:kaveri, lever:kaveri-mobility"}})


def test_full_run_and_dashboard(client):
    setup_user(client)
    db, ai = client.app.state.db, client.app.state.ai
    res = pipeline.run(db, ai, "manual", transport=httpx.MockTransport(conftest.fake_sources))
    assert res["ok"], res
    assert res["found"] == 3          # 4 postings, 1 duplicate across Greenhouse and Lever
    assert res["duplicates"] == 1
    assert res["filtered"] >= 1       # Pune backend developer
    assert res["scored"] >= 2
    d = client.get("/api/dashboard").json()
    assert d["setupDone"] and d["live"]
    titles = [j["title"] for j in d["jobs"]]
    assert "Senior Backend Developer" not in titles
    assert d["funnel"][0]["value"] == 3
    assert d["usage"]["usedToday"] == 0  # demo mode spends no tokens
    # a second run reuses cached scores
    res2 = pipeline.run(db, ai, "manual", transport=httpx.MockTransport(conftest.fake_sources))
    assert res2["new"] == 0 and res2["scored"] == 0


def test_tailor_outreach_and_board(client):
    setup_user(client)
    pipeline.run(client.app.state.db, client.app.state.ai, transport=httpx.MockTransport(conftest.fake_sources))
    job = client.get("/api/dashboard").json()["jobs"][0]
    r = client.post(f"/api/jobs/{job['id']}/tailor").json()
    assert r["ok"] and r["lines"]
    board = client.get("/api/dashboard").json()["applications"]
    assert board["Ready to submit"][0]["jobId"] == job["id"]
    o = client.post(f"/api/jobs/{job['id']}/outreach", json={"kind": "Connection note"}).json()
    assert len(o["text"]) <= 200
    client.post(f"/api/jobs/{job['id']}/stage", json={"stage": "applied"})
    assert client.get("/api/dashboard").json()["applications"]["Applied"]
    assert client.get(f"/api/jobs/{job['id']}/resume.docx").status_code == 200


def test_drift_suggestion_and_answer(client):
    setup_user(client)
    db = client.app.state.db
    for i in range(6):
        jid = db.execute("INSERT INTO jobs(fingerprint, source, title, company, category, found_at, last_seen_at) VALUES (?,?,?,?,?,?,?)",
                         (f"f{i}", "t", "SDET", f"Co{i}", "Test automation", "2026-12-01", "2026-12-01"))
        client.post(f"/api/jobs/{jid}/stage", json={"stage": "applied"})
    d = client.get("/api/dashboard").json()["drift"]
    assert d and d["id"] and "automation" in d["message"].lower()
    msg = client.post(f"/api/suggestions/{d['id']}", json={"action": "both"}).json()["message"]
    assert "Test automation" in client.get("/api/preferences").json()["roles"][-1]
    assert client.get("/api/dashboard").json()["drift"]["id"] is None


def test_pasted_linkedin_link_is_not_scraped(client):
    setup_user(client)
    r = client.post("/api/jobs/paste", json={"url": "https://www.linkedin.com/jobs/view/123"}).json()
    assert not r["ok"] and "paste" in r["message"].lower()
    r = client.post("/api/jobs/paste", json={"url": "https://www.linkedin.com/jobs/view/123", "text": "QA Engineer at Nilgiri Fintech\nFunctional testing of payments, API testing with Postman, SQL and Jira. 3-5 years. Chennai."}).json()
    assert r["ok"] and r["score"] > 0


def test_email_classifier_and_stage_moves(client):
    setup_user(client)
    db = client.app.state.db
    jid = db.execute("INSERT INTO jobs(fingerprint, source, title, company, found_at, last_seen_at) VALUES ('x','t','SDET','Thamirabarani Software','d','d')")
    client.post(f"/api/jobs/{jid}/stage", json={"stage": "applied"})
    assert emailwatch.classify("careers@thamirabarani.com", "Interview invitation: SDET", "") == "interview"
    assert emailwatch.classify("jobs-noreply@linkedin.com", "New jobs for you", "") == "alert"
    assert emailwatch.classify("friend@gmail.com", "Dinner on Friday?", "") is None
    line = emailwatch.apply_event(db, "interview", "careers@thamirabarani.com", "Interview invitation: SDET")
    assert line and db.one("SELECT stage FROM applications WHERE job_id=?", (jid,))["stage"] == "interview"
    # never moves backwards
    assert emailwatch.apply_event(db, "received", "careers@thamirabarani.com", "Thank you for applying") is None


def test_reset_requires_confirmation(client):
    assert client.post("/api/reset", json={}).status_code == 400
    assert client.post("/api/reset", json={"confirm": "DELETE"}).json()["ok"]


def test_email_setup_is_simple_and_errors_are_plain():
    assert emailwatch.guess_host("Someone@Gmail.com") == "imap.gmail.com"
    assert emailwatch.guess_host("me@company.in") == "imap.company.in"
    msg = emailwatch.friendly_login_error("imap.gmail.com", Exception("[ALERT] Application-specific password required"))
    assert "2-Step Verification" in msg
    assert "didn't work" in emailwatch.friendly_login_error("imap.gmail.com", Exception("[AUTHENTICATIONFAILED] Invalid credentials"))
    assert not emailwatch.connect(None, None, "not-an-email", "x")["ok"]
