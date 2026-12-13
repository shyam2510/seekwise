"""The agent's daily run: fetch -> de-duplicate -> filter (Python) -> score shortlist (AI) -> drift check."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from typing import Any

import httpx

from . import drift, profile, sources
from .ai import AIClient, AIError, BudgetExceeded, NotConfigured
from .ai.prompts import SCORE_PROMPT, SCORE_SYSTEM
from .config import DEFAULT_PREFERENCES, DEFAULT_SOURCES
from .db import Database, now_iso
from .matching import categorize, fingerprint, parse_ctc_lpa, parse_experience, parse_mode, prefilter, rule_score

MAX_SCORES_PER_RUN = 40
EXPIRE_UNSEEN_DAYS = 7

_run_lock = threading.Lock()
status: dict[str, Any] = {"running": False, "phase": "", "started_at": None}


def prefs_of(db: Database) -> dict[str, Any]:
    return {**DEFAULT_PREFERENCES, **(db.get_setting("preferences") or {})}


def update_prefs(db: Database, body: dict[str, Any]) -> dict[str, Any]:
    """Validate and save preferences (used by the dashboard and the MCP server)."""
    import re
    prefs = prefs_of(db)
    for k in DEFAULT_PREFERENCES:
        if k in body:
            prefs[k] = body[k]
    if "run_days" in body:
        prefs["run_days"] = [d for d in DAYS if d in (body["run_days"] or [])]
    for k in ("schedule_enabled", "notify"):
        if k in body:
            prefs[k] = bool(body[k])
    if prefs.get("run_time") and not re.match(r"^\d{2}:\d{2}$", str(prefs["run_time"])):
        raise ValueError("Run time must look like 07:30")
    for k in ("roles", "cities", "blacklist", "company_types"):
        if isinstance(prefs.get(k), str):
            prefs[k] = [x.strip() for x in prefs[k].split(",") if x.strip()]
    if "ai_mode" in body:
        if body["ai_mode"] not in ("api", "mcp"):
            raise ValueError("ai_mode must be api or mcp.")
        prefs["ai_mode"] = body["ai_mode"]
    if "job_sites" in body:
        raw = body["job_sites"] or []
        raw = [x.strip() for x in raw.split(",")] if isinstance(raw, str) else raw
        clean = []
        for x in raw:
            x = re.sub(r"\s+", " ", str(x)).strip()[:60]
            if x and x.lower() not in {c.lower() for c in clean}:
                clean.append(x)
        prefs["job_sites"] = clean[:15] or list(DEFAULT_PREFERENCES["job_sites"])
    if "posted_within_days" in body and int(body["posted_within_days"] or 30) not in (1, 7, 30):
        raise ValueError("Choose 24 hours, 7 days or 30 days.")
    for k in ("expected_ctc_lpa", "notice_days", "experience_years", "goal_target", "min_score", "posted_within_days"):
        if prefs.get(k) in ("", None):
            prefs[k] = None if k not in ("goal_target", "min_score", "posted_within_days") else DEFAULT_PREFERENCES[k]
        else:
            prefs[k] = float(prefs[k]) if k in ("expected_ctc_lpa", "experience_years") else int(float(prefs[k]))
    db.set_setting("preferences", prefs)
    return prefs


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def is_due(prefs: dict[str, Any], last_run: str | None, now: datetime | None = None) -> bool:
    """True when the user's schedule says a run should happen now and none ran today."""
    now = now or datetime.now()
    if not prefs.get("schedule_enabled") or prefs.get("ai_mode") == "mcp":   # MCP: the AI app starts runs, not Seekwise
        return False
    if DAYS[now.weekday()] not in (prefs.get("run_days") or []):
        return False
    return now.strftime("%H:%M") >= prefs.get("run_time", "07:30") and (last_run or "")[:10] != now.date().isoformat()


def next_run(prefs: dict[str, Any], last_run: str | None, now: datetime | None = None) -> datetime | None:
    """When the next automatic run will happen, or None if automatic runs are off."""
    now = now or datetime.now()
    if not prefs.get("schedule_enabled") or not prefs.get("run_days") or prefs.get("ai_mode") == "mcp":
        return None
    hh, mm = (int(x) for x in prefs.get("run_time", "07:30").split(":"))
    for i in range(0, 8):
        day = (now + timedelta(days=i)).replace(hour=hh, minute=mm, second=0, microsecond=0)
        if DAYS[day.weekday()] not in prefs["run_days"]:
            continue
        if i == 0 and (last_run or "")[:10] == now.date().isoformat():
            continue
        return max(day, now) if i == 0 else day
    return None


def sources_of(db: Database) -> dict[str, Any]:
    s = json.loads(json.dumps(DEFAULT_SOURCES))
    for k, v in (db.get_setting("sources") or {}).items():
        s.setdefault(k, {}).update(v)
    return s


def normalize(raw: sources.RawJob) -> dict[str, Any]:
    text = f"{raw.title}\n{raw.description}"
    lo, hi = parse_experience(text)
    cmin, cmax = (raw.ctc_min_lpa, raw.ctc_max_lpa) if raw.ctc_min_lpa else parse_ctc_lpa(text)
    mode = raw.mode or parse_mode(f"{raw.city or ''} {raw.description[:1500]}")
    city = raw.city
    if city and "remote" in city.lower() and not mode:
        mode = "Remote"
    return {
        "fingerprint": fingerprint(raw.company, raw.title, city),
        "source": raw.source, "source_id": raw.source_id, "title": raw.title.strip(), "company": raw.company.strip(),
        "city": city, "mode": mode, "exp_min": lo, "exp_max": hi, "ctc_min_lpa": cmin, "ctc_max_lpa": cmax,
        "notice": _notice(text), "company_kind": raw.company_kind, "category": categorize(raw.title, raw.description),
        "url": web_link(raw.url), "apply_url": web_link(raw.apply_url) or web_link(raw.url), "description": raw.description[:20000], "posted_at": raw.posted_at,
    }


def web_link(url: str | None) -> str | None:
    """Keep only http(s) links: a 'javascript:' or 'file:' link from a web page must never become a button."""
    u = (url or "").strip()
    return u[:2000] if u.lower().startswith(("http://", "https://")) else None


def _notice(text: str) -> str | None:
    import re
    t = text.lower()
    if re.search(r"immediate joiner|join immediately|immediate to (\d+)", t):
        m = re.search(r"immediate to (\d+)\s*days", t)
        return f"Immediate to {m.group(1)} days" if m else "Immediate joiners"
    m = re.search(r"notice period[^.\n]{0,30}?(\d{2,3})\s*days", t)
    return f"Up to {m.group(1)} days" if m else None


def upsert(db: Database, job: dict[str, Any]) -> tuple[int, bool]:
    row = db.one("SELECT id FROM jobs WHERE fingerprint = ?", (job["fingerprint"],))
    ts = now_iso()
    if row:
        db.execute("UPDATE jobs SET last_seen_at = ?, status = CASE status WHEN 'expired' THEN 'new' ELSE status END WHERE id = ?", (ts, row["id"]))
        return row["id"], False
    cols = list(job.keys()) + ["found_at", "last_seen_at"]
    jid = db.execute(f"INSERT INTO jobs({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", [*job.values(), ts, ts])
    return jid, True


def score_job(db: Database, ai: AIClient, job: dict[str, Any], prefs: dict[str, Any], skills: list[str]) -> dict[str, Any]:
    version = int(db.get_setting("profile_version", 0))
    cached = db.one("SELECT * FROM job_scores WHERE job_id = ? AND profile_version = ?", (job["id"], version))
    if cached:
        return {"score": cached["score"], "cached": True}
    exp = f"{job['exp_min']:g}-{job['exp_max']:g} years" if job.get("exp_min") is not None and job.get("exp_max") is not None else (f"{job['exp_min']:g}+ years" if job.get("exp_min") is not None else "not stated")
    jctc = f"{job['ctc_min_lpa']:g}-{job['ctc_max_lpa']:g} LPA" if job.get("ctc_max_lpa") else "not stated"
    prompt = SCORE_PROMPT.format(
        profile=profile.compact_profile(db), roles=", ".join(prefs["roles"]) or "not set", cities=", ".join(prefs["cities"]) or "any",
        ctc=prefs.get("expected_ctc_lpa") or "not set", notice=prefs.get("notice_days") or "not set", years=prefs.get("experience_years") or "not set",
        title=job["title"], company=job["company"], kind=job.get("company_kind") or "type unknown", city=job.get("city") or "not stated",
        mode=job.get("mode") or "not stated", exp=exp, jctc=jctc, description=(job.get("description") or "")[:3500],
    )
    res = ai.json("Match scoring", SCORE_SYSTEM, prompt, required=["score", "reasons", "gaps"], job_id=job["id"],
                  demo=lambda: rule_score(job, prefs, skills), max_tokens=400)
    score = int(max(0, min(100, int(res.get("score") or 0))))
    model = "rules" if ai.is_demo else ai.cfg["model_fast"]
    db.execute("INSERT OR REPLACE INTO job_scores(job_id, profile_version, score, reasons, gaps, model, created_at) VALUES (?,?,?,?,?,?,?)",
               (job["id"], version, score, json.dumps([str(x) for x in res.get("reasons") or []][:4]), json.dumps([str(x) for x in res.get("gaps") or []][:4]), model, now_iso()))
    return {"score": score, "cached": False}


def run(db: Database, ai: AIClient, trigger: str = "manual", transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    if not _run_lock.acquire(blocking=False):
        return {"ok": False, "message": "The agent is already running."}
    tokens_before = ai.used_today()
    summary: dict[str, Any] = {"ok": True, "found": 0, "new": 0, "duplicates": 0, "filtered": 0, "scored": 0, "cached": 0, "strong": 0, "expired": 0}
    try:
        status.update(running=True, phase="Searching", started_at=now_iso())
        prefs = prefs_of(db)
        skills = profile.skills(db)
        if not skills:
            summary.update(ok=False, message="Add your resume first (First-time setup), so I know what to look for.")
            db.log("run", summary["message"])
            return summary
        days = int(prefs.get("posted_within_days") or 30)
        db.log("run", f"{trigger.capitalize()} run started. Searching the web for {', '.join(prefs['roles'][:3]) or 'your roles'}, posted in the last {'24 hours' if days <= 1 else f'{days} days'}.")

        raw: list[sources.RawJob] = []
        if ai.can_search:
            status["phase"] = "Searching the web"
            with sources.http_client(transport) as c:
                raw += sources.web_jobs(c, ai, prefs, lambda m: db.log("search", m))
        else:
            db.log("search", "Searching the web needs Gemini, OpenAI or Claude. Connect one under Settings, Your AI. You can still paste job links in the job feed.")

        seen_run: set[str] = set()
        for r in raw:
            if not r.title:
                continue
            job = normalize(r)
            if job["fingerprint"] in seen_run:
                summary["duplicates"] += 1
                continue
            seen_run.add(job["fingerprint"])
            _, is_new = upsert(db, job)
            summary["found"] += 1
            summary["new"] += int(is_new)
        summary["duplicates"] += summary["found"] - summary["new"]

        # expire old postings (pasted ones are the user's choice and never expire)
        cutoff_seen = (datetime.now() - timedelta(days=max(EXPIRE_UNSEEN_DAYS, days))).isoformat()
        cutoff_post = (datetime.now() - timedelta(days=max(days, 1))).date().isoformat()
        with db.tx() as cx:
            cur = cx.execute("UPDATE jobs SET status='expired' WHERE status='new' AND source != 'Pasted by you' AND (last_seen_at < ? OR (posted_at IS NOT NULL AND posted_at < ?))", (cutoff_seen, cutoff_post))
            summary["expired"] = cur.rowcount
        db.log("search", f"Found {summary['found']} postings ({summary['new']} new), removed {summary['duplicates']} duplicates, expired {summary['expired']} old ones.")

        status["phase"] = "Filtering (no AI)"
        kept = 0
        for job in db.query("SELECT * FROM jobs WHERE status='new' AND filter_reason IS NULL AND source != 'Pasted by you' AND id NOT IN (SELECT job_id FROM job_scores)"):
            fr = prefilter(job, prefs, skills)
            if fr.keep:
                kept += 1
            else:
                db.execute("UPDATE jobs SET status='filtered', filter_reason=? WHERE id=?", (fr.reason, job["id"]))
                summary["filtered"] += 1
        db.log("filter", f"{summary['filtered']} postings filtered out by city, experience, CTC and keywords. {kept} kept for scoring.")

        status["phase"] = "Scoring with AI" if not ai.is_demo else "Scoring (rules)"
        summary.update(_score_pending(db, ai, prefs, skills))

        status["phase"] = "Checking your direction"
        drift.check(db, ai)

        used = ai.used_today() - tokens_before
        db.log("score", f"Scored {summary['scored']} postings ({summary['cached']} from cache). {summary['strong']} strong matches.", used)
        db.set_setting("last_run", now_iso())
        summary["tokens"] = used
        summary["message"] = f"Run finished: {summary['strong']} strong match{'es' if summary['strong'] != 1 else ''} from {summary['new']} new postings."
        return summary
    finally:
        status.update(running=False, phase="")
        _run_lock.release()


def _score_pending(db: Database, ai: AIClient, prefs: dict, skills: list[str]) -> dict[str, Any]:
    out = {"scored": 0, "cached": 0, "strong": 0}
    version = int(db.get_setting("profile_version", 0))
    pending = db.query(
        "SELECT * FROM jobs WHERE status='new' AND id NOT IN (SELECT job_id FROM job_scores WHERE profile_version=?) ORDER BY found_at DESC LIMIT ?",
        (version, MAX_SCORES_PER_RUN),
    )
    for job in pending:
        try:
            r = score_job(db, ai, job, prefs, skills)
        except BudgetExceeded as e:
            db.log("budget", str(e))
            break
        except NotConfigured as e:
            db.log("budget", str(e))
            break
        except AIError as e:
            db.log("score", f"Couldn't score '{job['title']}' at {job['company']}: {e}")
            continue
        out["scored"] += 1
        out["cached"] += int(r.get("cached", False))
        out["strong"] += int(r["score"] >= int(prefs.get("min_score", 70)))
    return out


def add_pasted(db: Database, ai: AIClient, url: str | None, text: str | None, transport: httpx.BaseTransport | None = None) -> dict[str, Any]:
    with sources.http_client(transport) as c:
        raw, msg = sources.pasted(c, url, text)
    if not raw:
        return {"ok": False, "message": msg}
    job = normalize(raw)
    jid, _ = upsert(db, job)
    db.log("search", f"You added '{job['title']}' ({job['company']}). Scoring it now.")
    row = db.one("SELECT * FROM jobs WHERE id=?", (jid,))
    try:
        r = score_job(db, ai, row, prefs_of(db), profile.skills(db))
        return {"ok": True, "job_id": jid, "score": r["score"], "message": f"Added and scored {r['score']}."}
    except AIError as e:
        return {"ok": True, "job_id": jid, "message": f"Added. Scoring failed: {e}"}
