import textwrap
from pathlib import Path

import pytest

from hub import create_app

REAL_CONTENT = Path(__file__).resolve().parent.parent / "content"


def write(root, rel, text):
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def lesson_md(id="1.1", stage=1, order=1, title="Lesson", body="## Concept\n\nHello.\n",
              extra=""):
    return (
        "---\n"
        f'id: "{id}"\n'
        f"stage: {stage}\n"
        f"title: {title}\n"
        f"order: {order}\n"
        "est_minutes: 10\n"
        "objectives: [Learn a thing]\n"
        "checklist: [Do a thing, Do another]\n"
        f"{extra}"
        "---\n"
        f"{body}"
    )


@pytest.fixture
def content_dir(tmp_path):
    """A small valid content tree."""
    root = tmp_path / "content"
    write(root, "stages.yaml", """
        - stage: 1
          title: Foundations
        - stage: 2
          title: Building
    """)
    write(root, "stage-1/01-first.md", lesson_md("1.1", 1, 1, "First"))
    write(root, "stage-1/02-second.md", lesson_md("1.2", 1, 2, "Second"))
    write(root, "stage-2/01-third.md", lesson_md("2.1", 2, 1, "Third"))
    write(root, "flashcards/stage-1.yaml", """
        - id: c1
          lesson_id: "1.1"
          front: What is an agent?
          back: A model in a loop with tools.
        - id: c2
          lesson_id: "1.2"
          front: Q
          back: A
    """)
    write(root, "quizzes/stage-1.yaml", """
        stage: 1
        title: Foundations quiz
        questions:
          - id: q1
            question: What runs the tool?
            options: [The model, Your code]
            answer: 1
            explanation: The model only requests it.
    """)
    return root


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
        "CONTENT_DIR": str(REAL_CONTENT),
    })


@pytest.fixture
def client(app):
    return app.test_client()
