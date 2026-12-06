"""Optional, read-only job-email watcher (IMAP).

* Opens the inbox with `readonly=True` and fetches with BODY.PEEK, so nothing is
  marked as read, moved, sent or deleted.
* Only job-related emails are looked at further; nothing else is stored.
* The email app password lives in the OS keychain. Disconnecting deletes it.
"""
from __future__ import annotations

import email
import imaplib
import re
from datetime import date, timedelta
from email.header import decode_header, make_header
from typing import Any

from .config import get_secret, set_secret
from .db import Database, now_iso

RULES = [
    ("offer", re.compile(r"offer letter|pleased to offer|job offer", re.I)),
    ("interview", re.compile(r"interview|next round|schedule (a|your) (call|chat)|assessment|technical round|hr round", re.I)),
    ("rejected", re.compile(r"unfortunately|not (be )?moving forward|regret to inform|other candidates|not been selected", re.I)),
    ("received", re.compile(r"application (has been )?received|thank(s| you) for applying|received your application|application submitted|we have your application", re.I)),
]
ALERT_SENDERS = re.compile(r"linkedin|naukri|indeed|glassdoor|foundit|instahyre|stepstone|adzuna|cutshort|hirist", re.I)
STAGE_FOR = {"received": "applied", "interview": "interview", "offer": "offer", "rejected": "closed"}
ORDER = ["saved", "ready", "applied", "interview", "offer", "closed"]


def _h(v: str | None) -> str:
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def classify(sender: str, subject: str, body: str) -> str | None:
    text = f"{subject}\n{body[:2000]}"
    if ALERT_SENDERS.search(sender) and re.search(r"job|alert|recommend|match", subject, re.I):
        return "alert"
    for kind, pat in RULES:
        if pat.search(text):
            return kind
    return None


def _company_key(name: str) -> str:
    words = [w for w in re.split(r"[^a-z0-9]+", name.lower()) if len(w) >= 3 and w not in {"private", "limited", "pvt", "ltd", "india", "technologies", "solutions", "the"}]
    return words[0] if words else ""


PROVIDERS = {
    "gmail.com": "imap.gmail.com", "googlemail.com": "imap.gmail.com",
    "outlook.com": "outlook.office365.com", "hotmail.com": "outlook.office365.com", "live.com": "outlook.office365.com",
    "yahoo.com": "imap.mail.yahoo.com", "yahoo.co.in": "imap.mail.yahoo.com", "ymail.com": "imap.mail.yahoo.com",
    "icloud.com": "imap.mail.me.com", "me.com": "imap.mail.me.com",
    "zoho.com": "imap.zoho.com", "zohomail.in": "imap.zoho.in", "rediffmail.com": "imap.rediffmail.com",
}


def guess_host(email_address: str) -> str:
    domain = (email_address or "").rsplit("@", 1)[-1].strip().lower()
    return PROVIDERS.get(domain) or (f"imap.{domain}" if domain else "")


def friendly_login_error(host: str, err: Exception) -> str:
    text = str(err)
    low = text.lower()
    google = "gmail" in host
    if "application-specific password required" in low or "web login required" in low:
        return ("Google needs an app password here, not your normal Gmail password. "
                "Turn on 2-Step Verification in your Google account, then use \"Get my code from Google\".")
    if "authenticationfailed" in low or "invalid credentials" in low or "login failed" in low or "authentication failed" in low:
        return ("That code didn't work. Create a new app password and paste it again." if google
                else "The email address or app password didn't work. Check both and try again.")
    if host in PROVIDERS.values() and ("getaddrinfo" in low or "timed out" in low or "unreachable" in low or "name or service" in low):
        return f"Couldn't reach {host}. Check your internet connection and try again."
    if "getaddrinfo" in low or "name or service not known" in low or "nodename nor servname" in low:
        return f"Couldn't find the mail server {host}. Pick \"Other provider\" and enter your provider's IMAP server."
    return f"Couldn't connect to {host}: {text}"


def connect(db: Database, host: str | None, user: str, password: str) -> dict[str, Any]:
    user = (user or "").strip()
    password = (password or "").replace(" ", "").strip()   # Google shows the code in groups of four
    if "@" not in user:
        return {"ok": False, "message": "Enter your full email address."}
    if not password:
        return {"ok": False, "message": "Paste the app password (the 16-letter code)."}
    host = (host or "").strip() or guess_host(user)
    try:
        m = imaplib.IMAP4_SSL(host, timeout=20)
        m.login(user, password)
        m.select("INBOX", readonly=True)
        m.logout()
    except Exception as e:
        return {"ok": False, "message": friendly_login_error(host, e)}
    where = set_secret("email_password", password)
    srcs = db.get_setting("sources") or {}
    srcs["email"] = {**srcs.get("email", {}), "enabled": True, "host": host, "user": user}
    db.set_setting("sources", srcs)
    db.log("email", f"Connected {user} read-only. Only job-related emails are read.")
    found = ""
    try:
        res = scan(db)
        if res.get("ok"):
            n = sum(res[k] for k in ("received", "interview", "rejected", "offer", "alert"))
            found = f" Found {n} job-related email{'s' if n != 1 else ''} from the last {int(srcs['email'].get('days') or 14)} days."
    except Exception:
        pass
    note = "" if where == "keychain" else " (No system keychain found, so the code is kept in the local data folder.)"
    return {"ok": True, "message": f"Connected, read-only.{found}{note}"}


def disconnect(db: Database) -> None:
    set_secret("email_password", None)
    srcs = db.get_setting("sources") or {}
    srcs["email"] = {**srcs.get("email", {}), "enabled": False, "user": ""}
    db.set_setting("sources", srcs)
    db.execute("DELETE FROM email_seen")
    db.log("email", "Email disconnected. Stored access deleted.")


def apply_event(db: Database, kind: str, sender: str, subject: str) -> str | None:
    """Move the matching application forward. Returns a log line or None."""
    target = STAGE_FOR.get(kind)
    if not target:
        return None
    hay = f"{sender} {subject}".lower()
    for a in db.query("SELECT a.id, a.stage, j.company, j.title FROM applications a JOIN jobs j ON j.id = a.job_id"):
        key = _company_key(a["company"])
        if not key or key not in hay:
            continue
        if target != "closed" and ORDER.index(target) <= ORDER.index(a["stage"]):
            return None
        db.execute("UPDATE applications SET stage=?, updated_at=?, note=? WHERE id=?", (target, now_iso(), subject[:120], a["id"]))
        return f"Read an email from {a['company']} ({subject[:80]}). Moved {a['title']} to {target.capitalize()}."
    return None


def scan(db: Database) -> dict[str, Any]:
    cfg = (db.get_setting("sources") or {}).get("email") or {}
    if not cfg.get("enabled"):
        return {"ok": False, "message": "Email is not connected."}
    pw = get_secret("email_password")
    if not pw:
        return {"ok": False, "message": "Email password missing. Connect again in Settings."}
    since = (date.today() - timedelta(days=int(cfg.get("days") or 14))).strftime("%d-%b-%Y")
    counts = {"received": 0, "interview": 0, "rejected": 0, "offer": 0, "alert": 0, "moved": 0}
    m = imaplib.IMAP4_SSL(cfg.get("host") or "imap.gmail.com", timeout=30)
    try:
        m.login(cfg["user"], pw)
        m.select("INBOX", readonly=True)
        _, data = m.search(None, "SINCE", since)
        ids = (data[0] or b"").split()[-300:]
        for i in ids:
            _, msg_data = m.fetch(i, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT MESSAGE-ID)] BODY.PEEK[TEXT]<0.3000>)")
            parts = [p[1] for p in msg_data if isinstance(p, tuple)]
            if not parts:
                continue
            hdr = email.message_from_bytes(parts[0])
            mid = hdr.get("Message-ID") or f"{cfg['user']}:{i.decode()}"
            if db.one("SELECT 1 FROM email_seen WHERE message_id=?", (mid,)):
                continue
            sender, subject = _h(hdr.get("From")), _h(hdr.get("Subject"))
            body = parts[1].decode("utf-8", errors="ignore") if len(parts) > 1 else ""
            kind = classify(sender, subject, body)
            db.execute("INSERT OR IGNORE INTO email_seen(message_id, seen_at) VALUES (?,?)", (mid, now_iso()))
            if not kind:
                continue
            counts[kind] += 1
            line = apply_event(db, kind, sender, subject)
            if line:
                counts["moved"] += 1
                db.log("email", line)
    finally:
        try:
            m.logout()
        except Exception:
            pass
    if counts["alert"]:
        db.log("email", f"Saw {counts['alert']} job-alert emails. Open any that look good and paste the link in the job feed.")
    return {"ok": True, **counts}
