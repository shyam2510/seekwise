"""Build everything the dashboard shows, in the same shape as frontend/data.js. All SQL, no AI."""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any

from . import drift, pipeline, profile
from .ai import AIClient
from .db import Database
from .matching import find_skills

STAGE_COLUMNS = [("saved", "Saved"), ("ready", "Ready to submit"), ("applied", "Applied"), ("interview", "Interview"), ("offer", "Offer"), ("closed", "Closed")]


def _day_label(d: date) -> str:
    return f"{d.day} {d.strftime('%b')}"


def _when(ts: str | None) -> str:
    if not ts:
        return "Never"
    dt = datetime.fromisoformat(ts)
    d = dt.date()
    hm = dt.strftime("%H:%M")
    if d == date.today():
        return f"Today, {hm}"
    if d == date.today() - timedelta(days=1):
        return f"Yesterday, {hm}"
    return f"{_day_label(d)}, {hm}"


def _ago(d: str | None) -> str:
    if not d:
        return "Date unknown"
    try:
        n = (date.today() - date.fromisoformat(d[:10])).days
    except ValueError:
        return d
    return "Today" if n <= 0 else "1 day ago" if n == 1 else f"{n} days ago"


def _range(lo, hi, unit) -> str | None:
    if lo is not None and hi is not None:
        return f"{lo:g}–{hi:g} {unit}" if lo != hi else f"{lo:g} {unit}"
    if lo is not None:
        return f"{lo:g}+ {unit}"
    return None


def _nice_name(name: str | None) -> str:
    if not name:
        return "there"
    return name.title() if name.isupper() or name.islower() else name


def _latest_scores(db: Database) -> dict[int, dict]:
    rows = db.query("SELECT s.* FROM job_scores s JOIN (SELECT job_id, MAX(profile_version) v FROM job_scores GROUP BY job_id) m ON m.job_id = s.job_id AND m.v = s.profile_version")
    return {r["job_id"]: r for r in rows}


def build(db: Database, ai: AIClient) -> dict[str, Any]:
    prefs = pipeline.prefs_of(db)
    meta = db.get_setting("profile_meta") or {}
    min_score = int(prefs.get("min_score", 70))
    scores = _latest_scores(db)
    apps = {a["job_id"]: a for a in db.query("SELECT * FROM applications")}
    t = date.today()
    week = (t - timedelta(days=6)).isoformat()
    month = (t - timedelta(days=29)).isoformat()
    days = [t - timedelta(days=i) for i in range(13, -1, -1)]

    # ---------------- jobs ----------------
    jobs = []
    for j in db.query("SELECT * FROM jobs WHERE status IN ('new') ORDER BY found_at DESC LIMIT 400"):
        s = scores.get(j["id"])
        if not s:
            continue
        a = apps.get(j["id"])
        jobs.append({
            "id": j["id"], "title": j["title"], "company": j["company"], "kind": j["company_kind"] or "",
            "city": j["city"] or ("Remote" if j["mode"] == "Remote" else "Location not stated"), "mode": j["mode"] or "Mode not stated",
            "exp": _range(j["exp_min"], j["exp_max"], "yrs") or "Experience not stated",
            "ctc": _range(j["ctc_min_lpa"], j["ctc_max_lpa"], "LPA"), "notice": j["notice"] or "Notice not stated",
            "posted": _ago(j["posted_at"] or j["found_at"]), "source": j["source"], "score": s["score"], "category": j["category"],
            "status": a["stage"] if a else "new", "reasons": json.loads(s["reasons"]), "missing": json.loads(s["gaps"]),
            "url": j["url"], "applyUrl": j["apply_url"], "foundAt": j["found_at"],
        })
    jobs.sort(key=lambda x: -x["score"])

    # ---------------- KPIs and funnel ----------------
    q1 = lambda sql, p=(): db.one(sql, p)["n"]
    found_week = q1("SELECT COUNT(*) n FROM jobs WHERE found_at >= ?", (week,))
    found_prev = q1("SELECT COUNT(*) n FROM jobs WHERE found_at >= ? AND found_at < ?", ((t - timedelta(days=13)).isoformat(), week))
    strong_week = sum(1 for j in db.query("SELECT id FROM jobs WHERE found_at >= ?", (week,)) if scores.get(j["id"], {}).get("score", 0) >= min_score)
    applied_total = q1("SELECT COUNT(*) n FROM applications WHERE stage IN ('applied','interview','offer','closed')")
    applied_week = q1("SELECT COUNT(*) n FROM applications WHERE applied_at >= ?", (week,))
    interviews = q1("SELECT COUNT(*) n FROM applications WHERE stage IN ('interview','offer')")
    delta = f"{round((found_week - found_prev) / found_prev * 100):+d}% vs last week" if found_prev else "First week"
    kpis = [
        {"label": "Jobs found this week", "value": found_week, "delta": delta, "trend": "up" if found_week >= found_prev else "flat"},
        {"label": f"Strong matches ({min_score}+)", "value": strong_week, "delta": "this week", "trend": "up" if strong_week else "flat"},
        {"label": "Applications sent", "value": applied_total, "delta": f"{applied_week} this week", "trend": "flat"},
        {"label": "Interviews", "value": interviews, "delta": "including offers", "trend": "up" if interviews else "flat"},
    ]
    m_found = q1("SELECT COUNT(*) n FROM jobs WHERE found_at >= ?", (month,))
    m_pass = q1("SELECT COUNT(*) n FROM jobs WHERE found_at >= ? AND status != 'filtered'", (month,))
    m_strong = sum(1 for j in db.query("SELECT id FROM jobs WHERE found_at >= ?", (month,)) if scores.get(j["id"], {}).get("score", 0) >= min_score)
    funnel = [
        {"stage": "Found", "value": m_found, "note": "From web search and links you pasted"},
        {"stage": "Passed filter", "value": m_pass, "note": "City, experience, CTC and keyword filter (no AI)"},
        {"stage": "Strong match", "value": m_strong, "note": f"Score {min_score} or more"},
        {"stage": "Applied", "value": applied_total, "note": "You pressed Submit on the company portal"},
        {"stage": "Interview", "value": interviews, "note": "Moved by you or by a read-only email check"},
        {"stage": "Offer", "value": q1("SELECT COUNT(*) n FROM applications WHERE stage='offer'"), "note": ""},
    ]

    # ---------------- daily series ----------------
    strong_by_day = Counter(r["created_at"][:10] for r in db.query("SELECT created_at, score FROM job_scores WHERE created_at >= ?", (days[0].isoformat(),)) if r["score"] >= min_score)
    applied_by_day = Counter(r["applied_at"][:10] for r in db.query("SELECT applied_at FROM applications WHERE applied_at >= ?", (days[0].isoformat(),)))
    tokens_by_day = {r["day"]: r["t"] for r in db.query("SELECT day, SUM(tokens_in + tokens_out) t FROM ai_calls WHERE day >= ? GROUP BY day", (days[0].isoformat(),))}

    bins = [("50–59", 50, 59), ("60–69", 60, 69), ("70–79", 70, 79), ("80–89", 80, 89), ("90+", 90, 100)]
    vals = [s["score"] for s in scores.values()]
    score_bins = [{"bin": b, "value": sum(1 for v in vals if lo <= v <= hi)} for b, lo, hi in bins]

    city_counts = Counter()
    for j in db.query("SELECT city, mode FROM jobs WHERE status != 'filtered' AND found_at >= ?", (month,)):
        city_counts["Remote" if j["mode"] == "Remote" else (j["city"] or "Not stated").split(",")[0].strip()] += 1
    cities = [{"name": k, "value": v} for k, v in city_counts.most_common(6)]

    # ---------------- drift ----------------
    drift_view = None
    sug = db.one("SELECT * FROM suggestions WHERE kind='drift' AND state='open' ORDER BY id DESC LIMIT 1")
    stated = drift.stated_categories(prefs)
    counts = drift.actual_counts(db)
    n = sum(counts.values())
    if stated and n:
        keys = list(dict.fromkeys(stated[:1] + [c for c, _ in counts.most_common(2)]))[:3]
        stated_parts = [{"name": k, "value": round(100 / len(stated[:2])) if k in stated[:2] else 0} for k in keys]
        actual_parts = [{"name": k, "value": round(counts.get(k, 0) / n * 100)} for k in keys]
        drift_view = {"keys": keys, "stated": stated_parts, "actual": actual_parts, "message": None, "id": None}
    if sug:
        p = json.loads(sug["payload"])
        drift_view = drift_view or {"keys": [], "stated": [], "actual": []}
        drift_view.update(message=p["message"], id=sug["id"])

    # ---------------- skills in demand ----------------
    strong_jobs = [j for j in db.query("SELECT id, title, description FROM jobs WHERE status != 'filtered'") if scores.get(j["id"], {}).get("score", 0) >= min_score]
    skill_count = Counter()
    for j in strong_jobs:
        skill_count.update(set(find_skills(f"{j['title']} {j['description'] or ''}")))
    mine = {s.lower() for s in profile.skills(db)}
    asked = {r["skill"].lower() for r in db.query("SELECT skill FROM resume_questions")}
    skills_demand = [{"skill": s, "pct": round(c / len(strong_jobs) * 100), "have": s.lower() in mine, "asked": s.lower() in asked}
                     for s, c in skill_count.most_common(8)] if strong_jobs else []

    # ---------------- applications board ----------------
    board: dict[str, list] = {label: [] for _, label in STAGE_COLUMNS}
    label_of = dict(STAGE_COLUMNS)
    for a in db.query("SELECT a.*, j.title, j.company, j.city, j.apply_url, j.url FROM applications a JOIN jobs j ON j.id = a.job_id ORDER BY a.updated_at DESC"):
        meta_txt = a["note"] or ""
        if a["stage"] == "applied" and a["applied_at"]:
            age = (t - date.fromisoformat(a["applied_at"][:10])).days
            meta_txt = f"Applied {_day_label(date.fromisoformat(a['applied_at'][:10]))}" + (", follow up?" if age >= 7 else "")
        elif a["stage"] == "ready":
            meta_txt = meta_txt or "Resume tailored. Open the form and submit it yourself."
        board[label_of[a["stage"]]].append({"id": a["id"], "jobId": a["job_id"], "stage": a["stage"], "title": a["title"], "company": a["company"],
                                            "meta": meta_txt or (a["city"] or ""), "score": scores.get(a["job_id"], {}).get("score"),
                                            "applyUrl": a["apply_url"] or a["url"]})

    # ---------------- usage ----------------
    cfg = ai.cfg
    used_today = ai.used_today()
    cost_today = db.one("SELECT COALESCE(SUM(cost_inr),0) c FROM ai_calls WHERE day = ?", (t.isoformat(),))["c"]
    cost_month = db.one("SELECT COALESCE(SUM(cost_inr),0) c FROM ai_calls WHERE day >= ?", (month,))["c"]
    by_feature = [{"name": r["feature"], "tokens": r["t"]} for r in db.query("SELECT feature, SUM(tokens_in + tokens_out) t FROM ai_calls WHERE day >= ? GROUP BY feature ORDER BY t DESC", (month,))]
    scored_month = q1("SELECT COUNT(*) n FROM job_scores WHERE created_at >= ?", (month,))
    saved_pct = round((1 - scored_month / m_found) * 100) if m_found else 0

    # ---------------- today ----------------
    reviewed = q1("SELECT COUNT(*) n FROM activity_log WHERE kind='review' AND ts >= ?", (t.isoformat(),))
    ready = len(board["Ready to submit"])
    open_q = q1("SELECT COUNT(*) n FROM resume_questions WHERE state='open'")
    last_run = db.get_setting("last_run")
    nr = pipeline.next_run(prefs, last_run)
    if nr is None:
        next_run = None
    elif nr.date() == t:
        next_run = f"today, {nr.strftime('%H:%M')}"
    elif nr.date() == t + timedelta(days=1):
        next_run = f"tomorrow, {nr.strftime('%H:%M')}"
    else:
        next_run = f"{nr.strftime('%A')}, {nr.strftime('%H:%M')}"

    facts_n = q1("SELECT COUNT(*) n FROM profile_facts WHERE active=1")
    return {
        "live": True,
        "setupDone": facts_n > 0,
        "provider": cfg["provider"],
        "agent": dict(pipeline.status),
        "user": {
            "name": _nice_name(meta.get("name")), "headline": meta.get("headline") or "",
            "statedGoal": ", ".join(prefs["roles"]) or "Not set yet", "preferredCities": prefs["cities"],
            "expectedCtc": f"{prefs['expected_ctc_lpa']:g}+ LPA" if prefs.get("expected_ctc_lpa") else "Not set",
            "noticeDays": prefs.get("notice_days"), "experienceYears": prefs.get("experience_years"),
        },
        "today": {"goalMode": prefs["goal_mode"], "goalTarget": int(prefs["goal_target"]), "reviewed": reviewed,
                  "lastRun": _when(last_run), "lastRunIso": last_run, "nextRun": next_run, "scheduled": next_run is not None,
                  "runDays": prefs.get("run_days") or [], "runTime": prefs.get("run_time"), "notify": bool(prefs.get("notify")),
                  "lastResult": (db.get_setting("last_run_result") or {}).get("message"), "ready": ready, "openQuestions": open_q,
                  "aiMode": prefs.get("ai_mode", "api")},
        "kpis": kpis, "funnel": funnel,
        "days": [_day_label(d) for d in days],
        "matchesPerDay": [strong_by_day.get(d.isoformat(), 0) for d in days],
        "appliedPerDay": [applied_by_day.get(d.isoformat(), 0) for d in days],
        "scoreBins": score_bins, "cities": cities, "drift": drift_view, "skillsDemand": skills_demand,
        "jobs": jobs[:60], "applications": board,
        "outreach": [{"id": o["id"], "to": o["recipient"], "company": o["company"] or "", "kind": o["kind"], "text": o["text"], "status": o["status"], "jobId": o["job_id"]}
                     for o in db.query("SELECT o.*, j.company FROM outreach o LEFT JOIN jobs j ON j.id = o.job_id ORDER BY o.id DESC LIMIT 30")],
        "log": [{"time": _when(l["ts"]), "kind": l["kind"], "text": l["text"], "tokens": l["tokens"]}
                for l in db.query("SELECT * FROM activity_log WHERE kind != 'review' ORDER BY id DESC LIMIT 150")],
        "usage": {
            "budgetDaily": int(cfg["daily_token_budget"]), "usedToday": used_today, "costTodayInr": round(cost_today, 2), "costMonthInr": round(cost_month, 2),
            "byFeature": by_feature, "perDay": [tokens_by_day.get(d.isoformat(), 0) for d in days], "savedPct": saved_pct,
            "split": [
                {"task": "Fetching and de-duplicating jobs", "by": "Python"},
                {"task": "City, experience, CTC and keyword filter", "by": "Python"},
                {"task": "Charts, counts and drift maths", "by": "Python + SQLite"},
                {"task": "Reading your resume (once)", "by": "AI"},
                {"task": "Scoring the shortlist and explaining why", "by": "AI"},
                {"task": "Tailoring a resume, drafting a message", "by": "AI, only when you click"},
            ],
        },
    }
