"""Load and validate course content from the content/ directory.

All problems are collected and raised together in one ContentError so that a
broken content tree can be fixed in one pass.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

LESSON_DIR_RE = re.compile(r"^stage-(\d+)$")
LESSON_FILE_RE = re.compile(r"^\d{2}-[a-z0-9][a-z0-9-]*\.md$")
STAGE_FILE_RE = re.compile(r"^stage-(\d+)\.yaml$")
LESSON_ID_RE = re.compile(r"^(\d+)\.(\d+)$")
FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)(.*)\Z", re.DOTALL)

LESSON_FIELDS = ("id", "stage", "title", "order", "est_minutes", "objectives", "checklist")
CARD_FIELDS = ("id", "lesson_id", "front", "back")
QUIZ_FIELDS = ("stage", "title", "questions")
QUESTION_FIELDS = ("id", "question", "options", "answer", "explanation")


class ContentError(Exception):
    def __init__(self, errors):
        self.errors = list(errors)
        lines = "\n".join(f"  - {e}" for e in self.errors)
        super().__init__(f"{len(self.errors)} content error(s):\n{lines}")


@dataclass
class Stage:
    number: int
    title: str


@dataclass
class Lesson:
    id: str
    stage: int
    title: str
    order: int
    est_minutes: int
    objectives: list
    checklist: list
    body: str
    path: str


@dataclass
class Flashcard:
    id: str
    lesson_id: str
    front: str
    back: str
    stage: int


@dataclass
class Question:
    id: str
    question: str
    options: list
    answer: int
    explanation: str


@dataclass
class Quiz:
    stage: int
    title: str
    questions: list


@dataclass
class Content:
    stages: list = field(default_factory=list)       # [Stage], sorted
    lessons: dict = field(default_factory=dict)      # id -> Lesson, curriculum order
    flashcards: list = field(default_factory=list)   # [Flashcard]
    quizzes: dict = field(default_factory=dict)      # stage -> Quiz

    def get_lesson(self, lesson_id):
        return self.lessons.get(lesson_id)

    def lessons_in_stage(self, stage):
        return [l for l in self.lessons.values() if l.stage == stage]

    def neighbours(self, lesson_id):
        """Return (previous, next) lessons in curriculum order."""
        ids = list(self.lessons)
        i = ids.index(lesson_id)
        prev = self.lessons[ids[i - 1]] if i > 0 else None
        nxt = self.lessons[ids[i + 1]] if i + 1 < len(ids) else None
        return prev, nxt


# ---------------------------------------------------------------- helpers

def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_text(v):
    return isinstance(v, str) and v.strip() != ""


def _is_text_list(v, allow_empty=True):
    return (isinstance(v, list) and all(_is_text(x) for x in v)
            and (allow_empty or len(v) > 0))


def _id_str(v):
    """Ids may be written as strings or plain integers in YAML."""
    if _is_text(v):
        return v.strip()
    if _is_int(v):
        return str(v)
    return None


def _read_yaml(path, rel, errors):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        errors.append(f"{rel}: invalid YAML: {e}")
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"{rel}: cannot read file: {e}")
    return None


def _missing(data, fields):
    return [f for f in fields if f not in data]


# ---------------------------------------------------------------- stages

def _load_stages(root, errors):
    path = root / "stages.yaml"
    rel = "stages.yaml"
    if not path.is_file():
        errors.append(f"{rel}: file is missing")
        return {}
    before = len(errors)
    data = _read_yaml(path, rel, errors)
    if len(errors) > before:
        return {}
    if not isinstance(data, list) or not data:
        errors.append(f"{rel}: must be a non-empty list of {{stage, title}}")
        return {}
    stages = {}
    for i, item in enumerate(data):
        where = f"{rel}: entry {i + 1}"
        if not isinstance(item, dict):
            errors.append(f"{where}: must be a mapping with stage and title")
            continue
        missing = _missing(item, ("stage", "title"))
        if missing:
            errors.append(f"{where}: missing field(s): {', '.join(missing)}")
            continue
        if not _is_int(item["stage"]) or item["stage"] < 1:
            errors.append(f"{where}: 'stage' must be a positive integer")
            continue
        if not _is_text(item["title"]):
            errors.append(f"{where}: 'title' must be a non-empty string")
            continue
        if item["stage"] in stages:
            errors.append(f"{where}: duplicate stage {item['stage']}")
            continue
        stages[item["stage"]] = Stage(item["stage"], item["title"].strip())
    return stages


# ---------------------------------------------------------------- lessons

def _parse_lesson(path, rel, folder_stage, errors):
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"{rel}: cannot read file: {e}")
        return None
    m = FRONT_MATTER_RE.match(text.replace("\r\n", "\n"))
    if not m:
        errors.append(f"{rel}: missing YAML front matter (file must start with '---')")
        return None
    try:
        meta = yaml.safe_load(m.group(1))
    except yaml.YAMLError as e:
        errors.append(f"{rel}: invalid YAML in front matter: {e}")
        return None
    if not isinstance(meta, dict):
        errors.append(f"{rel}: front matter must be a mapping")
        return None

    before = len(errors)
    missing = _missing(meta, LESSON_FIELDS)
    if missing:
        errors.append(f"{rel}: missing field(s): {', '.join(missing)}")
    unknown = sorted(set(meta) - set(LESSON_FIELDS))
    if unknown:
        errors.append(f"{rel}: unknown field(s): {', '.join(map(str, unknown))}")
    if len(errors) > before:
        return None

    lesson_id = meta["id"]
    stage = meta["stage"]
    if not isinstance(lesson_id, str) or not LESSON_ID_RE.match(lesson_id):
        errors.append(f"{rel}: 'id' must be a quoted string like \"1.1\", got {lesson_id!r}")
    if not _is_int(stage) or stage < 1:
        errors.append(f"{rel}: 'stage' must be a positive integer")
    if not _is_text(meta["title"]):
        errors.append(f"{rel}: 'title' must be a non-empty string")
    if not _is_int(meta["order"]) or meta["order"] < 1:
        errors.append(f"{rel}: 'order' must be a positive integer")
    if not _is_int(meta["est_minutes"]) or meta["est_minutes"] < 1:
        errors.append(f"{rel}: 'est_minutes' must be a positive integer")
    if not _is_text_list(meta["objectives"], allow_empty=False):
        errors.append(f"{rel}: 'objectives' must be a non-empty list of strings")
    if not _is_text_list(meta["checklist"]):
        errors.append(f"{rel}: 'checklist' must be a list of strings")
    if len(errors) > before:
        return None

    id_stage = int(LESSON_ID_RE.match(lesson_id).group(1))
    if id_stage != stage:
        errors.append(f"{rel}: id {lesson_id!r} does not match stage {stage}")
    if folder_stage != stage:
        errors.append(f"{rel}: stage {stage} does not match folder stage-{folder_stage}")
    if len(errors) > before:
        return None

    return Lesson(
        id=lesson_id, stage=stage, title=meta["title"].strip(),
        order=meta["order"], est_minutes=meta["est_minutes"],
        objectives=list(meta["objectives"]), checklist=list(meta["checklist"]),
        body=m.group(2), path=rel,
    )


def _load_lessons(root, stages, errors):
    lessons = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        dm = LESSON_DIR_RE.match(folder.name)
        if not dm:
            continue
        folder_stage = int(dm.group(1))
        for path in sorted(folder.glob("*.md")):
            rel = path.relative_to(root).as_posix()
            if not LESSON_FILE_RE.match(path.name):
                errors.append(f"{rel}: file name must look like NN-slug.md")
                continue
            lesson = _parse_lesson(path, rel, folder_stage, errors)
            if lesson:
                lessons.append(lesson)

    by_id, by_order = {}, {}
    for lesson in lessons:
        if lesson.id in by_id:
            errors.append(f"{lesson.path}: duplicate lesson id {lesson.id!r} "
                          f"(also in {by_id[lesson.id].path})")
            continue
        key = (lesson.stage, lesson.order)
        if key in by_order:
            errors.append(f"{lesson.path}: duplicate order {lesson.order} in stage "
                          f"{lesson.stage} (also in {by_order[key].path})")
            continue
        if stages and lesson.stage not in stages:
            errors.append(f"{lesson.path}: stage {lesson.stage} is not listed in stages.yaml")
            continue
        by_id[lesson.id] = lesson
        by_order[key] = lesson

    ordered = sorted(by_id.values(), key=lambda l: (l.stage, l.order))
    return {l.id: l for l in ordered}


# ---------------------------------------------------------------- flashcards

def _load_flashcards(root, lessons, errors):
    folder = root / "flashcards"
    if not folder.is_dir():
        return []
    cards, seen = [], {}
    for path in sorted(folder.glob("*.yaml")):
        rel = path.relative_to(root).as_posix()
        fm = STAGE_FILE_RE.match(path.name)
        if not fm:
            errors.append(f"{rel}: file name must look like stage-N.yaml")
            continue
        file_stage = int(fm.group(1))
        data = _read_yaml(path, rel, errors)
        if data is None:
            continue
        if not isinstance(data, list):
            errors.append(f"{rel}: must be a list of cards")
            continue
        for i, item in enumerate(data):
            where = f"{rel}: card {i + 1}"
            if not isinstance(item, dict):
                errors.append(f"{where}: must be a mapping")
                continue
            missing = _missing(item, CARD_FIELDS)
            if missing:
                errors.append(f"{where}: missing field(s): {', '.join(missing)}")
                continue
            card_id = _id_str(item["id"])
            if card_id is None:
                errors.append(f"{where}: 'id' must be a string or integer")
                continue
            where = f"{rel}: card {card_id!r}"
            bad = False
            for f in ("lesson_id", "front", "back"):
                if not _is_text(item[f]):
                    errors.append(f"{where}: '{f}' must be a non-empty string")
                    bad = True
            if bad:
                continue
            if card_id in seen:
                errors.append(f"{where}: duplicate flashcard id (also in {seen[card_id]})")
                continue
            lesson = lessons.get(item["lesson_id"])
            if lesson is None:
                errors.append(f"{where}: unknown lesson_id {item['lesson_id']!r}")
                continue
            if lesson.stage != file_stage:
                errors.append(f"{where}: lesson {lesson.id} is in stage {lesson.stage}, "
                              f"not stage {file_stage}")
                continue
            seen[card_id] = rel
            cards.append(Flashcard(card_id, lesson.id, item["front"], item["back"], file_stage))
    return cards


# ---------------------------------------------------------------- quizzes

def _parse_question(item, where, errors):
    if not isinstance(item, dict):
        errors.append(f"{where}: must be a mapping")
        return None
    missing = _missing(item, QUESTION_FIELDS)
    if missing:
        errors.append(f"{where}: missing field(s): {', '.join(missing)}")
        return None
    qid = _id_str(item["id"])
    if qid is None:
        errors.append(f"{where}: 'id' must be a string or integer")
        return None
    where = f"{where} ({qid!r})"
    before = len(errors)
    if not _is_text(item["question"]):
        errors.append(f"{where}: 'question' must be a non-empty string")
    if not _is_text(item["explanation"]):
        errors.append(f"{where}: 'explanation' must be a non-empty string")
    options = item["options"]
    if not _is_text_list(options) or len(options) < 2:
        errors.append(f"{where}: 'options' must be a list of at least 2 strings")
    elif not _is_int(item["answer"]):
        errors.append(f"{where}: 'answer' must be an integer index")
    elif not 0 <= item["answer"] < len(options):
        errors.append(f"{where}: answer index {item['answer']} is out of range "
                      f"(0..{len(options) - 1})")
    if len(errors) > before:
        return None
    return Question(qid, item["question"], list(options), item["answer"], item["explanation"])


def _load_quizzes(root, stages, errors):
    folder = root / "quizzes"
    if not folder.is_dir():
        return {}
    quizzes = {}
    for path in sorted(folder.glob("*.yaml")):
        rel = path.relative_to(root).as_posix()
        fm = STAGE_FILE_RE.match(path.name)
        if not fm:
            errors.append(f"{rel}: file name must look like stage-N.yaml")
            continue
        file_stage = int(fm.group(1))
        data = _read_yaml(path, rel, errors)
        if data is None:
            continue
        if not isinstance(data, dict):
            errors.append(f"{rel}: must be a mapping with stage, title, questions")
            continue
        missing = _missing(data, QUIZ_FIELDS)
        if missing:
            errors.append(f"{rel}: missing field(s): {', '.join(missing)}")
            continue
        before = len(errors)
        if not _is_int(data["stage"]) or data["stage"] != file_stage:
            errors.append(f"{rel}: 'stage' must be {file_stage} to match the file name")
        elif stages and file_stage not in stages:
            errors.append(f"{rel}: stage {file_stage} is not listed in stages.yaml")
        if not _is_text(data["title"]):
            errors.append(f"{rel}: 'title' must be a non-empty string")
        if not isinstance(data["questions"], list) or not data["questions"]:
            errors.append(f"{rel}: 'questions' must be a non-empty list")
        if len(errors) > before:
            continue
        questions, seen = [], set()
        for i, item in enumerate(data["questions"]):
            q = _parse_question(item, f"{rel}: question {i + 1}", errors)
            if q is None:
                continue
            if q.id in seen:
                errors.append(f"{rel}: duplicate question id {q.id!r}")
                continue
            seen.add(q.id)
            questions.append(q)
        quizzes[file_stage] = Quiz(file_stage, data["title"].strip(), questions)
    return quizzes


# ---------------------------------------------------------------- entry point

def load_content(content_dir):
    """Load and validate all content. Raises ContentError listing every problem."""
    root = Path(content_dir)
    if not root.is_dir():
        raise ContentError([f"content directory not found: {root}"])
    errors = []
    stages = _load_stages(root, errors)
    lessons = _load_lessons(root, stages, errors)
    flashcards = _load_flashcards(root, lessons, errors)
    quizzes = _load_quizzes(root, stages, errors)
    if errors:
        raise ContentError(errors)
    return Content(
        stages=[stages[n] for n in sorted(stages)],
        lessons=lessons, flashcards=flashcards, quizzes=quizzes,
    )
