"""Short LinkedIn messages the user sends themselves. Seekwise never sends anything."""
from __future__ import annotations

import re
from typing import Any

from . import profile
from .ai import AIClient
from .ai.prompts import OUTREACH_PROMPT, OUTREACH_SYSTEM
from .db import Database, now_iso

LIMITS = {"Connection note": 200, "Referral ask": 300, "Follow-up": 600}


def fit(text: str, limit: int) -> str:
    """Trim to the limit at a sentence or word boundary."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (". ", "! ", "? "):
        i = cut.rfind(sep)
        if i > limit * 0.6:
            return cut[: i + 1]
    return cut[: cut.rfind(" ")].rstrip(",;:-") + "."


def _demo(job: dict, kind: str, recipient: str, facts: list[dict], limit: int) -> dict:
    exp = next((f["text"] for f in facts if f["section"] == "experience"), "")
    hi = "Hi" if not recipient or recipient.lower().startswith(("recruiter", "hiring", "engineering")) else f"Hi {recipient.split()[0]}"
    if kind == "Referral ask":
        t = f"{hi}, I'm interested in the {job['title']} role at {job['company']}. {exp.rstrip('.')}. Would you be open to referring me? Happy to share my resume."
    elif kind == "Follow-up":
        t = f"{hi}, I applied for the {job['title']} role at {job['company']} and wanted to follow up. {exp.rstrip('.')}. I'd be glad to talk whenever suits you. Thank you!"
    else:
        t = f"{hi}, I applied for the {job['title']} role at {job['company']}. {exp.rstrip('.')}. Would love to connect!"
    return {"text": fit(t, limit)}


def draft(db: Database, ai: AIClient, job_id: int, kind: str = "Connection note", recipient: str = "Hiring manager") -> dict[str, Any]:
    job = db.one("SELECT * FROM jobs WHERE id = ?", (job_id,))
    if not job:
        raise ValueError("Job not found")
    limit = LIMITS.get(kind, 200)
    facts = profile.facts(db)
    fact_txt = "\n".join(f"- {f['text']}" for f in facts if f["section"] in ("summary", "experience"))[:2500]
    prompt = OUTREACH_PROMPT.format(facts=fact_txt, title=job["title"], company=job["company"], kind=kind, recipient=recipient, limit=limit, target=int(limit * 0.85))
    res = ai.json("Outreach drafts", OUTREACH_SYSTEM, prompt, required=["text"], kind="write", job_id=job_id,
                  demo=lambda: _demo(job, kind, recipient, facts, limit), max_tokens=300)
    text = str(res["text"]).strip()
    if len(text) > limit and not ai.is_demo:
        res = ai.json("Outreach drafts", OUTREACH_SYSTEM, prompt + f"\nYour last draft was {len(text)} characters. Rewrite it under {int(limit * 0.8)}.",
                      required=["text"], kind="write", job_id=job_id, max_tokens=300)
        text = str(res["text"]).strip()
    text = fit(text, limit)
    oid = db.execute("INSERT INTO outreach(job_id, recipient, kind, text, created_at) VALUES (?,?,?,?,?)", (job_id, recipient, kind, text, now_iso()))
    db.log("outreach", f"Drafted a {len(text)}-character {kind.lower()} for {job['company']}. Copy it and send it yourself.")
    return {"id": oid, "text": text, "limit": limit}
