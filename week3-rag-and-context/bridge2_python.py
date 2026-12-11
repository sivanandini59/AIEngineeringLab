"""Bridge 2: Python for search. No API key needed; nothing leaves your laptop.

Run it:    uv run bridge2_python.py
(Optional, for coders: click "Run Cell" above each "# %%" line in VS Code. Bridge 2 page, step 5.)

The story: you've joined BillBandi, and a teammate asks you a question. The answer is somewhere in the
team's 45 documents. This file finds the 3 documents most likely to hold it, the simplest way there is:
count the words each one shares with the question. The search itself is in bridge2_search.py, and you
complete one line of it.
"""
# %% 1 · Read every document in BillBandi's folder
from bridge2_search import read_folder, search, words

documents = read_folder("../handover/docs")
print(len(documents), "documents. The first three:")
for name in list(documents)[:3]:
    print("  ", name)

# %% 2 · Split the question into words
QUESTION = "Which port does reports-service listen on?"     # CHANGE ME (Bridge 2, step 4): ask your own
print("\nQUESTION:", QUESTION)
print("Its words, without the common ones:", sorted(words(QUESTION)))

# %% 3 · Score every document, and keep the best 3
results = search(QUESTION, documents, top=3)
print("\nTHE TOP 3      (score = how many words it shares with the question)")
for points, name in results:
    print(f"  {points}   {name}")

# %% 4 · Read the best one: only its lines that share a word with the question
best = results[0][1]
print(f"\nIN {best}:")
for line in documents[best].splitlines():
    if words(line) & words(QUESTION):
        print("  ", line.strip())
