"""Agentic AI Learning Hub: Flask app factory."""
from pathlib import Path

from flask import Flask

from . import db
from .content import load_content

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=str(PROJECT_ROOT / "data" / "hub.db"),
        CONTENT_DIR=str(PROJECT_ROOT / "content"),
        BACKUP_DIR=str(PROJECT_ROOT / "backups"),
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    db.init_db(app.config["DATABASE"])
    app.teardown_appcontext(db.close_db)

    # Raises ContentError (listing every problem) if content is invalid.
    app.extensions["content"] = load_content(app.config["CONTENT_DIR"])

    from .views import bp
    app.register_blueprint(bp)
    return app
