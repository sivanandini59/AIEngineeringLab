"""Tests for bridge2_search.py. Run them from the week folder:   uv run pytest tests/test_bridge2.py

Two of these wait for your line in bridge2_search.py (Bridge 2, step 3): until then they fail.
"""
from bridge2_search import read_folder, score, search, words


def test_words_are_lowercase_without_punctuation_or_common_words():
    assert words("Which PORT does it use?") == {"port", "use"}


def test_names_with_dashes_stay_whole():
    assert "reports-service" in words("Restart reports-service now.")


def test_score_counts_the_shared_words():
    assert score("Which port does reports-service use?", "reports-service listens on port 8443") == 2


def test_search_puts_the_best_document_first():
    documents = {"a.md": "port 8443 for reports-service", "b.md": "the on-call rota", "c.md": "port"}
    assert search("Which port does reports-service use?", documents, top=2) == [(2, "a.md"), (1, "c.md")]


def test_the_project_folder_has_45_documents():
    assert len(read_folder("../handover/docs")) == 45
