# Week 3 · Search, RAG and context

Model: `claude-haiku-5-5` · Session 3 · Saturday 12 December 2026, 10:00–13:00

**In plain words: give it the right pages, check it used them, keep score.** Last week the model sat BillBandi's exam with no documents: your baseline. This week it gets the documents: first the whole folder, then only the best pages a search finds. That's RAG: search, then answer. The same 30 questions measure the difference.

## Before Saturday
1. **Bridge 2**, about 45 minutes: Python for search, then working as a team in git. `exercises/bridge2.html`.
2. **Get this week's files** (Thursday evening, in your team's repo): `git pull --no-rebase --no-edit upstream main`, then push, and your teammates `git pull`.
3. **Both keys in `.env`**: copy `.env` from your Week 2 folder, add the line `VOYAGE_API_KEY=…` from Thursday's private message, then `uv run week3_check.py`. The setup page has the details.
4. **Week 2 checkpoint** is due **Fri 11 Dec, 8 pm**.

## On Saturday
| Lab | Run | You change |
|---|---|---|
| 1 · Open book, the whole folder | `uv run lab1_whole_folder.py` | one rule in `prompts/handover_open_book.md`: "follow the runbook" becomes "trust the later date" (v2) |
| 2 · Search, then answer | `uv run with_without.py`, then `uv run lab2_search.py` | first one question without RAG and with it; then one word: `SEARCH = "keyword"` → `"meaning"` |
| 3 · Beat your number, as a team | `uv run lab3_beat_your_number.py` | one setting at a time, each one logged in `EVAL-NOTES.md` |

Tests, with no key and no cost: `uv run pytest tests/test_search.py tests/test_grading.py`.

## Which files do I open?
- **You open these:** the three `lab….py` files, `prompts/handover_open_book.md`, `EVAL-NOTES.md`.
- **ENGINE ROOM (can stay closed):** `search.py` (keyword and meaning search, the reranker), `handover_rag.py` (the app: search, then answer), `evalkit.py` (the exam and its reports), `common.py`.
- **Extend:** `how_big.py` (how big can the folder get? free).
- **Homework:** `app.py`, a web page for the app on your laptop.
- **For coders:** `demo_injection.py`, `stretch_citations.py`, `stretch_judge_pages.py`, `chroma_peek.py`, `tests/`.
- **For the board:** `official_run.py` re-runs your team's committed settings three times.
- **Setup:** `week3_check.py`. **Bridge 2:** `bridge2_python.py`, `bridge2_search.py`, `team/`.

## Step by step
Open `exercises/index.html` in your browser: the run-sheet, a page for every lab, and your team's checkpoint.

No uv? `python -m venv .venv`, activate it, `pip install -r requirements.txt`, then `python` instead of `uv run`. This week needs Python 3.11 or newer.
