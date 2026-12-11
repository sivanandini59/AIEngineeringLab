"""Tests for search.py. No key, no network, no cost: search by keyword runs on the laptop, and search by meaning is
tested with made-up embeddings in a throwaway Chroma folder, so Voyage is never called.

The numbers below are the ones the Week 3 pages and slides quote. If the documents or the search change, these
tests say so before the class does.
"""
import hashlib
import math
import re

import evalkit
import search

QUESTIONS = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)
ANSWERABLE = [q for q in QUESTIONS if q["answerable"]]


def test_the_folder_has_45_documents_each_with_its_file_name():
    pieces = search.load_pieces("document")
    assert len(pieces) == 45
    assert all(p["source"] and p["text"] for p in pieces)


def test_every_document_but_one_example_file_has_a_date():
    undated = [p["source"] for p in search.load_pieces("document") if not p["date"]]
    assert undated == ["config/payments-sync.env.example"]


def test_paragraph_pieces_keep_their_documents_title_and_date():
    pieces = search.load_pieces("paragraph")
    assert len(pieces) > 45
    for piece in pieces:
        assert piece["text"].startswith("#"), piece["id"]      # each starts with its document's title line


def test_keyword_search_finds_the_config_file_for_the_port_question():
    pages = search.find("Which port does reports-service listen on?", "keyword", 5)
    assert [p["rank"] for p in pages] == [1, 2, 3, 4, 5]
    assert "config/reports-service.yaml" in [p["source"] for p in pages]


def test_keyword_top5_finds_a_right_page_for_21_of_22_and_misses_the_new_owner():
    found = {q["id"]: evalkit.retrieval(q, search.find(q["question"], "keyword", 5))["found"] for q in ANSWERABLE}
    assert sum(found.values()) == 21
    assert [qid for qid, hit in found.items() if not hit] == ["Q13"]     # the Lab 2 page's search miss


def test_keyword_top1_finds_a_right_page_for_12_of_22():
    assert sum(evalkit.retrieval(q, search.find(q["question"], "keyword", 1))["found"] for q in ANSWERABLE) == 12


def test_settings_are_checked_in_plain_words():
    for bad in (("meening", 5, "document"), ("keyword", 0, "document"), ("keyword", 5, "page")):
        try:
            search.check_settings(*bad)
        except SystemExit as stop:
            assert "must be" in str(stop)
        else:
            raise AssertionError(f"{bad} was accepted")


def fake_embed(texts, input_type):
    """Made-up embeddings: each word lands in one of 64 slots. Enough to test the plumbing, not the meaning."""
    vectors = []
    for text in texts:
        v = [0.0] * 64
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            v[int(hashlib.md5(word.encode()).hexdigest(), 16) % 64] += 1
        norm = math.sqrt(sum(x * x for x in v)) or 1
        vectors.append([x / norm for x in v])
    return vectors


def test_meaning_search_stores_pieces_in_chroma_and_queries_them(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "embed", fake_embed)
    monkeypatch.setattr(search, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(search, "_collections", {})
    monkeypatch.setattr(search, "_query_embeddings", {})
    monkeypatch.setattr(search, "_found", {})
    pages = search.find("Which port does reports-service listen on?", "meaning", 3)
    assert len(pages) == 3 and all(p["source"] and "date" in p for p in pages)
    assert (tmp_path / "chroma").exists()


def test_meaning_search_without_a_voyage_key_stops_with_a_plain_message(monkeypatch):
    monkeypatch.delenv("VOYAGE_API_KEY", raising=False)
    try:
        search.voyage_post("embeddings", {"input": ["x"], "model": search.EMBED_MODEL})
    except SystemExit as stop:
        assert "VOYAGE_API_KEY" in str(stop) and 'SEARCH = "keyword"' in str(stop)
    else:
        raise AssertionError("no STOP message")
