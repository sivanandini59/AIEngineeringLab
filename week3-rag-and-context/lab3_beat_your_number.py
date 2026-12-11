"""Lab 3: beat your number, as a team.      Run it:   uv run lab3_beat_your_number.py

Change ONE setting (or one line of the prompt), predict, run, and write the result in EVAL-NOTES.md. Then the next.
Each run sits the exam 3 times and the middle score counts, like the official board: about 1 minute, about 2 cents.
The board's rule: at most 5 pages a question.
"""
import evalkit

MODEL = "claude-haiku-5-5"
# CHANGE ME (Lab 3): one setting at a time
SEARCH = "meaning"      # "keyword" or "meaning"
TOP_K = 5               # how many pages each question gets: 1 to 5
PIECES = "document"     # "document" (whole pages) or "paragraph" (smaller pieces)
RERANK = False          # True: fetch 20 pages, and a second, more careful reader keeps the best TOP_K
RUNS = 3                # the board runs your settings 3 times and takes the middle score

SETTINGS = {"search": SEARCH, "top_k": TOP_K, "pieces": PIECES, "rerank": RERANK}

# %% 1 · RUN.   PREDICT first, and write it in EVAL-NOTES.md: better or worse than your last run?
questions = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)
runs = evalkit.run_exam(questions, MODEL, SETTINGS, RUNS)

# %% 2 · READ the score card
evalkit.score_card(questions, runs, SETTINGS, MODEL)

# %% 3 · SAVE: every run stays in results/, and you see your team's best so far
evalkit.save_run("lab3", runs, SETTINGS, MODEL)
