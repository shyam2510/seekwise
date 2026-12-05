"""SQLite storage. One file on the user's machine; nothing is shared.

The schema is plain SQL so it can move to Postgres later with few changes.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Every fact about the user carries where it came from. Tailored resumes may only use these.
CREATE TABLE IF NOT EXISTS profile_facts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    section    TEXT NOT NULL,          -- summary | experience | skill | education | project | other
    text       TEXT NOT NULL,
    source     TEXT NOT NULL,          -- e.g. "Your resume, job 1" or "Your answer, 5 Dec 2026"
    created_at TEXT NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS jobs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint  TEXT UNIQUE NOT NULL, -- normalised company|title|city, used for de-duplication
    source       TEXT NOT NULL,
    source_id    TEXT,
    title        TEXT NOT NULL,
    company      TEXT NOT NULL,
    city         TEXT,
    mode         TEXT,                 -- Onsite | Hybrid | Remote
    exp_min      REAL,
    exp_max      REAL,
    ctc_min_lpa  REAL,
    ctc_max_lpa  REAL,
    notice       TEXT,
    company_kind TEXT,
    category     TEXT,
    url          TEXT,
    apply_url    TEXT,
    description  TEXT,
    posted_at    TEXT,
    found_at     TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'new',   -- new | hidden | filtered | expired
    filter_reason TEXT
);

CREATE TABLE IF NOT EXISTS job_scores (
    job_id          INTEGER NOT NULL,
    profile_version INTEGER NOT NULL,
    score           INTEGER NOT NULL,
    reasons         TEXT NOT NULL,     -- JSON list
    gaps            TEXT NOT NULL,     -- JSON list
    model           TEXT,
    created_at      TEXT NOT NULL,
    PRIMARY KEY (job_id, profile_version)
);

CREATE TABLE IF NOT EXISTS applications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     INTEGER UNIQUE NOT NULL,
    stage      TEXT NOT NULL,          -- saved | ready | applied | interview | offer | closed
    note       TEXT,
    updated_at TEXT NOT NULL,
    applied_at TEXT
);

CREATE TABLE IF NOT EXISTS resumes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     INTEGER NOT NULL,
    lines      TEXT NOT NULL,          -- JSON list of {section, text, fact_ids, change}
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resume_questions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     INTEGER NOT NULL,
    skill      TEXT NOT NULL,
    question   TEXT NOT NULL,
    state      TEXT NOT NULL DEFAULT 'open',  -- open | yes | no
    answer     TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (job_id, skill)
);

CREATE TABLE IF NOT EXISTS outreach (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     INTEGER,
    recipient  TEXT NOT NULL,
    kind       TEXT NOT NULL,
    text       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'Draft',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_log (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     TEXT NOT NULL,
    kind   TEXT NOT NULL,
    text   TEXT NOT NULL,
    tokens INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ai_calls (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    day        TEXT NOT NULL,
    feature    TEXT NOT NULL,
    provider   TEXT NOT NULL,
    model      TEXT NOT NULL,
    tokens_in  INTEGER NOT NULL,
    tokens_out INTEGER NOT NULL,
    cost_inr   REAL NOT NULL,
    job_id     INTEGER,
    ok         INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS suggestions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,          -- drift
    payload    TEXT NOT NULL,          -- JSON
    state      TEXT NOT NULL DEFAULT 'open',  -- open | accepted | declined
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS email_seen (
    message_id TEXT PRIMARY KEY,
    seen_at    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_ai_calls_day ON ai_calls(day);
"""


def now_iso() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def today() -> str:
    return date.today().isoformat()


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if self.path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._conn.executescript(SCHEMA)
        self._conn.commit()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def query(self, sql: str, params: tuple | list = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def one(self, sql: str, params: tuple | list = ()) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: tuple | list = ()) -> int:
        with self.tx() as c:
            cur = c.execute(sql, params)
            return cur.lastrowid

    # ---- settings (JSON values) ----
    def get_setting(self, key: str, default: Any = None) -> Any:
        row = self.one("SELECT value FROM settings WHERE key = ?", (key,))
        return json.loads(row["value"]) if row else default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value)),
        )

    # ---- activity log ----
    def log(self, kind: str, text: str, tokens: int = 0) -> None:
        self.execute("INSERT INTO activity_log(ts, kind, text, tokens) VALUES(?,?,?,?)", (now_iso(), kind, text, tokens))

    def wipe(self) -> None:
        with self.tx() as c:
            for t in ["settings", "profile_facts", "jobs", "job_scores", "applications", "resumes", "resume_questions",
                      "outreach", "activity_log", "ai_calls", "suggestions", "email_seen"]:
                c.execute(f"DELETE FROM {t}")
