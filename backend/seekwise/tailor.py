"""Tailor the resume to one job without inventing anything.

Guards against made-up content:
  1. The model only sees numbered facts and must cite fact ids on every line.
  2. Lines citing unknown ids, or none, are dropped.
  3. Any skill named in a line must appear in the cited facts or the user's skill list,
     otherwise the line is dropped (that is how a hallucinated "Kubernetes" gets caught).
  4. Requirements the facts don't cover become questions to the user.
"""
from __future__ import annotations

import io
import json
from datetime import date
from typing import Any

from . import profile
from .ai import AIClient
from .ai.prompts import TAILOR_PROMPT, TAILOR_SYSTEM
from .db import Database, now_iso
from .matching import find_skills

SECTION_ORDER = ["Summary", "Experience", "Projects", "Skills", "Education"]
_SECTION_OF = {"summary": "Summary", "experience": "Experience", "skill": "Skills", "education": "Education", "project": "Projects", "other": "Experience"}


def _demo_tailor(facts: list[dict], job: dict) -> dict:
    job_skills = find_skills(f"{job['title']} {job.get('description') or ''}")
    job_low = set(s.lower() for s in job_skills)

    def relevance(f):
        return len([s for s in find_skills(f["text"]) if s.lower() in job_low])

    lines = []
    for f in facts:
        if f["section"] == "summary":
            lines.append({"section": "Summary", "text": f["text"], "fact_ids": [f["id"]], "change": "same"})
    exp = [f for f in facts if f["section"] in ("experience", "project", "other")]
    ranked = sorted(exp, key=lambda f: -relevance(f))
    for i, f in enumerate(ranked[:8]):
        moved = exp.index(f) > i
        lines.append({"section": _SECTION_OF[f["section"]], "text": f["text"], "fact_ids": [f["id"]], "change": "moved up" if moved else "same"})
    skill_facts = [f for f in facts if f["section"] == "skill"]
    skill_facts.sort(key=lambda f: f["text"].lower() not in job_low)
    if skill_facts:
        lines.append({"section": "Skills", "text": ", ".join(f["text"] for f in skill_facts[:14]), "fact_ids": [f["id"] for f in skill_facts[:14]], "change": "reworded"})
    for f in facts:
        if f["section"] == "education":
            lines.append({"section": "Education", "text": f["text"], "fact_ids": [f["id"]], "change": "same"})
    have = {f["text"].lower() for f in skill_facts}
    questions = [{"skill": s, "question": f"This role mentions {s}. Your resume doesn't. Have you worked with {s}?"} for s in job_skills if s.lower() not in have][:3]
    return {"lines": lines, "questions": questions}


def validate_lines(lines: list[dict], facts: list[dict], user_skills: list[str]) -> tuple[list[dict], list[str]]:
    by_id = {f["id"]: f for f in facts}
    known_skills = {s.lower() for s in user_skills}
    kept, dropped = [], []
    for ln in lines or []:
        try:
            text = str(ln.get("text") or "").strip()
            ids = [int(i) for i in ln.get("fact_ids") or []]
        except (TypeError, ValueError):
            continue
        if not text:
            continue
        if not ids or any(i not in by_id for i in ids):
            dropped.append(f"No valid source: \"{text[:70]}\"")
            continue
        cited = " ".join(by_id[i]["text"] for i in ids).lower()
        invented = [s for s in find_skills(text) if s.lower() not in cited and s.lower() not in known_skills]
        if invented:
            dropped.append(f"Mentions {', '.join(invented)} which you haven't confirmed: \"{text[:70]}\"")
            continue
        section = ln.get("section") if ln.get("section") in SECTION_ORDER else _SECTION_OF.get(by_id[ids[0]]["section"], "Experience")
        source = by_id[ids[0]]["source"] if len(ids) == 1 else f"{len(ids)} facts from your profile"
        kept.append({"section": section, "text": text, "fact_ids": ids, "change": str(ln.get("change") or "reworded"), "source": source})
    kept.sort(key=lambda l: SECTION_ORDER.index(l["section"]))
    return kept, dropped


def tailor(db: Database, ai: AIClient, job_id: int) -> dict[str, Any]:
    job = db.one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        raise ValueError("Job not found")
    facts = profile.facts(db)
    if not facts:
        raise ValueError("Add your resume first, so there is something to tailor.")
    fact_txt = "\n".join(f"{f['id']}: {f['section']}: {f['text']}" for f in facts)
    res = ai.json("Resume tailoring", TAILOR_SYSTEM, TAILOR_PROMPT.format(facts=fact_txt[:9000], title=job["title"], company=job["company"], description=(job["description"] or "")[:5000]),
                  required=["lines"], kind="write", job_id=job_id, demo=lambda: _demo_tailor(facts, job), max_tokens=2200)
    user_skills = profile.skills(db)
    lines, dropped = validate_lines(res.get("lines") or [], facts, user_skills)

    # questions: only for skills the user hasn't already answered
    answered = {r["skill"].lower(): r["state"] for r in db.query("SELECT skill, state FROM resume_questions WHERE state != 'open'")}
    have = {s.lower() for s in user_skills}
    for q in (res.get("questions") or [])[:3]:
        skill = str(q.get("skill") or "").strip()
        if not skill or skill.lower() in have or skill.lower() in answered:
            continue
        db.execute("INSERT OR IGNORE INTO resume_questions(job_id, skill, question, created_at) VALUES (?,?,?,?)",
                   (job_id, skill, str(q.get("question") or f"Have you worked with {skill}?"), now_iso()))

    db.execute("INSERT INTO resumes(job_id, lines, created_at) VALUES (?,?,?)", (job_id, json.dumps(lines), now_iso()))
    open_q = db.one("SELECT COUNT(*) AS n FROM resume_questions WHERE job_id=? AND state='open'", (job_id,))["n"]
    note = f" Dropped {len(dropped)} line(s) that couldn't be traced to your facts." if dropped else ""
    db.log("tailor", f"Tailored your resume for {job['title']} at {job['company']}. {open_q} question(s) waiting for you.{note}")
    return {"job_id": job_id, "lines": lines, "dropped": dropped}


def answer(db: Database, ai: AIClient, question_id: int, yes: bool, text: str | None) -> dict[str, Any]:
    q = db.one("SELECT * FROM resume_questions WHERE id = ?", (question_id,))
    if not q:
        raise ValueError("Question not found")
    if yes:
        detail = (text or "").strip()
        if len(detail) < 8:
            raise ValueError("Add a line about what you did with it, so I can phrase it truthfully.")
        if q["skill"].lower() not in detail.lower():
            detail = f"{detail} ({q['skill']})"
        d = date.today()
        stamp = f"{d.day} {d.strftime('%b %Y')}"
        profile.add_fact(db, "experience", detail, f"Your answer, {stamp}")
        profile.add_fact(db, "skill", q["skill"], f"Your answer, {stamp}")
        db.execute("UPDATE resume_questions SET state='yes', answer=? WHERE id=?", (detail, question_id))
        db.log("tailor", f"You confirmed {q['skill']}. Added it to your master profile.")
        tailor(db, ai, q["job_id"])
        return {"ok": True, "message": f"Added {q['skill']} and re-tailored the resume."}
    db.execute("UPDATE resume_questions SET state='no' WHERE id=?", (question_id,))
    db.log("tailor", f"You said no to {q['skill']}. It stays out of your resumes.")
    return {"ok": True, "message": f"Left out. I won't mention {q['skill']}."}


def latest(db: Database, job_id: int) -> dict[str, Any] | None:
    r = db.one("SELECT * FROM resumes WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,))
    if not r:
        return None
    return {"job_id": job_id, "lines": json.loads(r["lines"]), "created_at": r["created_at"]}


def to_docx(db: Database, job_id: int) -> bytes:
    import docx
    from docx.shared import Pt

    res = latest(db, job_id)
    if not res:
        raise ValueError("Tailor the resume first.")
    meta = db.get_setting("profile_meta") or {}
    d = docx.Document()
    style = d.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    d.add_heading(meta.get("name") or "Your name", level=0)
    if meta.get("headline"):
        d.add_paragraph(meta["headline"])
    current = None
    for ln in res["lines"]:
        if ln["section"] != current:
            current = ln["section"]
            d.add_heading(current, level=1)
        if current in ("Experience", "Projects"):
            d.add_paragraph(ln["text"], style="List Bullet")
        else:
            d.add_paragraph(ln["text"])
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
