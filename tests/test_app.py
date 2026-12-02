import pytest

from hub import create_app
from hub.content import ContentError
from hub.db import connect, utcnow_iso

from conftest import write

NAV_PATHS = ["/", "/curriculum", "/flashcards", "/quizzes", "/lab-log",
             "/journal", "/search", "/backup"]


@pytest.mark.parametrize("path", NAV_PATHS)
def test_nav_pages_load(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    for target in NAV_PATHS:
        assert f'href="{target}"' in html


def test_curriculum_lists_lesson_with_defaults(client):
    html = client.get("/curriculum").get_data(as_text=True)
    assert "Stage 1: Foundations" in html
    assert 'href="/lesson/1.1"' in html
    assert "What an agent is: the loop" in html
    assert "Not started" in html
    assert "—" in html


def test_curriculum_shows_status_and_latest_confidence(app, client):
    conn = connect(app.config["DATABASE"])
    with conn:
        conn.execute("INSERT INTO lesson_progress VALUES (?, ?, ?)",
                     ("1.1", "in_progress", utcnow_iso()))
        conn.execute("INSERT INTO reflections (lesson_id, confidence, created_at) "
                     "VALUES (?, ?, ?)", ("1.1", 2, "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO reflections (lesson_id, confidence, created_at) "
                     "VALUES (?, ?, ?)", ("1.1", 4, "2026-02-01T00:00:00+00:00"))
    conn.close()
    html = client.get("/curriculum").get_data(as_text=True)
    assert "In progress" in html
    assert "<td>4</td>" in html


def test_lesson_page_renders_markdown(client):
    resp = client.get("/lesson/1.1")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "<h2>Concept</h2>" in html
    assert '<code class="language-python">' in html
    assert "Describe an agent as a model calling tools in a loop" in html
    assert "Run the lab script and read its output" in html


def test_unknown_lesson_is_404(client):
    resp = client.get("/lesson/9.9")
    assert resp.status_code == 404
    assert "Not found" in resp.get_data(as_text=True)


def test_lesson_body_is_sanitized(tmp_path, content_dir):
    write(content_dir, "stage-1/03-xss.md",
          '---\nid: "1.3"\nstage: 1\ntitle: "<b>T</b>"\norder: 3\nest_minutes: 5\n'
          "objectives: [o]\nchecklist: []\n---\n<script>alert(1)</script>\n")
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "x.db"),
                      "CONTENT_DIR": str(content_dir)})
    html = app.test_client().get("/lesson/1.3").get_data(as_text=True)
    assert "<script>alert(1)" not in html
    assert "&lt;b&gt;T&lt;/b&gt;" in html  # front matter is autoescaped


def test_app_refuses_to_start_with_invalid_content(tmp_path, content_dir):
    (content_dir / "stages.yaml").unlink()
    with pytest.raises(ContentError):
        create_app({"TESTING": True, "DATABASE": str(tmp_path / "x.db"),
                    "CONTENT_DIR": str(content_dir)})
