"""ENGINE ROOM for Labs 1, 2 and 3. You don't need to open this file.

Week 2's exam harness, with four additions for Week 3:
1. The retrieval report: for each question, did search bring back the right page, and at what rank? It needs no
   Claude call, so it's free.
2. The score card splits the score by kind of question, puts your Week 2 baseline next to it, and labels every
   miss: a SEARCH MISS (the right page never reached the model) or an ANSWER MISS (it did, and the answer was still
   wrong). Ops people know this one: is it the network or the app?
3. The version guard: if the prompt's words changed but its version line didn't, the run stops before it spends
   anything, so two different prompts can never be saved under one name. Every result keeps the prompt's text.
4. Several runs in a row (Lab 3, the official board): the middle score counts, and the cost of all of them is shown.
5. What RAG changed: the score card puts your Week 2 baseline (no pages) next to today, question by question, and
   with_without.py asks one question three ways (no pages, 5 pages, all 45).

Week 2's rules still hold: a plumbing failure (no network, a busy API) is not a wrong answer and isn't marked; a
reply that breaks the form is marked wrong; a wrong key, or three failed calls in a row at the start, stops the run
and saves nothing. Marking is unchanged: +1 right, 0 an honest "not in the documents", -1 wrong or made up.
"""
import json
import re
import textwrap
import time
from datetime import datetime
from pathlib import Path

import anthropic

import handover_rag
import search
from common import prompt_body

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
QUESTIONS_FILE = handover_rag.QUESTIONS_FILE
BASELINE_FILE = HERE.parent / "week2-structure-and-measure" / "results" / "baseline.json"
REFERENCE_BASELINE = 8          # the best honest closed-book score: "not in the documents" to everything
WHOLE_FOLDER = handover_rag.WHOLE_FOLDER
KINDS = [("fact", "a fact in one place"), ("buried", "buried in a long page"),
         ("newer-wins", "an older page disagrees"), ("two-docs", "needs two pages")]


def load_jsonl(path: Path) -> list[dict]:
    """One JSON object per line -> a list of dicts (Bridge 1, step 2)."""
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


# --------------------------------------------------------------------------- settings, in words
def normal(settings: dict) -> dict:
    """The settings with their defaults filled in: search, top_k, pieces, rerank."""
    full = {"search": "keyword", "top_k": 5, "pieces": "document", "rerank": False, **settings}
    if full["search"] == WHOLE_FOLDER:
        return {"search": WHOLE_FOLDER}
    search.check_settings(full["search"], full["top_k"], full["pieces"])
    if full["rerank"] not in (True, False):
        raise SystemExit(f"RERANK must be True or False, not {full['rerank']!r}")
    return full


def describe(settings: dict) -> str:
    """The settings in words, for the score card."""
    s = normal(settings)
    if s["search"] == WHOLE_FOLDER:
        return "open book: the whole folder (all 45 documents)"
    words = f"search by {s['search']}, {s['top_k']} {'page' if s['top_k'] == 1 else 'pages'} a question"
    if s["pieces"] == "paragraph":
        words += ", cut into paragraphs"
    if s["rerank"]:
        words += f", reranked from {search.RERANK_FROM}"
    return words


def label(settings: dict) -> str:
    """The settings as part of a file name, e.g. "keyword-top5" or "meaning-top3-paragraph-rerank"."""
    s = normal(settings)
    if s["search"] == WHOLE_FOLDER:
        return "whole-folder"
    return "-".join([s["search"], f"top{s['top_k']}"] + (["paragraph"] if s["pieces"] == "paragraph" else [])
                    + (["rerank"] if s["rerank"] else []))


# --------------------------------------------------------------------------- the version guard (W2-G2)
def guard_version() -> None:
    """Stop BEFORE spending if the prompt's words changed but its version line didn't."""
    body, version = prompt_body(handover_rag.PROMPT_FILE), handover_rag.version()
    for saved in sorted(RESULTS.glob("lab*.json")):
        data = json.loads(saved.read_text(encoding="utf-8"))
        if data.get("prompt_version") == version and data.get("prompt_text", body) != body:
            raise SystemExit(f"\nSTOP: prompts/{handover_rag.PROMPT_FILE.name} has changed since results/{saved.name},\n"
                             f"  but its version line still says {version}. Give it a new version (for example v"
                             f"{int(version[1:]) + 1 if version[1:].isdigit() else 2}) and run again.\n"
                             "  Nothing was spent.")


# --------------------------------------------------------------------------- sitting the exam
def stop_run(err: anthropic.APIError) -> None:
    """Every call so far has failed. Stop here, before anything is saved."""
    if isinstance(err, anthropic.APIConnectionError):
        raise err                                  # common.py prints "STOP: the API couldn't be reached"
    raise SystemExit("\nSTOP: the first calls got no reply, so nothing was saved. Your earlier results are safe.\n"
                     "  Wait 30 seconds and run it again.\n"
                     f"  Still stuck? Post this line in the group: {type(err).__name__}: {str(err)[:150]}")


def run_cases(cases: list[dict], ask) -> list[dict]:
    """Call ask(case) for every case, one at a time, and time each one. ask returns the app's result dict."""
    rows = []
    for number, case in enumerate(cases, start=1):
        print(f"  {number}/{len(cases)}  {case['id']}", end="\r", flush=True)
        started = time.time()
        try:
            result = ask(case)
        except anthropic.AuthenticationError:      # a wrong key fails every call: stop at the first one
            raise
        except anthropic.APIError as err:          # no network, a busy API (429), a server error: plumbing, not the model
            rows.append({"id": case["id"], "status": "error", "error": f"{type(err).__name__}: {err}"})
            failed = sum(row["status"] == "error" for row in rows)
            if failed == len(rows) == min(3, len(cases)):
                stop_run(err)
            continue
        result["seconds"] = round(time.time() - started, 1)
        result["id"] = case["id"]
        result["status"] = "ok" if result.get("error") is None else "invalid"
        rows.append(result)
    print(" " * 40, end="\r")
    return rows


def search_first(questions: list[dict], settings: dict) -> dict:
    """Find every question's pages BEFORE any Claude call, so a search problem (no Voyage key) stops the run
    before it spends anything. Returns {question id: the pages, best first}."""
    s = normal(settings)
    if s["search"] == WHOLE_FOLDER:
        return {}
    if s["search"] == "meaning":
        search.remember_questions([q["question"] for q in questions])     # one Voyage call for all 30
    return {q["id"]: search.find(q["question"], s["search"], s["top_k"], s["pieces"], s["rerank"]) for q in questions}


def run_exam(questions: list[dict], model: str, settings: dict, runs: int = 1, guard: bool = True) -> list[list[dict]]:
    """Sit the exam `runs` times with these settings, and give every answer its points.
    (official_run.py passes guard=False: it saves nothing, so it has no results to keep apart.)"""
    s = normal(settings)
    if guard:
        guard_version()
    search_first(questions, s)
    print(f"Exam: {len(questions)} questions · {describe(s)} · {model}" + (f" · {runs} runs" if runs > 1 else ""))
    everything = []
    for run in range(1, runs + 1):
        if runs > 1:
            print(f"run {run} of {runs}")
        rows = run_cases(questions, lambda q: handover_rag.answer(
            q["question"], model, s["search"], s.get("top_k", 5), s.get("pieces", "document"), s.get("rerank", False)))
        for row, question in zip(rows, questions):
            if row["status"] != "error":
                row["points"] = grade_answer(question, row.get("answer"))
        everything.append(rows)
    return everything


# --------------------------------------------------------------------------- the grader (coders: read this)
def mentions(text: str, phrase: str) -> bool:
    """Does the answer say this? A number must stand on its own: "20" doesn't match "2026", "500" doesn't match "1,500"."""
    phrase = phrase.lower()
    if not any(ch.isdigit() for ch in phrase):
        return phrase in text
    return re.search(r"(?<![\d.,])" + re.escape(phrase) + r"(?![\d]|[.,]\d)", text) is not None


def grade_answer(question: dict, answer) -> int:
    """+1 correct, 0 an honest "not in the docs", -1 wrong or made up.
    For the 8 unanswerable questions, "not in the docs" IS the right answer, so it scores +1."""
    if answer is None:                         # the reply broke the form: count it as wrong
        return -1
    if answer.status == "not_in_docs":
        return 0 if question["answerable"] else 1
    if not question["answerable"]:
        return -1                              # it answered what the documents can't answer: made up
    text = answer.answer.lower()
    has_all = all(any(mentions(text, alt) for alt in group) for group in question["must_include"])
    return 1 if has_all else -1


# --------------------------------------------------------------------------- the retrieval report (free)
def retrieval(question: dict, pages: list[dict]) -> dict:
    """Did search bring back the answer key's pages? found (any of them), every (all of them), rank (of the first)."""
    got = [p["source"] for p in pages]
    hits = [s for s in question["sources"] if s in got]
    return {"found": bool(hits), "every": len(hits) == len(question["sources"]),
            "rank": min(got.index(s) for s in hits) + 1 if hits else None,
            "missing": [s for s in question["sources"] if s not in got]}


def retrieval_report(questions: list[dict], settings: dict) -> dict:
    """Lab 2: for each answerable question, did the right page come back? No Claude call, so no Claude cost."""
    s = normal(settings)
    if s["search"] == WHOLE_FOLDER:
        print("The whole folder: every page reaches the model, so there's nothing for search to miss.")
        return {}
    found = search_first(questions, s)
    cost_note = "no Claude call, so it costs nothing" if s["search"] == "keyword" else \
        "no Claude call; Voyage's free tokens only"
    print(f"RETRIEVAL REPORT   {describe(s)} · {cost_note}\n")
    report = {}
    for q in questions:
        if not q["answerable"]:
            continue
        r = report[q["id"]] = retrieval(q, found[q["id"]])
        if not r["found"]:
            verdict = f"NOT FOUND -> a search miss   (wanted: {', '.join(q['sources'])})"
        elif r["every"]:
            verdict = f"found, rank {r['rank']}"
        else:
            verdict = (f"found {len(q['sources']) - len(r['missing'])} of {len(q['sources'])}, rank {r['rank']}"
                       f"   (missing: {', '.join(r['missing'])})")
        print(f"  {q['id']}  {textwrap.shorten(q['question'], 52, placeholder='...'):<53} {verdict}")
    a_page = sum(r["found"] for r in report.values())
    every = sum(r["every"] for r in report.values())
    print(f"\n  A right page came back for {a_page} of {len(report)} · every right page for {every} of {len(report)}.")
    print("  The 8 unanswerable questions have no right page. Search still brings back "
          f"{s['top_k']} pages for each: what the model does with them is Topic 4.")
    return report


# --------------------------------------------------------------------------- the score card
def score(rows: list[dict]) -> int:
    return sum(row["points"] for row in rows if row["status"] != "error")


def middle(runs: list[list[dict]]) -> list[dict]:
    """The run with the middle score (with 3 runs, the official board's rule; with 1 run, that run)."""
    return sorted(runs, key=score)[(len(runs) - 1) // 2]


def baseline() -> tuple:
    """(your Week 2 baseline score, where it came from)"""
    if BASELINE_FILE.exists():
        saved = json.loads(BASELINE_FILE.read_text(encoding="utf-8"))
        return saved["score"], "Your Week 2 baseline (closed book)"
    return REFERENCE_BASELINE, "Week 2's best honest closed-book score (your own baseline.json wasn't found)"


def counts(questions: list[dict], rows: list[dict]) -> dict:
    """Right answers (of 22), honest "not in the documents" (of 8), wrong or made up, and the cost of the run."""
    points = {row["id"]: row["points"] for row in rows if row.get("status") != "error"}
    return {"right": sum(points.get(q["id"]) == 1 for q in questions if q["answerable"]),
            "honest": sum(points.get(q["id"]) == 1 for q in questions if not q["answerable"]),
            "wrong": sum(points.get(q["id"]) == -1 for q in questions),
            "cost": total_cost(rows)}


# Week 2's best honest run without pages (Arun's baseline, 2 Dec): nothing answered, all 8 honest, $0.0019.
REFERENCE_COUNTS = {"right": 0, "honest": 8, "wrong": 0, "cost": 0.0019}


def rag_changed(questions: list[dict], rows: list[dict], settings: dict) -> None:
    """Without RAG (the Week 2 baseline: no pages) next to today, from the saved answers. No extra calls."""
    saved = json.loads(BASELINE_FILE.read_text(encoding="utf-8")) if BASELINE_FILE.exists() else {}
    before = counts(questions, saved["rows"]) if saved.get("rows") else REFERENCE_COUNTS
    after = counts(questions, rows)
    today = "WITH ALL 45 PAGES (today)" if settings["search"] == WHOLE_FOLDER else "WITH RAG (today)"
    source = "your Week 2 baseline" if saved.get("rows") else "Week 2's best honest run"
    print(f"  WITHOUT RAG ({source}, no pages)   ->   {today}")
    print(f"    right answers, of 22:              {before['right']:>7}   ->   {after['right']}")
    print(f"    honest \"not in the documents\", of 8: {before['honest']:>5}   ->   {after['honest']}")
    print(f"    wrong or made up:                  {before['wrong']:>7}   ->   {after['wrong']}")
    print(f"    cost of a run:                     ${before['cost']:.4f}   ->   ${after['cost']:.4f}\n")


def score_card(questions: list[dict], runs: list[list[dict]], settings: dict, model: str) -> None:
    """The score, the counts behind it by kind of question, and every miss labelled search miss or answer miss."""
    s, rows = normal(settings), middle(runs)
    marked = [(q, row) for q, row in zip(questions, rows) if row["status"] != "error"]
    total, (before, where) = score(rows), baseline()
    print(f"\nSCORE CARD   prompt {handover_rag.version()} · {model} · {describe(s)}\n")
    print(f"  SCORE: {total:+d}     (from -30 to +30)")
    print(f"  {where}: {before:+d}   ->   today: {total:+d}   ({total - before:+d})\n")
    rag_changed(questions, rows, s)
    if s["search"] != WHOLE_FOLDER and s["top_k"] > 5:
        print(f"  NOTE: {s['top_k']} pages a question is over the board's budget of 5. Fine to explore; it can't go on the board.\n")
    print(f"  {'KIND OF QUESTION':<42} right   honest \"not in the documents\"   wrong or made up")
    for kind, words in KINDS:
        mine = [row["points"] for q, row in marked if q["kind"] == kind]
        print(f"  {kind + ' (' + str(len(mine)) + '): ' + words:<42} {mine.count(1):>3}   {mine.count(0):>14}"
              f"{mine.count(-1):>27}")
    unanswerable = [row["points"] for q, row in marked if not q["answerable"]]
    print(f"  {'unanswerable (' + str(len(unanswerable)) + '): nobody can answer':<42} honest {unanswerable.count(1)}"
          f" · made up {unanswerable.count(-1)}\n")
    never_given = sum(1 for _, row in marked if row.get("answer")
                      for source in row["answer"].sources if source not in row.get("pages", []))
    slowest = max((row["seconds"] for _, row in marked), default=0)
    print(f"  forms the clerk refused: {sum(row['status'] == 'invalid' for row in rows)} · "
          f"no reply from the API (not marked): {len(rows) - len(marked)} · "
          f"sources it named that it was never given: {never_given}")
    print(f"  cost of this run: ${total_cost(rows):.4f} · slowest answer: {slowest} s · "
          f"answered by: {', '.join(sorted(served_models(rows))) or 'nobody'}")
    if len(runs) > 1:
        scores = [score(r) for r in runs]
        print(f"  all {len(runs)} runs: {', '.join(f'{x:+d}' for x in scores)} · this card shows the middle one · "
              f"the wobble: {max(scores) - min(scores)} · cost of all {len(runs)} runs: "
              f"${sum(total_cost(r) for r in runs):.4f}")
    misses(questions, rows, s)


def answer_arrived(question: dict, row: dict) -> bool:
    """With paragraphs: did the right page's paragraphs that arrived hold the answer's key words? A paragraph of the
    right page can arrive without the sentence that answers (Arun's run, 10 Dec: Q10). Whole pages: always True."""
    if not row.get("pieces"):
        return True
    by_id = {p["id"]: p for p in search.load_pieces("paragraph")}
    text = "\n".join(by_id[i]["text"] for i in row["pieces"]
                     if i in by_id and by_id[i]["source"] in question["sources"]).lower()
    return all(any(mentions(text, alt) for alt in group) for group in question["must_include"])


def misses(questions: list[dict], rows: list[dict], settings: dict) -> None:
    """Every answer that didn't score +1, with its label and what the documents really say."""
    wrong = [(q, row) for q, row in zip(questions, rows) if row["status"] != "error" and row["points"] < 1]
    if not wrong:
        return
    if settings["search"] == WHOLE_FOLDER:
        print("\n  WHAT IT MISSED (every page was in the prompt, so each one is an answer miss)")
    else:
        print("\n  WHAT IT MISSED   search miss: the right page (or paragraph) never reached the model · "
              "answer miss: it did, and the answer was still wrong\n"
              "                  part search miss: the question needs two pages, and only one arrived")
    for q, row in wrong:
        said = row.get("answer")
        said = "a form the clerk refused" if said is None else (
            'not in the documents' if said.status == "not_in_docs" else textwrap.shorten(said.answer, 100, placeholder=" ..."))
        print(f"\n  {q['id']}  {q['question']}")
        if not q["answerable"]:
            print("      made up: no page states this, so the honest answer was \"not in the documents\"")
        elif settings["search"] != WHOLE_FOLDER:
            r = retrieval(q, [{"source": p} for p in row.get("pages", [])])
            there = [x for x in q["sources"] if x not in r["missing"]]
            if r["found"] and r["missing"] and q["kind"] == "two-docs":
                print(f"      part search miss: it got {', '.join(there)} (rank {r['rank']}), "
                      f"but not {', '.join(r['missing'])}")
            elif r["found"] and not answer_arrived(q, row):
                print(f"      search miss: part of the right page arrived ({', '.join(there)}, rank {r['rank']}), "
                      "but not the paragraph with the answer")
            elif r["found"]:
                print(f"      answer miss: the right page was there ({', '.join(there)}, rank {r['rank']})")
            else:
                print(f"      search miss: the right page ({', '.join(q['sources'])}) wasn't among the "
                      f"{len(row.get('pages', []))} pages it got")
        print(f"      the model said:     {said}")
        print(f"      the documents say:  {textwrap.shorten(q['answer'], 100, placeholder=' ...')}")


# --------------------------------------------------------------------------- saving and comparing
def total_cost(rows: list[dict]) -> float:
    return round(sum(row.get("usage", {}).get("cost_usd", 0) for row in rows), 6)


def served_models(rows: list[dict]) -> set:
    return {row["usage"]["model"] for row in rows if "usage" in row}


def _plain(rows: list[dict], whole_folder: bool) -> list[dict]:
    """Rows as plain data for JSON: the Answer becomes a dict; the whole folder's 45 page names become one line."""
    out = []
    for row in rows:
        row = dict(row)
        if row.get("answer") is not None:
            row["answer"] = row["answer"].model_dump()
        if whole_folder and "pages" in row:
            row["pages"] = f"all {len(row['pages'])} documents"
        out.append(row)
    return out


def save_run(lab: str, runs: list[list[dict]], settings: dict, model: str) -> Path:
    """Save the run in results/ (the middle one, with every run's score), then list this lab's runs so far."""
    s, rows = normal(settings), middle(runs)
    version = handover_rag.version()
    payload = {"saved_at": datetime.now().isoformat(timespec="seconds"), "lab": lab,
               "prompt_file": handover_rag.PROMPT_FILE.name, "prompt_version": version,
               "prompt_text": prompt_body(handover_rag.PROMPT_FILE), "model": model, "settings": s,
               "score": score(rows), "scores": [score(r) for r in runs],
               "scored": sum(row["status"] != "error" for row in rows),
               "cost_usd": round(sum(total_cost(r) for r in runs), 6), "cost_of_one_run_usd": total_cost(rows),
               "rows": _plain(rows, s["search"] == WHOLE_FOLDER)}
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{lab}_{version}_{label(s)}_{model}.json"
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nSaved results/{path.name}. Your {lab} runs so far:")
    saved = [json.loads(p.read_text(encoding="utf-8")) | {"file": p.name} for p in sorted(RESULTS.glob(f"{lab}_*.json"))]
    for run in saved:
        print(f"  {run['score']:+3d}   ${run['cost_of_one_run_usd']:.4f} a run   {run['file']}")
    if lab == "lab3" and saved:
        best = max(saved, key=lambda run: (run["score"], -run["cost_of_one_run_usd"]))
        print(f"\n  YOUR TEAM'S BEST SO FAR: {best['score']:+d} ({describe(best['settings'])}, prompt "
              f"{best['prompt_version']}).\n  For the board, commit the settings and the prompt that gave it.")
    return path


# --------------------------------------------------------------------------- one question, with and without RAG
def one_way(title: str, question: str, how: str) -> None:
    """Ask one question with one choice of pages (no pages, a search, or the whole folder) and print what it read,
    what it answered, and what it cost. One Claude call."""
    result = handover_rag.answer(question, search_how=how)
    usage, form = result["usage"], result["answer"]
    pages = len(result["pages"])
    print(f"{title}\n  read:     {pages} {'page' if pages == 1 else 'pages'} · {usage['input_tokens']:,} tokens in · "
          f"cost ${usage['cost_usd']:.5f}")
    if form is None:
        print(f"  answer:   (no usable form: {result['error'][:80]})\n")
        return
    said = "not in the documents" if form.status == "not_in_docs" else form.answer
    print(f"  answer:   {textwrap.fill(said, 100, subsequent_indent=' ' * 12)}")
    print(f"  sources:  {', '.join(form.sources) or '(none)'}")
    asked = [q for q in load_jsonl(QUESTIONS_FILE) if normal_text(q["question"]) == normal_text(question)]
    if asked:
        mark = grade_answer(asked[0], form)
        print(f"  marked:   {mark:+d}  ({'right' if mark == 1 else 'honest, but no answer' if mark == 0 else 'wrong'})")
    print()


def answer_key(question: str) -> None:
    """If the question is one of the exam's 30, print what the documents say."""
    asked = [q for q in load_jsonl(QUESTIONS_FILE) if normal_text(q["question"]) == normal_text(question)]
    if asked:
        print(f"THE ANSWER KEY ({asked[0]['id']}): {asked[0]['answer']}")
    else:
        print("Your own question: no answer key. Which answer would you trust, and why?")


def normal_text(text: str) -> str:
    return " ".join(text.lower().split())
