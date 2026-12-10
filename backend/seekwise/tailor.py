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
import re
from datetime import date
from typing import Any

from . import profile, resume_rules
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
    prof = resume_rules.profile_for(db, job)
    res = ai.json("Resume tailoring", TAILOR_SYSTEM, TAILOR_PROMPT.format(facts=fact_txt[:9000], title=job["title"], company=job["company"], description=(job["description"] or "")[:5000],
                                                                           rules=resume_rules.prompt_rules(prof["key"])),
                  required=["lines"], kind="write", job_id=job_id, demo=lambda: _demo_tailor(facts, job), max_tokens=2200)
    return store(db, job, facts, res)


def store(db: Database, job: dict, facts: list[dict], res: dict[str, Any], by: str = "") -> dict[str, Any]:
    """Validate a tailored resume (from Seekwise's AI or the user's chat AI) and save what survives."""
    job_id = job["id"]
    user_skills = profile.skills(db)
    lines, dropped = validate_lines(res.get("lines") or [], facts, user_skills)
    for ln in lines:
        ln["flags"] = resume_rules.check_text(ln["text"])

    # questions: only for skills the user hasn't already answered
    answered = {r["skill"].lower(): r["state"] for r in db.query("SELECT skill, state FROM resume_questions WHERE state != 'open'")}
    have = {s.lower() for s in user_skills}
    for q in (res.get("questions") or [])[:3]:
        skill = str(q.get("skill") or "").strip()
        if not skill or skill.lower() in have or skill.lower() in answered:
            continue
        db.execute("INSERT OR IGNORE INTO resume_questions(job_id, skill, question, created_at) VALUES (?,?,?,?)",
                   (job_id, skill, str(q.get("question") or f"Have you worked with {skill}?"), now_iso()))

    # numbers: ask for a real figure where a line has none (never guessed)
    asked = 0
    answered = set(answered) | {r["skill"] for r in db.query("SELECT skill FROM resume_questions WHERE skill LIKE 'number:%'")}
    for ln in lines:
        q = resume_rules.number_question(ln)
        key = f"number:{ln['fact_ids'][0]}"
        if not q or len(ln["fact_ids"]) != 1 or key in answered or asked >= 2:
            continue
        db.execute("INSERT OR IGNORE INTO resume_questions(job_id, skill, question, created_at) VALUES (?,?,?,?)", (job_id, key, q, now_iso()))
        asked += 1

    db.execute("INSERT INTO resumes(job_id, lines, created_at) VALUES (?,?,?)", (job_id, json.dumps(lines), now_iso()))
    open_q = db.one("SELECT COUNT(*) AS n FROM resume_questions WHERE job_id=? AND state='open'", (job_id,))["n"]
    note = f" Dropped {len(dropped)} line(s) that couldn't be traced to your facts." if dropped else ""
    db.log("tailor", f"{by}Tailored your resume for {job['title']} at {job['company']}. {open_q} question(s) waiting for you.{note}")
    return {"job_id": job_id, "lines": lines, "dropped": dropped}


def answer(db: Database, ai: AIClient | None, question_id: int, yes: bool, text: str | None) -> dict[str, Any]:
    """Record the user's answer. With ai=None (MCP), the facts are updated but nothing is re-tailored here."""
    q = db.one("SELECT * FROM resume_questions WHERE id = ?", (question_id,))
    if not q:
        raise ValueError("Question not found")
    if q["skill"].startswith("number:"):
        return _answer_number(db, ai, q, yes, text)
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
        if ai is None:
            return {"ok": True, "message": f"Added {q['skill']} to the profile. Tailor the resume again to use it."}
        tailor(db, ai, q["job_id"])
        return {"ok": True, "message": f"Added {q['skill']} and re-tailored the resume."}
    db.execute("UPDATE resume_questions SET state='no' WHERE id=?", (question_id,))
    db.log("tailor", f"You said no to {q['skill']}. It stays out of your resumes.")
    return {"ok": True, "message": f"Left out. I won't mention {q['skill']}."}


def _answer_number(db: Database, ai: AIClient | None, q: dict, yes: bool, text: str | None) -> dict[str, Any]:
    fid = int(q["skill"].split(":", 1)[1])
    fact = db.one("SELECT * FROM profile_facts WHERE id = ? AND active = 1", (fid,))
    detail = (text or "").strip()
    if not yes or not fact:
        db.execute("UPDATE resume_questions SET state='no' WHERE skill=?", (q["skill"],))
        db.log("tailor", "No number for that line. It stays as it is; I won't guess one.")
        return {"ok": True, "message": "Left as it is. I won't guess a number."}
    if not re.search(r"\d", detail) and not re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|twice|half)\b", detail, re.I):
        raise ValueError("Add the number itself, e.g. \"about 40 test cases\" or \"from 20 minutes to 2\".")
    d = date.today()
    new_text = f"{fact['text'].rstrip('. ')} ({detail.rstrip('.')})."
    profile.add_fact(db, fact["section"], new_text, f"{fact['source']}, number from your answer {d.day} {d.strftime('%b %Y')}")
    profile.remove_fact(db, fid)
    db.execute("UPDATE resume_questions SET state='yes', answer=? WHERE skill=?", (detail, q["skill"]))
    db.log("tailor", f"Added your number to a line in your profile: {detail}.")
    if ai is None:
        return {"ok": True, "message": "Added your number to the profile. Tailor the resume again to use it."}
    tailor(db, ai, q["job_id"])
    return {"ok": True, "message": "Added your number and re-tailored the resume."}


def fix_word(db: Database, job_id: int, index: int, key: str, action: str) -> dict[str, Any]:
    """Swap one flagged word for the plain one, or keep it. Only touches the latest tailored resume."""
    r = db.one("SELECT * FROM resumes WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,))
    if not r:
        raise ValueError("Tailor the resume first.")
    lines = json.loads(r["lines"])
    if not 0 <= index < len(lines):
        raise ValueError("That line no longer exists. Reload the page.")
    ln = lines[index]
    flag = next((f for f in ln.get("flags") or [] if f["key"] == key), None)
    if not flag:
        raise ValueError("That word is already sorted.")
    if action == "keep":
        ln.setdefault("kept", []).append(key)
        msg = f"Kept \"{flag['word']}\"."
    else:
        ln["text"] = resume_rules.swap_word(ln["text"], flag["word"], flag["swap"])
        ln["change"] = "plain words"
        msg = f"Swapped \"{flag['word']}\"" + (f" for \"{flag['swap']}\"." if flag["swap"] else " out.")
    ln["flags"] = resume_rules.check_text(ln["text"], ln.get("kept"))
    db.execute("UPDATE resumes SET lines = ? WHERE id = ?", (json.dumps(lines), r["id"]))
    return {"ok": True, "message": msg, "line": ln}


def review(db: Database, job: dict) -> dict[str, Any]:
    """Profile + checklist for the studio page and the export gate."""
    prof = resume_rules.profile_for(db, job)
    res = latest(db, job["id"])
    lines = res["lines"] if res else []
    open_q = db.one("SELECT COUNT(*) AS n FROM resume_questions WHERE job_id=? AND state='open'", (job["id"],))["n"]
    checks = resume_rules.checklist(lines, prof, open_q) if lines else []
    return {"profile": prof, "checks": checks, "ready": bool(checks) and all(c["ok"] for c in checks)}


def latest(db: Database, job_id: int) -> dict[str, Any] | None:
    r = db.one("SELECT * FROM resumes WHERE job_id = ? ORDER BY id DESC LIMIT 1", (job_id,))
    if not r:
        return None
    lines = json.loads(r["lines"])
    for ln in lines:
        ln["flags"] = resume_rules.check_text(ln["text"], ln.get("kept"))
    return {"job_id": job_id, "lines": lines, "created_at": r["created_at"]}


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
