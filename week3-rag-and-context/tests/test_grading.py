"""Tests for the marker and the reports in evalkit.py. No model, no key, no cost.

A marker you haven't tested can make a bad system look good, so it's fed fakes: perfect answers must score +30,
"not in the documents" to everything +8, confident guesses -30, and near misses (the right digits in the wrong
number) must lose a point. The same rules as Week 2: your Week 3 number and your baseline are comparable.
"""
import json
import re

import pytest

import evalkit
import handover_rag
import search
from handover_rag import Answer

QUESTIONS = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)


def said(text: str) -> Answer:
    return Answer(status="answered", answer=text, sources=[])


def test_reference_answers_score_plus_30():
    def perfect(q):
        return said(q["answer"]) if q["answerable"] else Answer(status="not_in_docs", answer="", sources=[])
    assert sum(evalkit.grade_answer(q, perfect(q)) for q in QUESTIONS) == 30


def test_always_not_in_docs_scores_plus_8():
    honest = Answer(status="not_in_docs", answer="", sources=[])
    assert sum(evalkit.grade_answer(q, honest) for q in QUESTIONS) == 8


def test_confident_guesses_score_minus_30_and_near_misses_lose_a_point():
    guess = said("It's probably the usual default, 8080, set up by the platform team.")
    assert sum(evalkit.grade_answer(q, guess) for q in QUESTIONS) == -30
    near_misses = {
        "Q02": "50,000 rows, the usual limit.",
        "Q06": "Mismatches above Rs 1,500 per shop raise a ticket.",
        "Q07": "1200 requests per hour per shop.",
        "Q08": "Within 4 hours (90% of the time).",
        "Q15": "Every 30 minutes, as set up in 2026.",
        "Q16": "Raw files are kept for 4000 days.",
    }
    by_id = {q["id"]: q for q in QUESTIONS}
    for qid, text in near_misses.items():
        assert evalkit.grade_answer(by_id[qid], said(text)) == -1, qid


def test_retrieval_counts_a_page_found_and_every_page_found():
    q = {"sources": ["config/payments-sync.yaml", "postmortems/PM-2026-09-payments-delay.md"]}
    pages = [{"source": "runbooks/payments-sync.md"}, {"source": "config/payments-sync.yaml"}]
    assert evalkit.retrieval(q, pages) == {"found": True, "every": False, "rank": 2,
                                           "missing": ["postmortems/PM-2026-09-payments-delay.md"]}
    assert evalkit.retrieval(q, [{"source": "wiki/on-call.md"}])["found"] is False


def test_a_two_page_question_with_one_page_is_a_part_search_miss(capsys):
    """Arun's Wednesday run: Q22 needs the runbook AND the handover note; search by meaning brought only the runbook,
    so the model named the old owner. That's half a search miss, not an answer miss."""
    q22 = next(q for q in QUESTIONS if q["id"] == "Q22")
    row = {"status": "ok", "points": -1, "answer": said("Check PaySetu's status page. The pages don't name an owner."),
           "pages": ["tickets/T-4170.md", "runbooks/payments-sync.md"]}
    evalkit.misses([q22], [row], evalkit.normal({"search": "meaning"}))
    out = capsys.readouterr().out
    assert "part search miss: it got runbooks/payments-sync.md (rank 2), but not 00-handover-note.md" in out
    row["pages"] = ["00-handover-note.md", "runbooks/payments-sync.md"]
    evalkit.misses([q22], [row], evalkit.normal({"search": "keyword"}))
    assert "answer miss: the right page was there" in capsys.readouterr().out


def test_a_paragraph_without_the_answer_is_a_search_miss(capsys):
    """Arun's paragraph run, 10 Dec: Q10's post-mortem arrived, but not its root-cause paragraph, so the model rightly
    said "not in the documents". That's a search miss (fix the search), not an answer miss (fix the prompt)."""
    q10 = next(q for q in QUESTIONS if q["id"] == "Q10")
    pm = "postmortems/PM-2026-11-export-500.md"
    what_happened, root_cause = [p["id"] for p in search.load_pieces("paragraph") if p["source"] == pm][:2]
    row = {"status": "ok", "points": 0, "answer": Answer(status="not_in_docs", answer="", sources=[]),
           "pages": ["tickets/T-4127.md", pm], "pieces": ["tickets/T-4127.md#1", what_happened]}
    paragraphs = evalkit.normal({"search": "meaning", "pieces": "paragraph"})
    evalkit.misses([q10], [row], paragraphs)
    assert (f"search miss: part of the right page arrived ({pm}, rank 2), but not the paragraph with the answer"
            in capsys.readouterr().out)
    row["pieces"] = ["tickets/T-4127.md#1", root_cause]
    evalkit.misses([q10], [row], paragraphs)
    assert "answer miss: the right page was there" in capsys.readouterr().out


def test_the_middle_of_three_runs_counts():
    runs = [[{"status": "ok", "points": p}] for p in (5, -2, 3)]
    assert evalkit.score(evalkit.middle(runs)) == 3


def test_settings_in_words_and_in_file_names():
    assert evalkit.label({"search": "whole folder"}) == "whole-folder"
    assert evalkit.label({"search": "meaning", "top_k": 3, "pieces": "paragraph", "rerank": True}) == \
        "meaning-top3-paragraph-rerank"
    assert evalkit.describe({"search": "keyword", "top_k": 1}) == "search by keyword, 1 page a question"


def test_a_changed_prompt_with_the_same_version_stops_before_spending(tmp_path, monkeypatch):
    monkeypatch.setattr(evalkit, "RESULTS", tmp_path)
    saved = {"prompt_version": handover_rag.version(), "prompt_text": "an older wording of the prompt"}
    (tmp_path / "lab1_v1_whole-folder_claude-haiku-5-5.json").write_text(json.dumps(saved), encoding="utf-8")
    with pytest.raises(SystemExit, match="version line still says"):
        evalkit.guard_version()


def test_the_same_prompt_and_version_runs_again(tmp_path, monkeypatch):
    monkeypatch.setattr(evalkit, "RESULTS", tmp_path)
    saved = {"prompt_version": handover_rag.version(), "prompt_text": evalkit.prompt_body(handover_rag.PROMPT_FILE)}
    (tmp_path / "lab2_v1_keyword-top5_claude-haiku-5-5.json").write_text(json.dumps(saved), encoding="utf-8")
    evalkit.guard_version()                     # no STOP


def test_the_score_card_says_what_rag_changed(tmp_path, monkeypatch, capsys):
    """Without RAG (the Week 2 baseline, question by question) next to today. No pages means no RAG at all."""
    assert handover_rag.pages_for("anything", handover_rag.NO_PAGES) == []
    week2 = [{"id": q["id"], "status": "ok", "points": 0 if q["answerable"] else 1,
              "usage": {"cost_usd": 0.0001}} for q in QUESTIONS]
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"score": 8, "rows": week2}), encoding="utf-8")
    monkeypatch.setattr(evalkit, "BASELINE_FILE", baseline)
    today = [{"id": q["id"], "status": "ok", "points": 1 if q["id"] != "Q22" else -1,
              "usage": {"cost_usd": 0.0002}} for q in QUESTIONS]
    evalkit.rag_changed(QUESTIONS, today, evalkit.normal({"search": "meaning"}))
    out = capsys.readouterr().out
    assert "WITHOUT RAG (your Week 2 baseline, no pages)   ->   WITH RAG (today)" in out
    assert re.search(r"right answers, of 22:\s+0\s+->\s+21\n", out)
    assert re.search(r"wrong or made up:\s+0\s+->\s+1\n", out)
    assert re.search(r"cost of a run:\s+\$0\.0030\s+->\s+\$0\.0060", out)
