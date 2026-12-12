from seekwise.matching import categorize, find_skills, fingerprint, parse_ctc_lpa, parse_experience, prefilter, rule_score


def test_find_skills_aliases_and_boundaries():
    s = find_skills("Experience with selenium, RestAssured, k8s and CI CD. Go-live support.")
    assert "Selenium" in s and "REST Assured" in s and "Kubernetes" in s and "CI/CD" in s
    assert "Go" not in s  # "Go-live" is not the Go language


def test_parse_indian_formats():
    assert parse_experience("We need 3-6 years of experience") == (3, 6)
    assert parse_experience("Minimum 5 years") == (5, None)
    assert parse_ctc_lpa("CTC: 15-20 LPA") == (15, 20)
    assert parse_ctc_lpa("₹12,00,000 - ₹18,00,000 per annum") == (12, 18)


def test_categories():
    assert categorize("SDET II") == "Test automation"
    assert categorize("HIL Test Engineer") == "Embedded / automotive testing"
    assert categorize("QA Analyst") == "Manual / functional testing"


def test_fingerprint_dedupes_variants():
    assert fingerprint("Kaveri Mobility Pvt Ltd", "QA Automation Engineer", "Bangalore") == fingerprint("Kaveri Mobility", "QA  Automation Engineer", "Bengaluru, India")


def test_prefilter_rules():
    prefs = {"roles": ["QA engineer", "test automation"], "cities": ["Bengaluru", "Remote"], "experience_years": 4, "expected_ctc_lpa": 15, "blacklist": ["Badco"]}
    skills = ["Selenium", "Java", "SQL"]
    ok = {"title": "QA Automation Engineer", "company": "X", "city": "Bangalore", "description": "Selenium"}
    assert prefilter(ok, prefs, skills).keep
    assert not prefilter({**ok, "company": "Badco Pvt"}, prefs, skills).keep
    assert not prefilter({**ok, "city": "Pune"}, prefs, skills).keep
    assert prefilter({**ok, "city": "Pune", "mode": "Remote"}, prefs, skills).keep
    assert "years" in prefilter({**ok, "exp_min": 8}, prefs, skills).reason
    assert "CTC" in prefilter({**ok, "ctc_max_lpa": 9}, prefs, skills).reason
    assert not prefilter({**ok, "title": "Sales Manager", "description": "targets"}, prefs, skills).keep


def test_rule_score_explains_itself():
    r = rule_score({"title": "QA Automation Engineer", "description": "Selenium Java Jenkins"}, {"roles": ["QA automation"]}, ["Selenium", "Java"])
    assert 60 <= r["score"] <= 99
    assert any("Jenkins" in g for g in r["gaps"])


def test_job_sites_rules():
    from seekwise.sources import sites
    prefs = {"job_sites": ["Company career pages", "StepStone", "remotejobs.example.com", "Some Board"]}
    ch = {s["name"]: s for s in sites.chosen(prefs)}
    assert ch["Company career pages"]["rule"] == "open" and ch["StepStone"]["rule"] == "link"
    assert ch["remotejobs.example.com"]["domain"] == "remotejobs.example.com" and ch["Some Board"]["domain"] is None
    assert sites.is_link_only("https://www.stepstone.de/stellenangebote--x", prefs)
    assert sites.is_link_only("https://remotejobs.example.com/1", prefs)
    assert sites.is_link_only("https://www.linkedin.com/jobs/view/1", {})          # boards stay link-only even if not picked
    assert not sites.is_link_only("https://careers.bosch.com/job/1", prefs)
    lines = sites.prompt_lines(prefs)
    assert "StepStone (stepstone)" in lines and "company's own careers page" in lines
