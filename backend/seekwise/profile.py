"""Read the user's resume once and turn it into facts with sources."""
from __future__ import annotations

import io
import re
from typing import Any

from .ai import AIClient
from .ai.prompts import PROFILE_PROMPT, PROFILE_SYSTEM
from .db import Database, now_iso
from .matching import find_skills


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return data.decode("utf-8", errors="replace")


def _rule_profile(text: str) -> dict[str, Any]:
    """Demo-mode profile: no AI. Lines that look like achievements become experience facts."""
    lines = [l.strip(" \t•*-–·") for l in text.splitlines()]
    lines = [l for l in lines if l]
    years = None
    m = re.search(r"(\d{1,2}(?:\.\d)?)\+?\s*(?:years|yrs)", text, re.I)
    if m:
        years = float(m.group(1))
    summary = next((l for l in lines if len(l) > 60), "")
    edu_pat = re.compile(r"\b(b\.?\s?e\b|b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|mba|mca|bca|bachelor|master|university|college|cgpa|degree)", re.I)
    education = [l for l in lines if edu_pat.search(l) and len(l) < 200]
    bullets = [l for l in lines if 35 <= len(l) <= 260 and l != summary and l not in education
               and not re.match(r"(technical\s+)?skills?\b|tools\b|languages\b|e-?mail|phone|linkedin", l, re.I) and re.search(r"[a-z]", l)][:25]
    return {
        "name": lines[0] if lines and len(lines[0]) < 40 else None,
        "headline": "",
        "years_experience": years,
        "summary": summary,
        "experience": [{"title": "", "company": "", "period": "", "bullets": bullets}],
        "skills": find_skills(text),
        "education": education[:4],
        "roles_guess": [],
    }


def build_profile(db: Database, ai: AIClient, text: str) -> dict[str, Any]:
    text = text.strip()
    if len(text) < 40:
        raise ValueError("That's very short. Paste your resume or a few lines about your experience.")
    clipped = text[:15000]
    data = ai.json(
        "Profile setup (one time)", PROFILE_SYSTEM, PROFILE_PROMPT.format(text=clipped),
        required=["summary", "experience", "skills"], kind="write", demo=lambda: _rule_profile(clipped), max_tokens=2500,
    )
    return save_profile(db, data, clipped)


def save_profile(db: Database, data: dict[str, Any], clipped: str) -> dict[str, Any]:
    """Store facts read from a resume (by Seekwise's AI, the rules, or the user's chat AI over MCP)."""
    # skills: union of what the AI found and what our vocabulary finds in the original text,
    # but only skills that literally occur in the text (guards against invented skills)
    low = clipped.lower()
    ai_skills = [s for s in (data.get("skills") or []) if isinstance(s, str) and s.lower() in low]
    skills = list(dict.fromkeys(ai_skills + find_skills(clipped)))

    with db.tx() as c:
        c.execute("UPDATE profile_facts SET active = 0 WHERE source LIKE 'Your resume%'")
        ts = now_iso()
        if data.get("summary"):
            c.execute("INSERT INTO profile_facts(section, text, source, created_at) VALUES (?,?,?,?)", ("summary", data["summary"], "Your resume, summary", ts))
        for i, job in enumerate(data.get("experience") or [], 1):
            where = " at ".join(x for x in [job.get("title"), job.get("company")] if x) or f"section {i}"
            for b in job.get("bullets") or []:
                if isinstance(b, str) and b.strip():
                    c.execute("INSERT INTO profile_facts(section, text, source, created_at) VALUES (?,?,?,?)", ("experience", b.strip(), f"Your resume, {where}", ts))
        for s in skills:
            c.execute("INSERT INTO profile_facts(section, text, source, created_at) VALUES (?,?,?,?)", ("skill", s, "Your resume, skills", ts))
        for e in data.get("education") or []:
            if isinstance(e, str) and e.strip():
                c.execute("INSERT INTO profile_facts(section, text, source, created_at) VALUES (?,?,?,?)", ("education", e.strip(), "Your resume, education", ts))

    meta = {"name": data.get("name"), "headline": data.get("headline") or "", "years_experience": data.get("years_experience"),
            "roles_guess": data.get("roles_guess") or [], "raw_text": clipped}
    db.set_setting("profile_meta", meta)
    bump_profile_version(db)
    prefs = db.get_setting("preferences") or {}
    if prefs.get("experience_years") is None and meta["years_experience"] is not None:
        prefs["experience_years"] = meta["years_experience"]
        db.set_setting("preferences", prefs)
    n = db.one("SELECT COUNT(*) AS n FROM profile_facts WHERE active = 1")["n"]
    db.log("profile", f"Read your resume and saved {n} facts, {len(skills)} of them skills. Review them under My profile.")
    return {"facts": n, "skills": skills, "meta": {k: v for k, v in meta.items() if k != "raw_text"}}


def bump_profile_version(db: Database) -> int:
    v = int(db.get_setting("profile_version", 0)) + 1
    db.set_setting("profile_version", v)
    return v


def facts(db: Database, section: str | None = None) -> list[dict]:
    if section:
        return db.query("SELECT * FROM profile_facts WHERE active = 1 AND section = ? ORDER BY id", (section,))
    return db.query("SELECT * FROM profile_facts WHERE active = 1 ORDER BY CASE section WHEN 'summary' THEN 0 WHEN 'experience' THEN 1 WHEN 'skill' THEN 2 ELSE 3 END, id")


def skills(db: Database) -> list[str]:
    return [f["text"] for f in facts(db, "skill")]


def add_fact(db: Database, section: str, text: str, source: str) -> int:
    fid = db.execute("INSERT INTO profile_facts(section, text, source, created_at) VALUES (?,?,?,?)", (section, text.strip(), source, now_iso()))
    bump_profile_version(db)
    return fid


def remove_fact(db: Database, fact_id: int) -> None:
    db.execute("UPDATE profile_facts SET active = 0 WHERE id = ?", (fact_id,))
    bump_profile_version(db)


def compact_profile(db: Database, limit_chars: int = 2500) -> str:
    """Short profile sent with each scoring call (keeps tokens down)."""
    fs = facts(db)
    sk = ", ".join(f["text"] for f in fs if f["section"] == "skill")
    exp = [f["text"] for f in fs if f["section"] in ("summary", "experience")]
    out = f"Skills: {sk}\n" + "\n".join(f"- {e}" for e in exp)
    return out[:limit_chars]
