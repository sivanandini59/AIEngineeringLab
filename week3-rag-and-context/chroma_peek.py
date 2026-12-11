"""For coders: what's inside the search database? Run Lab 2 with SEARCH = "meaning" first, then:

    uv run chroma_peek.py

Chroma keeps each piece of a document with its id, its file name and date (metadata), its text, and its
embedding: a long list of numbers from Voyage AI. Search by meaning finds the pieces whose numbers sit nearest
the question's. Nothing here is secret, and deleting chroma/ is always safe: it rebuilds itself.

The honest line: 45 documents would fit in a Python list. Chroma is what you'd use at 45,000, and the code is the same.
"""
import chromadb
from chromadb.config import Settings

import search

db = chromadb.PersistentClient(path=str(search.CHROMA_DIR), settings=Settings(anonymized_telemetry=False))
collections = db.list_collections()
if not collections:
    raise SystemExit('The database is empty: run Lab 2 with SEARCH = "meaning" first.')
for found in collections:
    stored = db.get_collection(found.name, embedding_function=None)
    print(f"COLLECTION {found.name}: {stored.count()} pieces · settings {found.metadata}")
    sample = stored.get(limit=3, include=["metadatas", "documents", "embeddings"])
    for piece_id, meta, text, numbers in zip(sample["ids"], sample["metadatas"], sample["documents"], sample["embeddings"]):
        print(f"  {piece_id:<34} {meta}")
        lines = text.splitlines()          # a paragraph piece starts with its document's title and date lines
        print(f"      text:      {(lines[2] if '#' in piece_id and len(lines) > 2 else lines[0])[:70]}")
        print(f"      embedding: {len(numbers)} numbers, starting {', '.join(f'{x:+.3f}' for x in numbers[:4])} ...")
    print()
