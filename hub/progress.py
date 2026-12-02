"""Per-lesson user data: status, checklist, notes, reflections.

Functions take an open sqlite3 connection and commit their own changes.
Invalid input raises ValueError; callers turn that into a 400.
"""
from .db import STATUSES, utcnow_iso


def get_status(conn, lesson_id):
    row = conn.execute(
        "SELECT status FROM lesson_progress WHERE lesson_id = ?", (lesson_id,)
    ).fetchone()
    return row["status"] if row else "not_started"


def set_status(conn, lesson_id, status):
    if status not in STATUSES:
        raise ValueError(f"unknown status: {status!r}")
    with conn:
        conn.execute(
            """
            INSERT INTO lesson_progress (lesson_id, status, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT (lesson_id) DO UPDATE
                SET status = excluded.status, updated_at = excluded.updated_at
            """,
            (lesson_id, status, utcnow_iso()),
        )


def get_checklist_done(conn, lesson_id):
    return {
        r["item_index"]
        for r in conn.execute(
            "SELECT item_index FROM checklist_state WHERE lesson_id = ? AND done = 1",
            (lesson_id,),
        )
    }


def save_checklist(conn, lesson_id, item_count, done_indices):
    """Replace the checklist state: items in done_indices are done, others not."""
    done = set()
    for raw in done_indices:
        try:
            index = int(raw)
        except (TypeError, ValueError):
            raise ValueError(f"bad checklist index: {raw!r}") from None
        if not 0 <= index < item_count:
            raise ValueError(f"checklist index out of range: {index}")
        done.add(index)
    with conn:
        for index in range(item_count):
            conn.execute(
                """
                INSERT INTO checklist_state (lesson_id, item_index, done)
                VALUES (?, ?, ?)
                ON CONFLICT (lesson_id, item_index) DO UPDATE SET done = excluded.done
                """,
                (lesson_id, index, int(index in done)),
            )


def _clean_body(body):
    body = (body or "").strip()
    if not body:
        raise ValueError("note body is empty")
    return body


def list_notes(conn, lesson_id):
    return conn.execute(
        "SELECT * FROM notes WHERE lesson_id = ? ORDER BY created_at DESC, id DESC",
        (lesson_id,),
    ).fetchall()


def get_note(conn, note_id):
    return conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()


def add_note(conn, lesson_id, body):
    body = _clean_body(body)
    now = utcnow_iso()
    with conn:
        cur = conn.execute(
            "INSERT INTO notes (lesson_id, body_md, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (lesson_id, body, now, now),
        )
    return cur.lastrowid


def update_note(conn, note_id, body):
    body = _clean_body(body)
    with conn:
        conn.execute(
            "UPDATE notes SET body_md = ?, updated_at = ? WHERE id = ?",
            (body, utcnow_iso(), note_id),
        )


def delete_note(conn, note_id):
    with conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))


def list_reflections(conn, lesson_id):
    return conn.execute(
        "SELECT * FROM reflections WHERE lesson_id = ? "
        "ORDER BY created_at DESC, id DESC",
        (lesson_id,),
    ).fetchall()


def add_reflection(conn, lesson_id, learned, confusing, explain, confidence):
    try:
        confidence = int(confidence)
    except (TypeError, ValueError):
        raise ValueError(f"bad confidence: {confidence!r}") from None
    if not 1 <= confidence <= 5:
        raise ValueError(f"confidence must be 1-5, got {confidence}")
    fields = [(f or "").strip() for f in (learned, confusing, explain)]
    if not any(fields):
        raise ValueError("reflection is empty")
    with conn:
        cur = conn.execute(
            "INSERT INTO reflections "
            "(lesson_id, learned, confusing, explain, confidence, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (lesson_id, *fields, confidence, utcnow_iso()),
        )
    return cur.lastrowid
