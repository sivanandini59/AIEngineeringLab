"""Lab 1: open book, the whole folder.      Run it:   uv run lab1_whole_folder.py

Last week's 30 questions, and this time the model gets all 45 of BillBandi's documents in every prompt.
About 2 minutes, about 3 cents. This is the score search has to come close to, with far fewer pages.
"""
import evalkit

MODEL = "claude-haiku-5-5"
OPEN_BOOK = {"search": "whole folder"}      # every question gets all 45 documents

# %% 1 · the exam paper: the same 30 questions as your Week 2 baseline
questions = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)

# %% 2 · RUN, open book.   PREDICT first: your closed-book baseline was about +8. What will this be?
runs = evalkit.run_exam(questions, MODEL, OPEN_BOOK)

# %% 3 · READ the score card: the score next to your baseline, what it cost, and what it missed
evalkit.score_card(questions, runs, OPEN_BOOK, MODEL)

# %% 4 · SAVE it in results/ (commit it: checkpoint item 1)
evalkit.save_run("lab1", runs, OPEN_BOOK, MODEL)
# CHANGE ME (Lab 1): now change one rule in prompts/handover_open_book.md (its CHANGE ME line says which), and run again.
