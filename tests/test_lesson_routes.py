import pytest

from hub import progress
from hub.db import connect


@pytest.fixture
def conn(app):
    c = connect(app.config["DATABASE"])
    yield c
    c.close()


def page(client, lesson_id="1.1"):
    return client.get(f"/lesson/{lesson_id}").get_data(as_text=True)


def test_set_status(client, conn):
    resp = client.post("/lesson/1.1/status", data={"status": "needs_revision"})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/lesson/1.1")
    assert progress.get_status(conn, "1.1") == "needs_revision"
    assert '<option value="needs_revision" selected>' in page(client)


def test_invalid_status_is_400(client, conn):
    resp = client.post("/lesson/1.1/status", data={"status": "bogus"})
    assert resp.status_code == 400
    assert progress.get_status(conn, "1.1") == "not_started"


@pytest.mark.parametrize("path", [
    "/lesson/9.9/status", "/lesson/9.9/checklist",
    "/lesson/9.9/notes", "/lesson/9.9/reflections",
    "/notes/999/edit", "/notes/999/delete",
])
def test_unknown_lesson_or_note_is_404(client, path):
    assert client.post(path, data={"status": "done", "body": "x",
                                   "confidence": "3", "learned": "x"}).status_code == 404


def test_checklist_save_and_render(client, conn):
    resp = client.post("/lesson/1.1/checklist", data={"done": ["0", "2"]})
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("#checklist")
    assert progress.get_checklist_done(conn, "1.1") == {0, 2}
    html = page(client)
    assert html.count("checked>") == 2
    assert "disabled" not in html


def test_checklist_index_out_of_range_is_400(client):
    # Lesson 1.1 has 3 checklist items.
    assert client.post("/lesson/1.1/checklist", data={"done": "3"}).status_code == 400


def test_note_lifecycle(client, conn):
    resp = client.post("/lesson/1.1/notes", data={"body": "My **bold** note"})
    assert resp.status_code == 302
    (note,) = progress.list_notes(conn, "1.1")
    assert "<strong>bold</strong>" in page(client)

    edit = client.get(f"/notes/{note['id']}/edit")
    assert edit.status_code == 200
    assert "My **bold** note" in edit.get_data(as_text=True)

    resp = client.post(f"/notes/{note['id']}/edit", data={"body": "Changed"})
    assert resp.headers["Location"].endswith(f"#note-{note['id']}")
    html = page(client)
    assert "Changed" in html and "My **bold** note" not in html

    resp = client.post(f"/notes/{note['id']}/delete")
    assert resp.status_code == 302
    assert progress.list_notes(conn, "1.1") == []
    assert "No notes yet." in page(client)


def test_empty_note_is_400(client, conn):
    assert client.post("/lesson/1.1/notes", data={"body": "  "}).status_code == 400
    assert progress.list_notes(conn, "1.1") == []


def test_reflection_saved_and_shown_newest_first(client, conn):
    client.post("/lesson/1.1/reflections",
                data={"learned": "OLDER", "confusing": "", "explain": "", "confidence": "2"})
    resp = client.post("/lesson/1.1/reflections",
                       data={"learned": "NEWER", "confusing": "loops", "explain": "it loops",
                             "confidence": "4"})
    assert resp.status_code == 302
    html = page(client)
    assert html.index("NEWER") < html.index("OLDER")
    assert "confidence 4/5" in html
    # Curriculum shows the latest confidence.
    assert "<td>4</td>" in client.get("/curriculum").get_data(as_text=True)


@pytest.mark.parametrize("conf", ["0", "6", "", "x"])
def test_reflection_bad_confidence_is_400(client, conn, conf):
    resp = client.post("/lesson/1.1/reflections",
                       data={"learned": "x", "confidence": conf})
    assert resp.status_code == 400
    assert progress.list_reflections(conn, "1.1") == []


XSS = '<script>alert(1)</script><img src=x onerror=alert(2)>[link](javascript:alert(3))'


def test_note_html_is_sanitized(client):
    client.post("/lesson/1.1/notes", data={"body": XSS})
    html = page(client)
    assert "<script>alert(1)" not in html
    assert "onerror" not in html
    assert "javascript:" not in html


def test_reflection_html_is_sanitized(client):
    client.post("/lesson/1.1/reflections",
                data={"learned": XSS, "confusing": XSS, "explain": XSS, "confidence": "3"})
    html = page(client)
    assert "<script>alert(1)" not in html
    assert "onerror" not in html
    assert "javascript:" not in html


def test_note_edit_form_escapes_raw_body(client, conn):
    client.post("/lesson/1.1/notes", data={"body": "</textarea><script>x</script>"})
    (note,) = progress.list_notes(conn, "1.1")
    html = client.get(f"/notes/{note['id']}/edit").get_data(as_text=True)
    assert "<script>x</script>" not in html
    assert "&lt;/textarea&gt;" in html
