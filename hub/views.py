from flask import (Blueprint, abort, current_app, redirect, render_template,
                   request, url_for)

from markupsafe import Markup

from . import progress
from .db import STATUSES, get_db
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


@bp.app_template_filter("markdown")
def markdown_filter(text):
    """Render user markdown; output is sanitized by render_markdown."""
    return Markup(render_markdown(text))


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


def _get_lesson_or_404(lesson_id):
    lesson = content().get_lesson(lesson_id)
    if lesson is None:
        abort(404)
    return lesson


def _back_to_lesson(lesson_id, anchor=None):
    return redirect(url_for("main.lesson", lesson_id=lesson_id, _anchor=anchor))


@bp.route("/lesson/<lesson_id>")
def lesson(lesson_id):
    lesson = _get_lesson_or_404(lesson_id)
    conn = get_db()
    prev, nxt = content().neighbours(lesson_id)
    stage = next(s for s in content().stages if s.number == lesson.stage)
    return render_template(
        "lesson.html", lesson=lesson, stage=stage,
        status=progress.get_status(conn, lesson_id),
        statuses=STATUSES,
        done_items=progress.get_checklist_done(conn, lesson_id),
        notes=progress.list_notes(conn, lesson_id),
        reflections=progress.list_reflections(conn, lesson_id),
        body_html=render_markdown(lesson.body),
        prev=prev, next=nxt,
    )


@bp.post("/lesson/<lesson_id>/status")
def lesson_status(lesson_id):
    _get_lesson_or_404(lesson_id)
    try:
        progress.set_status(get_db(), lesson_id, request.form.get("status"))
    except ValueError as e:
        abort(400, str(e))
    return _back_to_lesson(lesson_id)


@bp.post("/lesson/<lesson_id>/checklist")
def lesson_checklist(lesson_id):
    lesson = _get_lesson_or_404(lesson_id)
    try:
        progress.save_checklist(get_db(), lesson_id, len(lesson.checklist),
                                request.form.getlist("done"))
    except ValueError as e:
        abort(400, str(e))
    return _back_to_lesson(lesson_id, "checklist")


@bp.post("/lesson/<lesson_id>/notes")
def note_add(lesson_id):
    _get_lesson_or_404(lesson_id)
    try:
        progress.add_note(get_db(), lesson_id, request.form.get("body"))
    except ValueError as e:
        abort(400, str(e))
    return _back_to_lesson(lesson_id, "notes")


def _get_note_or_404(note_id):
    note = progress.get_note(get_db(), note_id)
    if note is None:
        abort(404)
    return note


@bp.route("/notes/<int:note_id>/edit", methods=["GET", "POST"])
def note_edit(note_id):
    note = _get_note_or_404(note_id)
    if request.method == "POST":
        try:
            progress.update_note(get_db(), note_id, request.form.get("body"))
        except ValueError as e:
            abort(400, str(e))
        return _back_to_lesson(note["lesson_id"], f"note-{note_id}")
    return render_template("note_edit.html", note=note,
                           lesson=content().get_lesson(note["lesson_id"]))


@bp.post("/notes/<int:note_id>/delete")
def note_delete(note_id):
    note = _get_note_or_404(note_id)
    progress.delete_note(get_db(), note_id)
    return _back_to_lesson(note["lesson_id"], "notes")


@bp.post("/lesson/<lesson_id>/reflections")
def reflection_add(lesson_id):
    _get_lesson_or_404(lesson_id)
    f = request.form
    try:
        progress.add_reflection(get_db(), lesson_id, f.get("learned"),
                                f.get("confusing"), f.get("explain"),
                                f.get("confidence"))
    except ValueError as e:
        abort(400, str(e))
    return _back_to_lesson(lesson_id, "reflections")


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


@bp.app_errorhandler(400)
def bad_request(e):
    return render_template("400.html", message=e.description), 400
