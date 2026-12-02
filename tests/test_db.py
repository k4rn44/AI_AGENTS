import sqlite3

import pytest

from hub import db


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "t.db"
    db.init_db(str(path))
    c = db.connect(str(path))
    yield c
    c.close()


def test_all_tables_created(conn):
    names = {r["name"] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert set(db.USER_TABLES) <= names


def test_schema_version_recorded(conn):
    row = conn.execute("SELECT value FROM meta WHERE key = ?", ("schema_version",)).fetchone()
    assert row["value"] == str(db.SCHEMA_VERSION)


def test_init_is_idempotent(tmp_path):
    path = str(tmp_path / "t.db")
    db.init_db(path)
    db.init_db(path)
    c = db.connect(path)
    assert c.execute("SELECT COUNT(*) FROM meta").fetchone()[0] == 1
    c.close()


@pytest.mark.parametrize("sql, params", [
    ("INSERT INTO lesson_progress VALUES (?, ?, ?)", ("1.1", "finished", "t")),
    ("INSERT INTO reflections (lesson_id, confidence, created_at) VALUES (?, ?, ?)", ("1.1", 6, "t")),
    ("INSERT INTO reflections (lesson_id, confidence, created_at) VALUES (?, ?, ?)", ("1.1", 0, "t")),
    ("INSERT INTO flashcard_state VALUES (?, ?, ?, ?)", ("c1", 6, "2026-01-01", None)),
    ("INSERT INTO checklist_state VALUES (?, ?, ?)", ("1.1", 0, 2)),
    ("INSERT INTO lab_log (title, tool, created_at, updated_at) VALUES (?, ?, ?, ?)",
     ("t", "ChatGPT", "t", "t")),
    ("INSERT INTO quiz_attempts (quiz_stage, score, total, answers_json, created_at) "
     "VALUES (?, ?, ?, ?, ?)", (1, 5, 3, "[]", "t")),
])
def test_check_constraints_reject_bad_values(conn, sql, params):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql, params)


def test_valid_rows_accepted(conn):
    conn.execute("INSERT INTO lesson_progress VALUES (?, ?, ?)", ("1.1", "needs_revision", "t"))
    conn.execute("INSERT INTO lab_log (title, tool, created_at, updated_at) VALUES (?, ?, ?, ?)",
                 ("t", "Claude Code", "t", "t"))
    conn.execute("INSERT INTO checklist_state VALUES (?, ?, ?)", ("1.1", 0, 1))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO checklist_state VALUES (?, ?, ?)", ("1.1", 0, 0))
