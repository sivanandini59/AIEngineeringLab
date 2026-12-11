"""Bridge 2: a tiny search, the simplest kind there is. You complete one line of it (Bridge 2 page, step 3).

It answers one question: which documents share the most words with the question?
On Saturday you meet two better searches. This one shows the idea underneath both.
"""
from pathlib import Path

# Words so common that they're in almost every document, so they would make every document look useful.
COMMON = {"a", "an", "and", "are", "at", "be", "by", "can", "do", "does", "for", "from", "has", "have", "how",
          "i", "in", "is", "it", "its", "my", "of", "on", "or", "our", "the", "to", "was", "we", "what", "when",
          "where", "which", "who", "why", "will", "with", "you"}


def read_folder(folder):
    """Every file in the folder, and in the folders inside it, as {name: text}."""
    documents = {}
    for file in sorted(Path(folder).rglob("*")):
        if file.is_file():
            name = file.relative_to(folder).as_posix()
            documents[name] = file.read_text(encoding="utf-8")
    return documents


def words(text):
    """The text as a set of lowercase words, with punctuation and the common words taken out."""
    text = text.lower()
    for mark in ".,:;?!()[]{}<>\"'`#*|=/":
        text = text.replace(mark, " ")
    return set(text.split()) - COMMON


def score(question, text):
    """How many words the question and the document share."""
    shared = words(question) & words(text)
    return 0          # YOUR TURN (Bridge 2, step 3): replace 0 with len(shared)


def search(question, documents, top=3):
    """The best `top` documents for the question, best first, as a list of (score, name)."""
    scored = []
    for name, text in documents.items():
        scored.append((score(question, text), name))
    return sorted(scored, reverse=True)[:top]
