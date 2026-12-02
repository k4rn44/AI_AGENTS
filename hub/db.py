"""SQLite schema and connection helpers. The schema lives only here."""
import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA_VERSION = 1

STATUSES = ("not_started", "in_progress", "done", "needs_revision")
LAB_TOOLS = ("Claude Code", "Codex", "Copilot", "own agent", "other")

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS lesson_progress (
    lesson_id   TEXT PRIMARY KEY,
    status      TEXT NOT NULL DEFAULT 'not_started'
                CHECK (status IN ({", ".join(repr(s) for s in STATUSES)})),
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS checklist_state (
    lesson_id   TEXT NOT NULL,
    item_index  INTEGER NOT NULL CHECK (item_index >= 0),
    done        INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    PRIMARY KEY (lesson_id, item_index)
);

CREATE TABLE IF NOT EXISTS notes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id   TEXT NOT NULL,
    body_md     TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_lesson ON notes (lesson_id);

CREATE TABLE IF NOT EXISTS reflections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id   TEXT NOT NULL,
    learned     TEXT NOT NULL DEFAULT '',
    confusing   TEXT NOT NULL DEFAULT '',
    explain     TEXT NOT NULL DEFAULT '',
    confidence  INTEGER NOT NULL CHECK (confidence BETWEEN 1 AND 5),
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reflections_lesson
    ON reflections (lesson_id, created_at);

CREATE TABLE IF NOT EXISTS flashcard_state (
    card_id          TEXT PRIMARY KEY,
    box              INTEGER NOT NULL DEFAULT 1 CHECK (box BETWEEN 1 AND 5),
    due_date         TEXT NOT NULL,
    last_reviewed_at TEXT
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_stage    INTEGER NOT NULL,
    score         INTEGER NOT NULL CHECK (score >= 0),
    total         INTEGER NOT NULL CHECK (total >= 0),
    answers_json  TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    CHECK (score <= total)
);

CREATE TABLE IF NOT EXISTS lab_log (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT NOT NULL,
    lesson_id      TEXT,
    tool           TEXT NOT NULL
                   CHECK (tool IN ({", ".join(repr(t) for t in LAB_TOOLS)})),
    prompt         TEXT NOT NULL DEFAULT '',
    what_happened  TEXT NOT NULL DEFAULT '',
    learned        TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lab_log_lesson ON lab_log (lesson_id);

CREATE TABLE IF NOT EXISTS journal (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    body_md     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (
    key    TEXT PRIMARY KEY,
    value  TEXT
);
"""

# Tables included in backups, in a stable order.
USER_TABLES = (
    "lesson_progress", "checklist_state", "notes", "reflections",
    "flashcard_state", "quiz_attempts", "lab_log", "journal", "meta",
)


def utcnow_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path):
    conn = connect(path)
    try:
        with conn:
            conn.executescript(SCHEMA)
            conn.execute(
                "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
                ("schema_version", str(SCHEMA_VERSION)),
            )
    finally:
        conn.close()
