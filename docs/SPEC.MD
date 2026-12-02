# Agentic AI Learning Hub: Specification

## Purpose
A single-user, local web app for learning agentic AI, with self-reflection,
notes, and revision. Runs in a Linux sandbox that may reset, so all user data
must be exportable to a JSON file and importable again without loss.

## Pages
1. Dashboard: overall progress per stage, "Revise next" list, flashcards due
   today, recent notes and lab log entries.
2. Curriculum: all stages and lessons, each with its status and confidence.
3. Lesson page:
   - Rendered lesson content (markdown, code highlighting with plain CSS)
   - Checklist (from lesson front matter), each item can be ticked
   - Status selector: not_started, in_progress, done, needs_revision
   - Notes: markdown notes for this lesson (add, edit, delete)
   - Reflection form: what I learned, what still confuses me,
     how I'd explain it to someone else, confidence 1–5
   - Reflection history for this lesson, newest first
4. Flashcards: review cards that are due, with Again / Good / Easy buttons;
   filter by stage.
5. Quizzes: one quiz per stage, multiple choice, show explanation after each
   answer, save the score; show past attempts.
6. Lab log: entries with title, related lesson (optional), tool used
   (Claude Code, Codex, Copilot, own agent, other), what I asked,
   what happened, what I learned, date. List, filter by tool, edit, delete.
7. Journal: free-form markdown entries with title and date.
8. Search: one search box across lesson content, notes, reflections,
   lab log, and journal; results link to the source.
9. Backup: export all user data to JSON (download and also save to backups/),
   import from a JSON file, show the date of the last export.

## Revision rules
A lesson appears in "Revise next" if any of these are true:
- status is needs_revision
- latest reflection confidence is 1 or 2
- latest confidence is 3 and the last reflection is more than 14 days old
Sort by lowest confidence first, then oldest reflection first.

## Flashcards: Leitner spaced repetition
- 5 boxes. New cards start in box 1 and are due immediately.
- Interval after review by box: 1→1 day, 2→2 days, 3→4 days, 4→8 days, 5→16 days.
- Again: move to box 1. Good: move up one box (max 5). Easy: move up two boxes (max 5).
- Next due date = today + interval of the new box.

## Content formats (content/)
- Lessons: content/stage-N/NN-slug.md with YAML front matter:
    id: "1.1", stage: 1, title, order, est_minutes,
    objectives: [list], checklist: [list]
  Body sections: Concept, Key code (if any), Lab (runnable in the sandbox),
  Common mistakes, Sources (official documentation links).
- Flashcards: content/flashcards/stage-N.yaml
    list of {id, lesson_id, front, back}
- Quizzes: content/quizzes/stage-N.yaml
    {stage, title, questions: [{id, question, options: [..], answer: <index>, explanation}]}
- The loader validates all content at startup and reports clear errors
  (missing fields, duplicate ids, quiz answer index out of range).

## Data model (SQLite)
- lesson_progress(lesson_id PK, status, updated_at)
- checklist_state(lesson_id, item_index, done)
- notes(id, lesson_id, body_md, created_at, updated_at)
- reflections(id, lesson_id, learned, confusing, explain, confidence, created_at)
- flashcard_state(card_id PK, box, due_date, last_reviewed_at)
- quiz_attempts(id, quiz_stage, score, total, answers_json, created_at)
- lab_log(id, title, lesson_id NULL, tool, prompt, what_happened, learned, created_at, updated_at)
- journal(id, title, body_md, created_at, updated_at)
- meta(key PK, value)  e.g. last_export_at, schema_version
User data references content by id, so content can be updated without losing data.

## Backup format
JSON with schema_version, exported_at, and one array per table.
Import replaces all user data inside one transaction. Export then import must
round-trip with no data loss (tested).

## Curriculum
Stage 1 Foundations
  1.1 What an agent is: the loop
  1.2 LLM basics: tokens, context windows, cost
  1.3 Tool use / function calling
  1.4 Watching a real agent work: Claude Code
Stage 2 Build an agent from scratch
  2.1 Calling a model with the Bedrock Converse API
  2.2 Your first tool and the agent loop
  2.3 Multiple tools and error handling
  2.4 Step limits, human approval, and logging
Stage 3 Agent patterns
  3.1 Designing good tools
  3.2 Memory: short-term and long-term
  3.3 RAG: retrieval for agents
  3.4 Planning and reflection
Stage 4 Frameworks and protocols
  4.1 Strands Agents
  4.2 Building an MCP server in Python
  4.3 Connecting MCP to Claude Code and your own agent
  4.4 A2A and the framework landscape
Stage 5 Multi-agent systems
  5.1 Orchestrator and workers
  5.2 Writer and reviewer
  5.3 Project: a cloud ops agent team
Stage 6 Production agents
  6.1 Evaluating agents
  6.2 Observability and tracing
  6.3 Security and prompt injection
  6.4 Cost control
  6.5 Deploying with Amazon Bedrock AgentCore
Capstone: choose and build one production-style agent

## Out of scope
Multiple users, login, cloud deployment, AI features inside the app.