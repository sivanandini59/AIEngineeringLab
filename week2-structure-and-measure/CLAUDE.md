# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this folder is

Week 2 of a course: a workbook of labs, not an installable package (`[tool.uv] package = false`). Students run the `lab*.py` scripts, edit a few designated files, and commit `results/` and `EVAL-NOTES.md` as their hand-in. Python 3.10+, Anthropic SDK, Pydantic v2, pytest. Model is always `claude-haiku-5-5` (set in `common.py`).

## Commands

Run everything from this folder (`week2-structure-and-measure/`). Dependencies are declared in `pyproject.toml`; `uv run` installs them on first use. Pip fallback: `python -m venv .venv`, activate, `pip install -r requirements.txt`, then use `python` instead of `uv run`.

- Tests (free, no API key, no network): `uv run pytest`
- One file: `uv run pytest tests/test_grading.py`
- One test: `uv run pytest tests/test_grading.py::test_handover_always_not_in_docs_scores_plus_8` (or `-k <substring>`)
- Setup check (makes one free `count_tokens` call): `uv run week2_check.py`
- Draw the blank form / fill one ticket: `uv run triage.py` / `uv run triage.py "Export button throws a 500"`
- Lab 1 (paid): `uv run lab1_structured_triage.py`
- Lab 2, triage eval over 20 tickets (paid): `uv run lab2_triage_eval.py`
- Lab 3, closed-book Handover baseline over 30 questions (paid, about a cent): `uv run lab3_handover_baseline.py`
- One Handover question (paid): `uv run handover_answer.py "Which port does reports-service listen on?"`
- Bridge 1 (`bridge1_python.py`) and `demo_retry.py` are standalone scripts run the same way.

There is no linter, formatter or CI config in this folder. Don't invent one.

Tests must run from this folder: `pyproject.toml` sets `pythonpath = ["."]`, and `tests/test_grading.py` loads `data/triage_set.jsonl` by a relative path.

## Architecture: the big picture

**Two kinds of files.** "Engine room" modules hold the shared machinery and are not meant to be edited by students: `common.py`, `triage.py`, `evalkit.py`, `handover_answer.py`, `bridge1_scoring.py`. Student-facing files are `ticket_form.py` (the form), `prompts/*.md`, `lab*.py`, `EVAL-NOTES.md`, and `results/`. Changes to Lab-facing behavior usually mean editing one of those, not the engine. The lab scripts use `# %%` cell markers so they can run cell by cell in VS Code.

**Structured output path (Lab 1).** The schema lives in one place:
1. `ticket_form.py` defines `TicketForm`, a Pydantic model. Each field is a "box" and its type or `Literal` is the allowed values.
2. `triage.py` subclasses it as `Ticket`, adding two validators a schema can't express: lowercase normalization, and a word-count cap on `summary`.
3. `fill_form()` sends `transform_schema(Ticket)` as `output_config.format` (gate 1: the API enforces the shape), then runs `Ticket.model_validate_json` on the reply (gate 2: Pydantic enforces the rules).

So adding a field to `TicketForm` changes what the API is asked for, what gets graded, and what the tests check, all at once. `handover_answer.py` follows the same pattern with its own `Answer` model.

**Prompts.** `load_prompt()` in `common.py` reads a prompt file, drops every line starting with `#` (so the `# version:` header and the CHANGE ME notes never reach the model), and fills `{placeholder}` values by string replacement, not `str.format`, so braces in prompts are safe. `prompt_version()` reads the `# version:` line, and that string becomes part of the saved result filename.

**Evaluation (Labs 2 and 3).** `evalkit.py` is the harness:
- `run_cases()` calls the app once per case, one at a time, and times each call. Three outcomes: `ok`, `invalid` (the reply broke the form: counted wrong), and `error` (API/network failure: excluded from the score). If the first three calls all error, the run stops and saves nothing, so a plumbing failure can't produce a fake score. `AuthenticationError` stops immediately.
- Graders: `grade_triage` is exact match per field, no partial credit. `grade_answer` scores +1 correct, 0 honest "not in the docs", -1 wrong or made up; `mentions()` requires numbers to stand alone so "20" doesn't match "2026". The 8 unanswerable questions score +1 for "not in the docs".
- Every run is written to `results/*.json` with the prompt version, model, per-row tokens and cost, and which model actually answered.

**Cost accounting.** `usage_of()` in `common.py` turns each response into a receipt using the `PRICES` table. It multiplies by 5 for Haiku calls past 100K input tokens. The pricing comment says to verify prices before quoting them.

**Setup and failure messages.** `common.py` loads `.env` at import time and creates a single `Anthropic(max_retries=5)` client. It also installs a `sys.excepthook` that turns missing-key, bad-key and no-network errors into plain STOP messages for students. Because `common` is imported by `triage.py` and `handover_answer.py`, the tests import the client without a key and never call it.

**Cross-folder dependency.** `handover_answer.py` loads `../handover/questions.jsonl`, which lives in the sibling course folder `handover/` (fictional company documents and the 30 golden questions, with their reference answers). `week2_check.py` checks that folder exists. The `handover/` README says not to edit those files, and scores are only comparable if they stay the same. Don't change them to make a test pass.

**Tests.** `tests/` tests the code, not the model: `test_grading.py` checks the graders give full marks to perfect answers and not to confident wrong ones; `test_ticket.py` checks the form rules; `test_bridge1.py` checks `bridge1_scoring.py`. Some tests are intentionally skipped until a student adds a box (`needs_human`). A passing suite means the code is consistent, not that the model is good.

## Working rules

- Prompts live in `prompts/` as versioned `.md` files. Never put a prompt inside a `.py` file.
- Run `uv run pytest` before saying a change is done.

## Things to be careful about

- `.env` holds a class API key and is gitignored. Never print or commit it. `claude-class.sh` / `.cmd` read it to start Claude Code through the class gateway.
- `results/` files are the students' hand-ins. A rerun with the same prompt version and model overwrites its file, so don't run labs just to "check" something unless asked.
- `prompts/*.md` and `ticket_form.py` contain CHANGE ME markers that are the lab exercises. Fill them in only when the user asks for that step.
- `.venv/` here is a Windows virtualenv; it's gitignored.
