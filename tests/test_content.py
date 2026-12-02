import pytest

from hub.content import ContentError, load_content

from conftest import REAL_CONTENT, lesson_md, write


def errors_for(root):
    with pytest.raises(ContentError) as exc:
        load_content(root)
    return exc.value.errors


def assert_error(root, *fragments):
    errors = errors_for(root)
    joined = "\n".join(errors)
    for fragment in fragments:
        assert fragment in joined, f"{fragment!r} not in:\n{joined}"
    return errors


# ------------------------------------------------------------ valid content

def test_loads_valid_tree(content_dir):
    c = load_content(content_dir)
    assert [s.number for s in c.stages] == [1, 2]
    assert c.stages[0].title == "Foundations"
    assert list(c.lessons) == ["1.1", "1.2", "2.1"]
    first = c.get_lesson("1.1")
    assert first.title == "First"
    assert first.est_minutes == 10
    assert first.objectives == ["Learn a thing"]
    assert first.checklist == ["Do a thing", "Do another"]
    assert "## Concept" in first.body
    assert "---" not in first.body
    assert first.path == "stage-1/01-first.md"
    assert [card.id for card in c.flashcards] == ["c1", "c2"]
    assert c.flashcards[0].stage == 1
    quiz = c.quizzes[1]
    assert quiz.title == "Foundations quiz"
    assert quiz.questions[0].answer == 1
    assert quiz.questions[0].options == ["The model", "Your code"]


def test_lessons_sorted_by_stage_and_order_not_filename(content_dir):
    # File name sorts first, but order says it comes last in stage 1.
    write(content_dir, "stage-1/00-late.md", lesson_md("1.3", 1, 3, "Late"))
    c = load_content(content_dir)
    assert list(c.lessons) == ["1.1", "1.2", "1.3", "2.1"]


def test_lessons_in_stage_and_neighbours(content_dir):
    c = load_content(content_dir)
    assert [l.id for l in c.lessons_in_stage(1)] == ["1.1", "1.2"]
    assert c.lessons_in_stage(3) == []
    prev, nxt = c.neighbours("1.1")
    assert prev is None and nxt.id == "1.2"
    prev, nxt = c.neighbours("1.2")
    assert prev.id == "1.1" and nxt.id == "2.1"
    prev, nxt = c.neighbours("2.1")
    assert prev.id == "1.2" and nxt is None


def test_flashcards_and_quizzes_are_optional(content_dir):
    for sub in ("flashcards", "quizzes"):
        for f in (content_dir / sub).iterdir():
            f.unlink()
        (content_dir / sub).rmdir()
    c = load_content(content_dir)
    assert c.flashcards == [] and c.quizzes == {}


def test_integer_ids_for_cards_and_questions_are_accepted(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: 7
          lesson_id: "2.1"
          front: F
          back: B
    """)
    c = load_content(content_dir)
    assert "7" in [card.id for card in c.flashcards]


def test_real_content_directory_is_valid():
    c = load_content(REAL_CONTENT)
    assert c.get_lesson("1.1") is not None
    assert len(c.stages) >= 6


# ------------------------------------------------------------ general

def test_missing_content_dir(tmp_path):
    assert_error(tmp_path / "nope", "content directory not found")


def test_missing_stages_file(content_dir):
    (content_dir / "stages.yaml").unlink()
    assert_error(content_dir, "stages.yaml: file is missing")


def test_bad_stages_file(content_dir):
    write(content_dir, "stages.yaml", """
        - stage: 1
          title: A
        - stage: 1
          title: B
        - title: no number
    """)
    assert_error(content_dir, "duplicate stage 1", "missing field(s): stage")


def test_invalid_yaml_reported_with_path(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", "stage: [1\n")
    assert_error(content_dir, "quizzes/stage-1.yaml: invalid YAML")


def test_multiple_errors_reported_together(content_dir):
    write(content_dir, "stage-1/03-dup.md", lesson_md("1.1", 1, 3, "Dup"))
    write(content_dir, "quizzes/stage-1.yaml", """
        stage: 1
        title: Quiz
        questions:
          - id: q1
            question: Q?
            options: [a, b]
            answer: 5
            explanation: E
    """)
    errors = assert_error(content_dir, "duplicate lesson id", "out of range")
    assert len(errors) == 2
    message = str(ContentError(errors))
    assert "2 content error(s)" in message


# ------------------------------------------------------------ lessons

def test_lesson_missing_fields(content_dir):
    write(content_dir, "stage-1/03-bad.md", '---\nid: "1.3"\nstage: 1\n---\nBody\n')
    assert_error(content_dir,
                 "stage-1/03-bad.md: missing field(s): title, order, est_minutes, "
                 "objectives, checklist")


def test_lesson_without_front_matter(content_dir):
    write(content_dir, "stage-1/03-bad.md", "# Just markdown\n")
    assert_error(content_dir, "stage-1/03-bad.md: missing YAML front matter")


def test_lesson_invalid_front_matter_yaml(content_dir):
    write(content_dir, "stage-1/03-bad.md", "---\nid: [oops\n---\nBody\n")
    assert_error(content_dir, "stage-1/03-bad.md: invalid YAML in front matter")


def test_lesson_unknown_field(content_dir):
    write(content_dir, "stage-1/03-bad.md",
          lesson_md("1.3", 1, 3, extra="objectivs: [typo]\n"))
    assert_error(content_dir, "unknown field(s): objectivs")


def test_lesson_wrong_types(content_dir):
    write(content_dir, "stage-1/03-bad.md", """
        ---
        id: 1.3
        stage: one
        title: ""
        order: 0
        est_minutes: "ten"
        objectives: []
        checklist: not a list
        ---
        Body
    """)
    assert_error(
        content_dir,
        "'id' must be a quoted string",
        "'stage' must be a positive integer",
        "'title' must be a non-empty string",
        "'order' must be a positive integer",
        "'est_minutes' must be a positive integer",
        "'objectives' must be a non-empty list of strings",
        "'checklist' must be a list of strings",
    )


def test_duplicate_lesson_id(content_dir):
    write(content_dir, "stage-1/03-dup.md", lesson_md("1.2", 1, 3, "Dup"))
    assert_error(content_dir, "stage-1/03-dup.md: duplicate lesson id '1.2'",
                 "also in stage-1/02-second.md")


def test_duplicate_order_within_stage(content_dir):
    write(content_dir, "stage-1/03-dup.md", lesson_md("1.3", 1, 2, "Dup"))
    assert_error(content_dir, "duplicate order 2 in stage 1")


def test_lesson_id_does_not_match_stage(content_dir):
    write(content_dir, "stage-1/03-bad.md", lesson_md("2.5", 1, 3))
    assert_error(content_dir, "id '2.5' does not match stage 1")


def test_lesson_stage_does_not_match_folder(content_dir):
    write(content_dir, "stage-2/02-bad.md", lesson_md("1.5", 1, 5))
    assert_error(content_dir, "stage 1 does not match folder stage-2")


def test_lesson_stage_not_in_stages_yaml(content_dir):
    write(content_dir, "stage-9/01-bad.md", lesson_md("9.1", 9, 1))
    assert_error(content_dir, "stage 9 is not listed in stages.yaml")


def test_lesson_bad_file_name(content_dir):
    write(content_dir, "stage-1/Lesson Three.md", lesson_md("1.3", 1, 3))
    assert_error(content_dir, "file name must look like NN-slug.md")


def test_crlf_line_endings_are_accepted(content_dir):
    path = content_dir / "stage-1/03-crlf.md"
    path.write_bytes(lesson_md("1.3", 1, 3).replace("\n", "\r\n").encode())
    assert load_content(content_dir).get_lesson("1.3").title == "Lesson"


# ------------------------------------------------------------ flashcards

def test_flashcard_missing_fields(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: c9
          lesson_id: "2.1"
          front: only front
    """)
    assert_error(content_dir, "flashcards/stage-2.yaml: card 1: missing field(s): back")


def test_flashcard_duplicate_id_across_files(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: c1
          lesson_id: "2.1"
          front: F
          back: B
    """)
    assert_error(content_dir, "card 'c1': duplicate flashcard id",
                 "also in flashcards/stage-1.yaml")


def test_flashcard_unknown_lesson(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: c9
          lesson_id: "2.9"
          front: F
          back: B
    """)
    assert_error(content_dir, "unknown lesson_id '2.9'")


def test_flashcard_lesson_in_other_stage(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: c9
          lesson_id: "1.1"
          front: F
          back: B
    """)
    assert_error(content_dir, "lesson 1.1 is in stage 1, not stage 2")


def test_flashcard_file_must_be_list(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", "id: c9\n")
    assert_error(content_dir, "flashcards/stage-2.yaml: must be a list of cards")


def test_flashcard_empty_text(content_dir):
    write(content_dir, "flashcards/stage-2.yaml", """
        - id: c9
          lesson_id: "2.1"
          front: ""
          back: B
    """)
    assert_error(content_dir, "'front' must be a non-empty string")


# ------------------------------------------------------------ quizzes

def quiz_yaml(question_block, stage=1):
    return f"stage: {stage}\ntitle: Quiz\nquestions:\n{question_block}"


def test_quiz_answer_out_of_range(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [a, b, c]\n"
        "    answer: 3\n    explanation: E\n"))
    assert_error(content_dir, "question 1 ('q1'): answer index 3 is out of range (0..2)")


def test_quiz_negative_answer(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [a, b]\n"
        "    answer: -1\n    explanation: E\n"))
    assert_error(content_dir, "answer index -1 is out of range")


def test_quiz_answer_not_integer(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [a, b]\n"
        "    answer: b\n    explanation: E\n"))
    assert_error(content_dir, "'answer' must be an integer index")


def test_quiz_too_few_options(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [only]\n"
        "    answer: 0\n    explanation: E\n"))
    assert_error(content_dir, "'options' must be a list of at least 2 strings")


def test_quiz_question_missing_fields(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [a, b]\n"))
    assert_error(content_dir, "question 1: missing field(s): answer, explanation")


def test_quiz_duplicate_question_id(content_dir):
    q = ("  - id: q1\n    question: Q?\n    options: [a, b]\n"
         "    answer: 0\n    explanation: E\n")
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(q + q))
    assert_error(content_dir, "duplicate question id 'q1'")


def test_quiz_stage_mismatch_with_file_name(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", quiz_yaml(
        "  - id: q1\n    question: Q?\n    options: [a, b]\n"
        "    answer: 0\n    explanation: E\n", stage=2))
    assert_error(content_dir, "'stage' must be 1 to match the file name")


def test_quiz_missing_top_level_fields(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", "stage: 1\n")
    assert_error(content_dir, "quizzes/stage-1.yaml: missing field(s): title, questions")


def test_quiz_empty_questions(content_dir):
    write(content_dir, "quizzes/stage-1.yaml", "stage: 1\ntitle: Q\nquestions: []\n")
    assert_error(content_dir, "'questions' must be a non-empty list")


def test_quiz_bad_file_name(content_dir):
    write(content_dir, "quizzes/foundations.yaml", "stage: 1\n")
    assert_error(content_dir, "quizzes/foundations.yaml: file name must look like stage-N.yaml")
