"""Notice when what the user does drifts from what they said they want.

Python does the counting. The AI is only asked to word the suggestion.
A suggestion appears only after enough evidence, and a "no" silences it for 30 days.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from .ai import AIClient, AIError
from .ai.prompts import DRIFT_PROMPT, DRIFT_SYSTEM
from .db import Database, now_iso
from .matching import categorize

MIN_APPLICATIONS = 5
THRESHOLD = 0.6
QUIET_DAYS = 30
ACTIVE_STAGES = ("ready", "applied", "interview", "offer", "closed")


def stated_categories(prefs: dict[str, Any]) -> list[str]:
    cats = [categorize(r) for r in prefs.get("roles") or []]
    return list(dict.fromkeys(c for c in cats if c != "Other"))


def actual_counts(db: Database, limit: int = 20) -> Counter:
    rows = db.query(
        f"SELECT j.category FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.stage IN ({','.join('?' * len(ACTIVE_STAGES))}) ORDER BY a.updated_at DESC LIMIT ?",
        (*ACTIVE_STAGES, limit),
    )
    return Counter(r["category"] or "Other" for r in rows)


def check(db: Database, ai: AIClient) -> dict | None:
    prefs = db.get_setting("preferences") or {}
    stated = stated_categories(prefs)
    counts = actual_counts(db)
    n = sum(counts.values())
    if not stated or n < MIN_APPLICATIONS:
        return None
    top, k = counts.most_common(1)[0]
    if top in stated or top == "Other" or k / n < THRESHOLD:
        return None
    if db.one("SELECT id FROM suggestions WHERE kind='drift' AND state='open'"):
        return None
    cutoff = (datetime.now() - timedelta(days=QUIET_DAYS)).isoformat()
    for s in db.query("SELECT payload FROM suggestions WHERE kind='drift' AND state='declined' AND resolved_at > ?", (cutoff,)):
        if json.loads(s["payload"]).get("actual") == top:
            return None

    stated_txt = " and ".join(stated).lower()
    fallback = {"message": f"You set out looking for {stated_txt} roles, but {k} of your last {n} applications were {top.lower()} roles. Should I search for {top.lower()} roles too?"}
    try:
        msg = ai.json("Drift suggestions", DRIFT_SYSTEM, DRIFT_PROMPT.format(stated=stated_txt, n=n, k=k, actual=top.lower()),
                      required=["message"], demo=lambda: fallback, max_tokens=150)["message"]
    except AIError:
        msg = fallback["message"]
    payload = {"stated": stated, "actual": top, "k": k, "n": n, "message": msg}
    db.execute("INSERT INTO suggestions(kind, payload, created_at) VALUES ('drift', ?, ?)", (json.dumps(payload), now_iso()))
    db.log("drift", f"Noticed {k} of your last {n} applications were {top.lower()} roles. Asked whether to widen the search.")
    return payload


def resolve(db: Database, suggestion_id: int, action: str) -> str:
    row = db.one("SELECT * FROM suggestions WHERE id = ? AND state = 'open'", (suggestion_id,))
    if not row:
        raise ValueError("That suggestion was already answered.")
    p = json.loads(row["payload"])
    prefs = db.get_setting("preferences") or {}
    roles = list(prefs.get("roles") or [])
    new_role = p["actual"].replace(" / ", " ").replace(" and ", " ")
    if action == "both":
        if new_role not in roles:
            roles.append(new_role)
        msg = f"From the next run I'll search {', '.join(roles)} roles."
        state = "accepted"
    elif action == "switch":
        roles = [new_role]
        msg = f"From the next run I'll search {new_role} roles only."
        state = "accepted"
    else:
        msg = f"Got it. I'll keep to your original goal and won't ask about this again for {QUIET_DAYS} days."
        state = "declined"
    prefs["roles"] = roles
    db.set_setting("preferences", prefs)
    db.execute("UPDATE suggestions SET state = ?, resolved_at = ? WHERE id = ?", (state, now_iso(), suggestion_id))
    db.log("drift", f"You answered the drift suggestion. {msg}")
    return msg
