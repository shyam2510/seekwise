"""End-to-end through the HTTP API in demo mode (no AI key), with fake job sources."""
import httpx

import conftest
from conftest import RESUME
from seekwise import emailwatch, pipeline


def setup_user(client):
    r = client.post("/api/profile/resume", data={"text": RESUME})
    assert r.status_code == 200, r.text
    client.post("/api/preferences", json={"roles": "QA engineer, manual testing", "cities": "Bengaluru, Chennai, Remote", "expected_ctc_lpa": 14, "notice_days": 60})


def use_gemini(client):
    from seekwise.config import set_secret
    client.app.state.db.set_setting("ai", {"provider": "gemini", "model_fast": "gemini-test-flash", "model_write": "gemini-test-flash"})
    set_secret("ai_api_key", "k")


def run(client):
    return pipeline.run(client.app.state.db, client.app.state.ai, "manual", transport=httpx.MockTransport(conftest.fake_sources))


def test_web_search_run_and_dashboard(client):
    setup_user(client)
    use_gemini(client)
    conftest.opened.clear()
    res = run(client)
    assert res["ok"], res
    assert res["found"] == 4          # 6 results: one older than 30 days, one broken link
    assert res["filtered"] == 2       # Pune backend developer, Hyderabad
    assert res["scored"] == 2
    assert not any("linkedin" in u for u in conftest.opened)
    d = client.get("/api/dashboard").json()
    titles = [j["title"] for j in d["jobs"]]
    assert "QA Automation Engineer" in titles and "Senior Backend Developer" not in titles
    assert d["usage"]["usedToday"] > 0
    feats = {f["name"] for f in d["usage"]["byFeature"]}
    assert "Job search (web)" in feats and "Match scoring" in feats
    res2 = run(client)                 # same results again: nothing new, nothing re-scored
    assert res2["new"] == 0 and res2["scored"] == 0


def test_posted_within_setting(client):
    setup_user(client)
    use_gemini(client)
    assert client.post("/api/preferences", json={"posted_within_days": 5}).status_code == 400
    client.post("/api/preferences", json={"posted_within_days": 1})
    res = run(client)
    assert res["found"] == 2           # only "today" and "yesterday"... yesterday is 1 day old, so both kept
    log = " ".join(l["text"] for l in client.get("/api/dashboard").json()["log"])
    assert "24 hours" in log


def test_without_a_search_capable_ai_nothing_is_searched(client):
    setup_user(client)
    res = run(client)                  # demo mode
    assert res["found"] == 0
    log = " ".join(l["text"] for l in client.get("/api/dashboard").json()["log"])
    assert "needs Gemini, OpenAI or Claude" in log


def test_tailor_outreach_and_board(client):
    setup_user(client)
    use_gemini(client)
    run(client)
    client.app.state.db.set_setting("ai", {"provider": "demo"})
    job = client.get("/api/dashboard").json()["jobs"][0]
    r = client.post(f"/api/jobs/{job['id']}/tailor").json()
    assert r["ok"] and r["lines"]
    board = client.get("/api/dashboard").json()["applications"]
    assert board["Ready to submit"][0]["jobId"] == job["id"]
    o = client.post(f"/api/jobs/{job['id']}/outreach", json={"kind": "Connection note"}).json()
    assert len(o["text"]) <= 200
    client.post(f"/api/jobs/{job['id']}/stage", json={"stage": "applied"})
    assert client.get("/api/dashboard").json()["applications"]["Applied"]
    r = client.get(f"/api/jobs/{job['id']}/resume")
    assert r.json()["profile"]["key"] in ("in_service", "in_product") and r.json()["checks"]
    if not r.json()["ready"]:
        blocked = client.get(f"/api/jobs/{job['id']}/resume.docx")
        assert blocked.status_code == 409 and "Not ready yet" in blocked.json()["detail"]
    assert client.get(f"/api/jobs/{job['id']}/resume.docx?force=1").status_code == 200


def test_drift_suggestion_and_answer(client):
    setup_user(client)
    db = client.app.state.db
    for i in range(6):
        jid = db.execute("INSERT INTO jobs(fingerprint, source, title, company, category, found_at, last_seen_at) VALUES (?,?,?,?,?,?,?)",
                         (f"f{i}", "t", "SDET", f"Co{i}", "Test automation", "2026-12-01", "2026-12-01"))
        client.post(f"/api/jobs/{jid}/stage", json={"stage": "applied"})
    d = client.get("/api/dashboard").json()["drift"]
    assert d and d["id"] and "automation" in d["message"].lower()
    assert client.post(f"/api/suggestions/{d['id']}", json={"action": "both"}).json()["message"]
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


def test_quota_error_is_explained_and_other_models_are_tried(client):
    setup_user(client)
    use_gemini(client)
    seen = []

    def gemini(req):
        if req.method == "GET":
            return httpx.Response(200, json={"models": [{"name": f"models/{n}", "supportedGenerationMethods": ["generateContent"]} for n in ["gemini-test-flash", "gemini-other-flash"]]})
        model = str(req.url).split("/models/")[1].split(":")[0]
        seen.append(model)
        return httpx.Response(429, json={"error": {"code": 429, "message": "You exceeded your current quota", "details": [
            {"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]},
            {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "41s"}]}})
    client.app.state.ai._transport = httpx.MockTransport(gemini)
    run(client)
    log = " ".join(l["text"] for l in client.get("/api/dashboard").json()["log"])
    assert "free tier" in log and "FreeTier" in log
    assert seen == ["gemini-test-flash", "gemini-other-flash"]          # tried the other model, then stopped for all roles
    assert client.app.state.ai.cfg["model_fast"] == "gemini-test-flash"   # settings unchanged when nothing worked


def test_only_local_pages_can_change_things(client):
    from fastapi.testclient import TestClient
    bare = TestClient(client.app)                      # no X-Seekwise header, like a form on another website
    assert bare.post("/api/preferences", json={"roles": ["x"]}).status_code == 403
    assert client.post("/api/preferences", json={"roles": ["QA"]}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/status", headers={"Host": "attacker.example"}).status_code == 403   # DNS rebinding
    assert client.get("/api/status", headers={"Host": "localhost:8000"}).status_code == 200
    assert client.post("/api/preferences", json={"roles": ["QA"]}, headers={"Origin": "http://localhost:8000"}).status_code == 200


def test_job_sites_setting(client):
    r = client.post("/api/preferences", json={"job_sites": ["StepStone", " stepstone ", "Company career pages", "", "x" * 200]})
    assert r.json()["preferences"]["job_sites"] == ["StepStone", "Company career pages", "x" * 60]
    s = client.get("/api/settings/sources").json()["job_sites"]
    assert "StepStone" in s["catalog"] and {c["name"]: c["rule"] for c in s["chosen"]}["StepStone"] == "link"
    assert client.post("/api/preferences", json={"job_sites": []}).json()["preferences"]["job_sites"] == ["Company career pages"]


def test_ai_mode_and_new_resume_keep_settings(client):
    client.post("/api/preferences", json={"roles": ["QA engineer"], "cities": ["Pune"], "schedule_enabled": True, "run_days": ["Mon"], "run_time": "08:00"})
    assert client.post("/api/preferences", json={"ai_mode": "bogus"}).status_code >= 400
    assert client.post("/api/preferences", json={"ai_mode": "mcp"}).json()["preferences"]["ai_mode"] == "mcp"
    d = client.get("/api/dashboard").json()
    assert d["today"]["aiMode"] == "mcp" and d["today"]["nextRun"] is None
    r = client.post("/api/profile/resume", data={"text": "QA engineer with 5 years in Selenium, Python and Postman. Skills: Selenium, Python, Postman"})
    assert r.status_code == 200
    prefs = client.get("/api/preferences").json()
    assert prefs["roles"] == ["QA engineer"] and prefs["cities"] == ["Pune"] and prefs["ai_mode"] == "mcp"
