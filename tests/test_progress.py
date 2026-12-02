import pytest

from hub import progress
from hub.db import connect, init_db


@pytest.fixture
def conn(tmp_path):
    path = str(tmp_path / "p.db")
    init_db(path)
    c = connect(path)
    yield c
    c.close()


def test_status_defaults_to_not_started(conn):
    assert progress.get_status(conn, "1.1") == "not_started"


def test_set_status_inserts_then_updates(conn):
    progress.set_status(conn, "1.1", "in_progress")
    progress.set_status(conn, "1.1", "done")
    assert progress.get_status(conn, "1.1") == "done"
    assert conn.execute("SELECT COUNT(*) FROM lesson_progress").fetchone()[0] == 1


@pytest.mark.parametrize("bad", ["", None, "finished", "DONE"])
def test_set_status_rejects_unknown(conn, bad):
    with pytest.raises(ValueError):
        progress.set_status(conn, "1.1", bad)


def test_save_checklist_replaces_state(conn):
    progress.save_checklist(conn, "1.1", 3, ["0", "2"])
    assert progress.get_checklist_done(conn, "1.1") == {0, 2}
    progress.save_checklist(conn, "1.1", 3, ["1"])
    assert progress.get_checklist_done(conn, "1.1") == {1}
    progress.save_checklist(conn, "1.1", 3, [])
    assert progress.get_checklist_done(conn, "1.1") == set()


def test_checklist_is_per_lesson(conn):
    progress.save_checklist(conn, "1.1", 2, ["0"])
    assert progress.get_checklist_done(conn, "1.2") == set()


@pytest.mark.parametrize("bad", [["3"], ["-1"], ["x"], [None]])
def test_save_checklist_rejects_bad_index(conn, bad):
    progress.save_checklist(conn, "1.1", 3, ["0"])
    with pytest.raises(ValueError):
        progress.save_checklist(conn, "1.1", 3, bad)
    assert progress.get_checklist_done(conn, "1.1") == {0}  # unchanged


def test_note_add_update_delete(conn):
    note_id = progress.add_note(conn, "1.1", "  first  ")
    note = progress.get_note(conn, note_id)
    assert note["body_md"] == "first"
    assert note["lesson_id"] == "1.1"
    progress.update_note(conn, note_id, "second")
    assert progress.get_note(conn, note_id)["body_md"] == "second"
    progress.delete_note(conn, note_id)
    assert progress.get_note(conn, note_id) is None


@pytest.mark.parametrize("bad", ["", "   \n", None])
def test_empty_note_rejected(conn, bad):
    with pytest.raises(ValueError):
        progress.add_note(conn, "1.1", bad)
    note_id = progress.add_note(conn, "1.1", "ok")
    with pytest.raises(ValueError):
        progress.update_note(conn, note_id, bad)
    assert progress.get_note(conn, note_id)["body_md"] == "ok"


def test_list_notes_newest_first_and_per_lesson(conn):
    a = progress.add_note(conn, "1.1", "a")
    b = progress.add_note(conn, "1.1", "b")
    progress.add_note(conn, "1.2", "other")
    assert [n["id"] for n in progress.list_notes(conn, "1.1")] == [b, a]


def test_add_reflection_and_history_order(conn):
    first = progress.add_reflection(conn, "1.1", "l", "c", "e", "2")
    second = progress.add_reflection(conn, "1.1", "l2", "", "", 4)
    rows = progress.list_reflections(conn, "1.1")
    assert [r["id"] for r in rows] == [second, first]
    assert rows[0]["confidence"] == 4
    assert rows[1]["learned"] == "l"


@pytest.mark.parametrize("bad", [0, 6, "", None, "abc", "3.5"])
def test_reflection_rejects_bad_confidence(conn, bad):
    with pytest.raises(ValueError):
        progress.add_reflection(conn, "1.1", "l", "c", "e", bad)


def test_reflection_rejects_all_empty_fields(conn):
    with pytest.raises(ValueError):
        progress.add_reflection(conn, "1.1", " ", "", None, 3)
