"""Lab 2: search, then answer (that's RAG).      Run it:   uv run lab2_search.py

Now each question gets only the 5 pages a search finds, not all 45. First a free check that search found the
right pages (the retrieval report), then the exam. Under a minute, under a cent.
"""
import evalkit
import search

MODEL = "claude-haiku-5-5"
SEARCH = "keyword"      # CHANGE ME (Lab 2): "meaning", then run the whole file again
RAG = {"search": SEARCH, "top_k": 5}        # 5 pages for each question: the board's budget

# %% 1 · ONE QUESTION: the 5 pages search finds for it, best first
search.show("How often does payments-sync run?", SEARCH, 5)

# %% 2 · THE RETRIEVAL REPORT (no Claude call): for each question, did the right page come back?
questions = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)
evalkit.retrieval_report(questions, RAG)

# %% 3 · RUN the exam with only those pages.   PREDICT first: higher or lower than Lab 1's whole folder?
runs = evalkit.run_exam(questions, MODEL, RAG)

# %% 4 · READ the score card: every miss is labelled "search miss" or "answer miss"
evalkit.score_card(questions, runs, RAG, MODEL)

# %% 5 · SAVE it in results/ (commit it: checkpoint item 2)
evalkit.save_run("lab2", runs, RAG, MODEL)
