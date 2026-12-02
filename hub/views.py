from flask import Blueprint, abort, current_app, render_template

from .db import get_db
from .markdown import render_markdown

bp = Blueprint("main", __name__)

NAV = [
    ("main.dashboard", "Dashboard"),
    ("main.curriculum", "Curriculum"),
    ("main.flashcards", "Flashcards"),
    ("main.quizzes", "Quizzes"),
    ("main.lab_log", "Lab log"),
    ("main.journal", "Journal"),
    ("main.search", "Search"),
    ("main.backup", "Backup"),
]

STATUS_LABELS = {
    "not_started": "Not started",
    "in_progress": "In progress",
    "done": "Done",
    "needs_revision": "Needs revision",
}


def content():
    return current_app.extensions["content"]


@bp.app_context_processor
def inject_nav():
    return {"nav": NAV, "status_labels": STATUS_LABELS}


def lesson_summaries():
    """Return {lesson_id: {"status", "confidence"}} for all lessons with data."""
    conn = get_db()
    statuses = {
        r["lesson_id"]: r["status"]
        for r in conn.execute("SELECT lesson_id, status FROM lesson_progress")
    }
    confidences = {
        r["lesson_id"]: r["confidence"]
        for r in conn.execute(
            """
            SELECT r.lesson_id, r.confidence FROM reflections r
            WHERE r.id = (
                SELECT r2.id FROM reflections r2 WHERE r2.lesson_id = r.lesson_id
                ORDER BY r2.created_at DESC, r2.id DESC LIMIT 1
            )
            """
        )
    }
    return statuses, confidences


@bp.route("/")
def dashboard():
    return render_template("placeholder.html", title="Dashboard")


@bp.route("/curriculum")
def curriculum():
    statuses, confidences = lesson_summaries()
    stages = [
        (stage, content().lessons_in_stage(stage.number))
        for stage in content().stages
    ]
    return render_template(
        "curriculum.html", stages=stages,
        statuses=statuses, confidences=confidences,
    )


@bp.route("/lesson/<lesson_id>")
def lesson(lesson_id):
    lesson = content().get_lesson(lesson_id)
    if lesson is None:
        abort(404)
    conn = get_db()
    row = conn.execute(
        "SELECT status FROM lesson_progress WHERE lesson_id = ?", (lesson_id,)
    ).fetchone()
    status = row["status"] if row else "not_started"
    done_items = {
        r["item_index"]
        for r in conn.execute(
            "SELECT item_index FROM checklist_state WHERE lesson_id = ? AND done = 1",
            (lesson_id,),
        )
    }
    prev, nxt = content().neighbours(lesson_id)
    stage = next(s for s in content().stages if s.number == lesson.stage)
    return render_template(
        "lesson.html", lesson=lesson, stage=stage, status=status,
        done_items=done_items, body_html=render_markdown(lesson.body),
        prev=prev, next=nxt,
    )


def _placeholder(title):
    return render_template("placeholder.html", title=title)


@bp.route("/flashcards")
def flashcards():
    return _placeholder("Flashcards")


@bp.route("/quizzes")
def quizzes():
    return _placeholder("Quizzes")


@bp.route("/lab-log")
def lab_log():
    return _placeholder("Lab log")


@bp.route("/journal")
def journal():
    return _placeholder("Journal")


@bp.route("/search")
def search():
    return _placeholder("Search")


@bp.route("/backup")
def backup():
    return _placeholder("Backup")


@bp.app_errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404
