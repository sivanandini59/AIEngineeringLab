"""ENGINE ROOM: search over BillBandi's 45 documents. You don't need to open this file.

In Bridge 2 you wrote a search that counts the words a page shares with the question. This file does the same
job with the tools teams use at work:

  search by keyword   bm25s, a library for BM25: the classic keyword ranking. Like yours, but rare words count
                      more than common ones, and a long page doesn't win just for being long. No key, no network.
  search by meaning   Voyage AI turns every page, and the question, into an embedding: a list of numbers that
                      stands for its meaning. Chroma, a vector database, stores the pages' embeddings in the
                      chroma/ folder and finds the ones nearest the question's. Needs VOYAGE_API_KEY in .env.
  the reranker        (Lab 3, RERANK = True) fetches 20 pages, then Voyage's reranker, a second, slower, more
                      careful reader, keeps the best few.

Try it:   uv run search.py "How often does payments-sync run?"            (keyword: free, no key)
          uv run search.py "How often does payments-sync run?" meaning    (needs your Voyage key)

For coders: find(question, how, k, pieces, rerank) is the whole interface. Voyage is called with httpx, about
ten lines (voyage_post), so you can see the HTTP: Week 4's tools are HTTP too.
"""
import hashlib
import os
import re
import sys
import time
from pathlib import Path

import httpx

from common import CHROMA_BROKEN, VOYAGE_BAD_KEY, VOYAGE_BUSY, VOYAGE_NO_KEY, VOYAGE_NO_NETWORK

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "handover" / "docs"          # the project folder, next to this one
CHROMA_DIR = HERE / "chroma"                      # the local search database; gitignored, rebuilds itself

VOYAGE_URL = "https://api.voyageai.com/v1"
EMBED_MODEL = "voyage-4"                          # docs.voyageai.com: 200M free tokens per account
RERANK_MODEL = "rerank-3"                         # the same free allowance, for the reranker
RERANK_FROM = 20                                  # the reranker reads this many pages and keeps the best few

HOWS = ("keyword", "meaning")
PIECE_SIZES = ("document", "paragraph")


# --------------------------------------------------------------------------- the pages
def date_of(source: str, text: str) -> str:
    """A page's date: the first yyyy-mm-dd in its first three lines, else in its file name, else ''."""
    for place in ("\n".join(text.splitlines()[:3]), source):
        found = re.search(r"\d{4}-\d{2}-\d{2}", place)
        if found:
            return found.group()
    return ""


def load_pieces(pieces: str = "document") -> list[dict]:
    """Every document as one piece, or cut into paragraphs. Each piece keeps its file name and date.
    A paragraph piece starts with its document's first two lines (the title and the date), so it isn't lost."""
    if pieces not in PIECE_SIZES:
        raise SystemExit(f'PIECES must be "document" or "paragraph", not {pieces!r}')
    out = []
    for path in sorted(DOCS.rglob("*")):
        if not path.is_file():
            continue
        source = path.relative_to(DOCS).as_posix()
        text = path.read_text(encoding="utf-8")
        date = date_of(source, text)
        if pieces == "document":
            out.append({"id": source, "source": source, "date": date, "text": text})
            continue
        lines = text.splitlines()
        head, body = "\n".join(lines[:2]), "\n".join(lines[2:])
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()] or [""]
        for number, paragraph in enumerate(paragraphs, start=1):
            out.append({"id": f"{source}#{number}", "source": source, "date": date,
                        "text": (head + "\n" + paragraph).strip()})
    return out


# --------------------------------------------------------------------------- search by keyword (bm25s)
_keyword_index = {}


def keyword(question: str, k: int, pieces: str = "document") -> list[tuple[dict, float]]:
    """The k pieces whose words best match the question's, best first, with their BM25 scores."""
    import bm25s
    if pieces not in _keyword_index:
        items = load_pieces(pieces)
        index = bm25s.BM25()
        index.index(bm25s.tokenize([p["text"] for p in items], stopwords="en", show_progress=False),
                    show_progress=False)
        _keyword_index[pieces] = (items, index)
    items, index = _keyword_index[pieces]
    query = bm25s.tokenize([question], stopwords="en", return_ids=False, show_progress=False)
    found, scores = index.retrieve(query, k=min(k, len(items)), show_progress=False)
    return [(items[int(i)], float(s)) for i, s in zip(found[0], scores[0])]


# --------------------------------------------------------------------------- Voyage AI, over plain HTTP
def voyage_post(path: str, payload: dict) -> dict:
    """One call to Voyage AI's API. Waits and tries again if it's busy; setup problems stop with a plain message."""
    key = os.getenv("VOYAGE_API_KEY", "").strip()
    if not key or "REPLACE_ME" in key:
        raise SystemExit(VOYAGE_NO_KEY)
    for wait in (2, 5, 10, 20, 0):
        try:
            reply = httpx.post(f"{VOYAGE_URL}/{path}", json=payload, timeout=60,
                               headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as err:                 # no network, DNS, a timeout (the error never holds the key)
            raise SystemExit(f"{VOYAGE_NO_NETWORK}\n  ({type(err).__name__})")
        if reply.status_code == 401:
            raise SystemExit(VOYAGE_BAD_KEY)
        if reply.status_code == 429 or reply.status_code >= 500:
            if wait:
                time.sleep(wait)
                continue
            raise SystemExit(VOYAGE_BUSY)
        if reply.status_code != 200:
            raise SystemExit(f"\nSTOP: Voyage AI replied {reply.status_code}: {reply.text[:200]}\n"
                             "  Post this line in the group.")
        return reply.json()


def embed(texts: list[str], input_type: str) -> list[list[float]]:
    """Embeddings from Voyage AI: input_type "document" for pages, "query" for questions."""
    data = voyage_post("embeddings", {"input": texts, "model": EMBED_MODEL, "input_type": input_type})
    return [row["embedding"] for row in sorted(data["data"], key=lambda row: row["index"])]


def rerank(question: str, texts: list[str], k: int) -> list[int]:
    """Voyage's reranker reads every text next to the question and returns the positions of the best k."""
    data = voyage_post("rerank", {"query": question, "documents": texts, "model": RERANK_MODEL, "top_k": k})
    return [row["index"] for row in data["data"]]


# --------------------------------------------------------------------------- search by meaning (Voyage + Chroma)
_collections = {}
_query_embeddings = {}


def fingerprint(items: list[dict]) -> str:
    """Changes when a page, the way pages are cut, or the embedding model changes: then Chroma is rebuilt."""
    digest = hashlib.sha256(EMBED_MODEL.encode())
    for p in items:
        digest.update(p["id"].encode() + b"\0" + p["text"].encode() + b"\0")
    return digest.hexdigest()[:16]


def collection(pieces: str = "document"):
    """The Chroma collection of embedded pieces, built once (one Voyage call) and kept in chroma/."""
    if pieces in _collections:
        return _collections[pieces]
    import chromadb
    from chromadb.config import Settings
    items = load_pieces(pieces)
    name = f"handover-{pieces}-{EMBED_MODEL}"
    stamp = fingerprint(items)
    try:
        db = chromadb.PersistentClient(path=str(CHROMA_DIR), settings=Settings(anonymized_telemetry=False))
        stored = next((c for c in db.list_collections() if c.name == name), None)
        if stored is not None and (stored.metadata or {}).get("fingerprint") != stamp:
            db.delete_collection(name)                 # the pages changed since it was built
            stored = None
        if stored is None:
            print(f"  (building the search database in chroma/: {len(items)} pieces, one Voyage call)")
            vectors = embed([p["text"] for p in items], "document")
            stored = db.create_collection(name, metadata={"hnsw:space": "cosine", "fingerprint": stamp},
                                          embedding_function=None)
            stored.add(ids=[p["id"] for p in items], embeddings=vectors, documents=[p["text"] for p in items],
                       metadatas=[{"source": p["source"], "date": p["date"]} for p in items])
        else:
            stored = db.get_collection(name, embedding_function=None)
    except SystemExit:
        raise
    except Exception as err:                           # a locked or damaged chroma/ folder
        raise SystemExit(f"{CHROMA_BROKEN}\n  ({type(err).__name__}: {str(err)[:120]})")
    _collections[pieces] = (stored, {p["id"]: p for p in items})
    return _collections[pieces]


def remember_questions(questions: list[str]) -> None:
    """Embed many questions in ONE Voyage call (an exam's 30), so search by meaning doesn't call once per question."""
    new = [q for q in dict.fromkeys(questions) if q not in _query_embeddings]
    if new:
        for question, vector in zip(new, embed(new, "query")):
            _query_embeddings[question] = vector


def meaning(question: str, k: int, pieces: str = "document") -> list[tuple[dict, float]]:
    """The k pieces nearest the question in meaning, best first, with their similarity (1 = the same meaning)."""
    stored, by_id = collection(pieces)
    remember_questions([question])
    hits = stored.query(query_embeddings=[_query_embeddings[question]], n_results=min(k, len(by_id)))
    return [(by_id[i], round(1 - d, 4)) for i, d in zip(hits["ids"][0], hits["distances"][0])]


# --------------------------------------------------------------------------- the one function everything uses
def check_settings(how: str, k: int, pieces: str) -> None:
    if how not in HOWS:
        raise SystemExit(f'SEARCH must be "keyword" or "meaning", not {how!r}')
    if not isinstance(k, int) or k < 1:
        raise SystemExit(f"TOP_K must be a whole number, 1 or more, not {k!r}")
    if pieces not in PIECE_SIZES:
        raise SystemExit(f'PIECES must be "document" or "paragraph", not {pieces!r}')


_found = {}


def find(question: str, how: str = "keyword", k: int = 5, pieces: str = "document", rerank_it: bool = False) -> list[dict]:
    """The k best pieces for a question, best first. Each: id, source (file name), date, text, rank, score.
    Search gives the same pages for the same question every time, so each answer is remembered for this run."""
    check_settings(how, k, pieces)
    key = (question, how, k, pieces, rerank_it)
    if key not in _found:
        search = keyword if how == "keyword" else meaning
        hits = search(question, max(k, RERANK_FROM) if rerank_it else k, pieces)
        if rerank_it:
            order = rerank(question, [piece["text"] for piece, _ in hits], k)
            hits = [hits[i] for i in order]
        _found[key] = [{**piece, "rank": rank, "score": round(score, 4)}
                       for rank, (piece, score) in enumerate(hits[:k], start=1)]
    return _found[key]


def show(question: str, how: str = "keyword", k: int = 5, pieces: str = "document", rerank_it: bool = False) -> None:
    """Print the pages search finds for one question: rank, file name, date and the page's first line."""
    print(f"QUESTION: {question}\nTHE {k} PAGES SEARCH BY {how.upper()} FINDS, best first:")
    for page in find(question, how, k, pieces, rerank_it):
        first = page["text"].splitlines()[0].lstrip("# ").strip()
        print(f"  {page['rank']}. {page['source']:<40} {page['date'] or '(no date)':<11} {first[:60]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Usage: uv run search.py "your question" [keyword|meaning]')
    show(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "keyword")
