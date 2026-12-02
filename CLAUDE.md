# Agentic AI Learning Hub

Personal learning platform for studying agentic AI. Full spec: docs/SPEC.md.
Read the spec before starting any feature.

## Stack
- Python 3, Flask, SQLite (stdlib sqlite3), Jinja2 templates
- PyYAML (content files), markdown (rendering), nh3 (HTML sanitizing)
- Plain CSS and minimal vanilla JS. No frontend frameworks, no CDNs, no build step.
- Tests: pytest

## Structure
- hub/        Flask app (app factory in hub/__init__.py)
- content/    Course content: lessons, flashcards, quizzes. Never store user data here.
- data/       hub.db with user data (gitignored)
- backups/    JSON exports of user data (committed to git)
- tests/

## Commands
- Setup: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
- Run:   flask --app hub run --debug   (http://127.0.0.1:5000)
- Test:  pytest -q
- Backup: python -m hub.backup export  |  python -m hub.backup import <file>

## Working rules
- Work in small steps. Show me a plan first and wait for approval before writing code.
- Write tests for all logic: content loading, spaced repetition, revision queue, export/import.
- Run pytest and make sure it passes before saying a task is done.
- Parameterized SQL only. Keep Jinja autoescape on.
- User-written markdown must be sanitized with nh3 after rendering. Never render raw user HTML.
- Keep the database schema in one place (hub/db.py).
- Do not add dependencies beyond the stack above without asking.
- Do not change files in content/ unless the task is about content.
- The app makes no network or AWS calls.
- After each completed phase, suggest a commit message and ask before committing.