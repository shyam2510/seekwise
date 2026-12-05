"""Deterministic matching logic. No AI, no tokens.

Everything here is plain Python so it is fast, free and testable:
skill extraction, role categories, experience/CTC parsing, de-duplication
and the first filter that decides which jobs are worth an AI call at all.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable

# --------------------------------------------------------------------------
# Skills vocabulary (extend freely; matching is case-insensitive, whole words)
# --------------------------------------------------------------------------
SKILLS = [
    # testing
    "Selenium", "Playwright", "Cypress", "Appium", "TestNG", "JUnit", "PyTest", "Robot Framework", "Cucumber", "BDD",
    "Postman", "Newman", "REST Assured", "API testing", "JMeter", "LoadRunner", "Gatling", "k6", "SoapUI",
    "Manual testing", "Functional testing", "Regression testing", "UAT", "Test planning", "Test cases", "Defect tracking",
    "Jira", "TestRail", "Zephyr", "qTest", "HP ALM",
    # automotive / embedded
    "ECU-Test", "CANoe", "CANalyzer", "CAPL", "UDS", "DTC", "SOME/IP", "Automotive Ethernet", "AUTOSAR", "HIL", "SIL", "MIL",
    "dSPACE", "MATLAB", "Simulink", "ISO 26262", "ASPICE", "LIN", "FlexRay", "Vector", "Embedded C",
    # languages
    "Python", "Java", "JavaScript", "TypeScript", "C#", "C++", "Go", "Kotlin", "Swift", "SQL", "Bash", "PowerShell",
    # web / backend
    "React", "Angular", "Vue", "Node.js", "Django", "Flask", "FastAPI", "Spring Boot", ".NET", "GraphQL", "Microservices",
    # devops / cloud
    "Git", "GitHub Actions", "GitLab CI", "Jenkins", "CI/CD", "Docker", "Kubernetes", "Terraform", "Ansible",
    "AWS", "Azure", "GCP", "Linux", "Bazel", "Zuul",
    # data / AI
    "Pandas", "NumPy", "Machine Learning", "Deep Learning", "NLP", "LLM", "Generative AI", "RAG", "LangChain",
    "TensorFlow", "PyTorch", "Scikit-learn", "Power BI", "Tableau", "Spark", "Airflow",
    # mobile
    "Android", "iOS",
    # ways of working
    "Agile", "Scrum",
]

SKILL_ALIASES = {
    "rest api": "API testing", "api automation": "API testing", "restassured": "REST Assured",
    "k8s": "Kubernetes", "github action": "GitHub Actions", "gitlab": "GitLab CI", "golang": "Go",
    "ecu test": "ECU-Test", "ecutest": "ECU-Test", "someip": "SOME/IP", "some ip": "SOME/IP",
    "hardware in the loop": "HIL", "software in the loop": "SIL", "ci cd": "CI/CD", "cicd": "CI/CD",
    "genai": "Generative AI", "gen ai": "Generative AI", "large language model": "LLM", "sklearn": "Scikit-learn",
    "manual test": "Manual testing", "functional test": "Functional testing", "regression": "Regression testing",
}


def _skill_pattern(s: str) -> re.Pattern:
    esc = re.escape(s.lower()).replace(r"\ ", r"[\s\-]?")
    return re.compile(rf"(?<![a-z0-9]){esc}(?![a-z0-9])")


_PATTERNS = [(s, _skill_pattern(s)) for s in SKILLS]
_ALIAS_PATTERNS = [(canon, _skill_pattern(a)) for a, canon in SKILL_ALIASES.items()]


def find_skills(text: str) -> list[str]:
    low = (text or "").lower()
    found: list[str] = []
    for name, pat in _PATTERNS + _ALIAS_PATTERNS:
        if name not in found and pat.search(low):
            found.append(name)
    # "Go" and "Vue" etc. are short; require a capitalised hit for "Go" to avoid "go-live"
    if "Go" in found and not re.search(r"\bGo\b(?!-)", text or ""):
        found.remove("Go")
    return found


# --------------------------------------------------------------------------
# Role families: used for drift detection and for the dashboard
# --------------------------------------------------------------------------
CATEGORIES: list[tuple[str, list[str]]] = [
    ("Embedded / automotive testing", ["hil", "sil", "ecu", "automotive", "canoe", "embedded test", "vehicle", "autosar"]),
    ("Performance testing", ["performance test", "load test", "jmeter", "performance engineer"]),
    ("Test automation", ["automation", "sdet", "selenium", "playwright", "cypress", "test engineer in automation", "qa automation"]),
    ("Manual / functional testing", ["manual", "functional test", "test analyst", "qa analyst", "uat", "quality analyst", "qa engineer", "test engineer", "tester"]),
    ("Data and AI", ["data scientist", "machine learning", "ml engineer", "data analyst", "ai engineer", "data engineer"]),
    ("DevOps and cloud", ["devops", "sre", "site reliability", "cloud engineer", "platform engineer"]),
    ("Software development", ["developer", "software engineer", "backend", "frontend", "full stack", "programmer"]),
]


def categorize(title: str, description: str = "") -> str:
    t = (title or "").lower()
    for name, keys in CATEGORIES:
        if any(k in t for k in keys):
            return name
    d = (description or "").lower()[:600]
    for name, keys in CATEGORIES:
        if any(k in d for k in keys):
            return name
    return "Other"


# --------------------------------------------------------------------------
# Parsing helpers for Indian postings
# --------------------------------------------------------------------------
CITY_ALIASES = {
    "bangalore": "bengaluru", "mysore": "mysuru", "trichy": "tiruchirappalli", "cochin": "kochi", "gurgaon": "gurugram", "bombay": "mumbai", "madras": "chennai",
    "calcutta": "kolkata", "trivandrum": "thiruvananthapuram", "new delhi": "delhi", "noida": "delhi ncr",
    "muenchen": "munich", "münchen": "munich",
}


def norm_city(c: str | None) -> str:
    c = (c or "").strip().lower()
    c = re.split(r"[,(/]", c)[0].strip()
    return CITY_ALIASES.get(c, c)


def parse_experience(text: str) -> tuple[float | None, float | None]:
    t = (text or "").lower()
    m = re.search(r"(\d{1,2}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years|yrs|year)", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(?:minimum|min\.?|at least)\s*(\d{1,2})\s*\+?\s*(?:years|yrs)", t) or re.search(r"(\d{1,2})\s*\+\s*(?:years|yrs)", t)
    if m:
        return float(m.group(1)), None
    return None, None


def parse_ctc_lpa(text: str) -> tuple[float | None, float | None]:
    t = (text or "").lower().replace(",", "")
    m = re.search(r"(\d{1,3}(?:\.\d+)?)\s*(?:-|–|to)\s*(\d{1,3}(?:\.\d+)?)\s*(?:lpa|lakhs?|l\b)", t)
    if m:
        return float(m.group(1)), float(m.group(2))
    m = re.search(r"(\d{1,3}(?:\.\d+)?)\s*(?:lpa|lakhs? per annum)", t)
    if m:
        v = float(m.group(1))
        return v, v
    m = re.search(r"(?:₹|rs\.?|inr)\s*(\d{6,8})\s*(?:-|–|to)\s*(?:₹|rs\.?|inr)?\s*(\d{6,8})", t)
    if m:
        return round(float(m.group(1)) / 1e5, 1), round(float(m.group(2)) / 1e5, 1)
    return None, None


def parse_mode(text: str) -> str | None:
    t = (text or "").lower()
    if "hybrid" in t:
        return "Hybrid"
    if re.search(r"\bremote\b|work from home|wfh", t):
        return "Remote"
    if re.search(r"on-?site|work from office|wfo", t):
        return "Onsite"
    return None


_COMPANY_SUFFIX = re.compile(r"\b(private|pvt\.?|ltd\.?|limited|inc\.?|llp|gmbh|technologies|technology|solutions|india)\b")


def fingerprint(company: str, title: str, city: str | None) -> str:
    c = _COMPANY_SUFFIX.sub("", (company or "").lower())
    c = re.sub(r"[^a-z0-9]+", " ", c).strip()
    t = re.sub(r"\(.*?\)|[^a-z0-9]+", " ", (title or "").lower()).strip()
    t = re.sub(r"\b(sr|senior)\b", "senior", t)
    t = re.sub(r"\s+", " ", t)
    return f"{c}|{t}|{norm_city(city)}"


# --------------------------------------------------------------------------
# The first filter (no AI)
# --------------------------------------------------------------------------
_STOP = {"and", "or", "the", "of", "for", "in", "engineer", "senior", "junior", "lead", "role", "roles", "jobs", "job"}


def title_matches(title: str, terms: set[str]) -> bool:
    t = (title or "").lower()
    return any(re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", t) for term in terms)


def role_terms(roles: Iterable[str]) -> set[str]:
    terms: set[str] = set()
    for r in roles:
        r = r.lower().strip()
        if not r:
            continue
        terms.add(r)
        for w in re.split(r"[^a-z0-9/+#.]+", r):
            if len(w) >= 2 and w not in _STOP:
                terms.add(w)
    return terms


@dataclass
class FilterResult:
    keep: bool
    reason: str = ""
    skill_hits: list[str] = field(default_factory=list)


def prefilter(job: dict[str, Any], prefs: dict[str, Any], profile_skills: list[str]) -> FilterResult:
    company = (job.get("company") or "").lower()
    for b in prefs.get("blacklist") or []:
        if b and b.lower() in company:
            return FilterResult(False, f"{job.get('company')} is on your never-show list")

    cities = [norm_city(c) for c in prefs.get("cities") or [] if c]
    if cities:
        remote_ok = "remote" in cities
        jc = norm_city(job.get("city"))
        if not ((remote_ok and job.get("mode") == "Remote") or (jc and any(jc == c or jc in c or c in jc for c in cities if c != "remote"))):
            return FilterResult(False, f"{job.get('city') or 'Location'} is not in your cities")

    years = prefs.get("experience_years")
    if years is not None:
        lo, hi = job.get("exp_min"), job.get("exp_max")
        if lo is not None and lo > float(years) + 2:
            return FilterResult(False, f"Asks for {lo:g}+ years")
        if hi is not None and hi < float(years) - 3:
            return FilterResult(False, f"Pitched at up to {hi:g} years, below your level")

    expected = prefs.get("expected_ctc_lpa")
    if expected and job.get("ctc_max_lpa") and job["ctc_max_lpa"] < float(expected) * 0.85:
        return FilterResult(False, f"CTC up to {job['ctc_max_lpa']:g} LPA, below your expectation")

    text = f"{job.get('title', '')} {job.get('description', '')}"
    job_skills = find_skills(text)
    hits = [s for s in job_skills if s in profile_skills]
    terms = role_terms(prefs.get("roles") or [])
    title_match = title_matches(job.get("title") or "", terms)
    if terms and not title_match and len(hits) < 3:
        return FilterResult(False, "Not related to your roles or skills", hits)
    if not terms and len(hits) < 2:
        return FilterResult(False, "Too few of your skills mentioned", hits)
    return FilterResult(True, "", hits)


def rule_score(job: dict[str, Any], prefs: dict[str, Any], profile_skills: list[str]) -> dict[str, Any]:
    """Scoring used in demo mode (no AI). Transparent and explainable."""
    text = f"{job.get('title', '')} {job.get('description', '')}"
    wanted = find_skills(text)
    have = [s for s in wanted if s in profile_skills]
    missing = [s for s in wanted if s not in profile_skills]
    ratio = len(have) / len(wanted) if wanted else 0.4
    terms = role_terms(prefs.get("roles") or [])
    title_match = title_matches(job.get("title") or "", terms)
    score = 35 + ratio * 50 + (12 if title_match else 0)
    reasons = []
    if have:
        reasons.append(f"Mentions {len(have)} of your skills: {', '.join(have[:5])}")
    if title_match:
        reasons.append("Title matches the roles you are looking for")
    exp = prefs.get("expected_ctc_lpa")
    if exp and job.get("ctc_max_lpa") and job["ctc_max_lpa"] >= float(exp):
        score += 3
        reasons.append("CTC range meets your expectation")
    gaps = [f"{s} is not on your resume" for s in missing[:4]]
    if job.get("exp_min") and prefs.get("experience_years") is not None and job["exp_min"] > float(prefs["experience_years"]):
        gaps.append(f"Asks for {job['exp_min']:g}+ years; you have {prefs['experience_years']}")
    return {"score": int(max(0, min(99, round(score)))), "reasons": reasons or ["Partly related to your profile"], "gaps": gaps}
