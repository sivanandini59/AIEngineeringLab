"""Lab 2, step 1: one question, without RAG and with it.      Run it:   uv run with_without.py

The same question three times, with the same prompt and the same model. Only the pages change:
  1. no pages: without RAG, the model has only what it learned in training, and it has never seen BillBandi;
  2. the 5 pages a search finds: with RAG;
  3. all 45 documents: the whole folder, Lab 1's ceiling.
For each one: how much it read, what it answered, and what that cost. Three calls, about a fifth of a cent.
"""
import evalkit

QUESTION = "What is the most rows one report export file can hold before it is split into parts?"   # CHANGE ME
SEARCH = "keyword"      # or "meaning" (needs your Voyage key)

# %% 1 · the question, and what the documents say
print(f"QUESTION: {QUESTION}\n")

# %% 2 · three ways, the same prompt: only the pages change
evalkit.one_way("1 · WITHOUT RAG: no pages", QUESTION, "no pages")
evalkit.one_way(f"2 · WITH RAG: the 5 pages search by {SEARCH} finds", QUESTION, SEARCH)
evalkit.one_way("3 · THE WHOLE FOLDER: all 45 documents", QUESTION, "whole folder")

# %% 3 · the answer key (only for the exam's 30 questions)
evalkit.answer_key(QUESTION)
