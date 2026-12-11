"""The official board's run. Arun runs it on your team's repo on Saturday evening; you can run it too.

It reads the settings in lab3_beat_your_number.py and the prompt in prompts/, exactly as your team committed
them, sits the exam 3 times and prints the middle score and the cost of one run. It saves nothing.

Run it:   uv run official_run.py          (about 1 minute, about 2 cents)

The board's rules: at most 5 pages a question; the middle of 3 runs counts; on a tie, the cheaper run ranks higher.
"""
import ast
import json
from pathlib import Path

import evalkit
import handover_rag

LAB3 = Path(__file__).resolve().parent / "lab3_beat_your_number.py"
NAMES = {"MODEL": "model", "SEARCH": "search", "TOP_K": "top_k", "PIECES": "pieces", "RERANK": "rerank"}


def committed_settings() -> dict:
    """The settings lines of lab3_beat_your_number.py, read without running the file."""
    found = {}
    for node in ast.parse(LAB3.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and getattr(node.targets[0], "id", "") in NAMES:
            found[NAMES[node.targets[0].id]] = ast.literal_eval(node.value)
    return found


settings = committed_settings()
model = settings.pop("model", "claude-haiku-5-5")
if settings.get("top_k", 5) > 5:
    raise SystemExit(f"Not on the board: TOP_K is {settings['top_k']}, and the board's budget is 5 pages a question.")

questions = evalkit.load_jsonl(evalkit.QUESTIONS_FILE)
runs = evalkit.run_exam(questions, model, settings, runs=3, guard=False)
scores = [evalkit.score(rows) for rows in runs]
middle = evalkit.middle(runs)
print(f"\nOFFICIAL RUN   {evalkit.describe(settings)} · prompt {handover_rag.version()} · {model}")
print(f"  3 runs: {', '.join(f'{s:+d}' for s in scores)}   ->   the board's score: {evalkit.score(middle):+d}")
print(f"  cost of one run: ${evalkit.total_cost(middle):.4f} · forms the clerk refused: "
      f"{sum(row['status'] == 'invalid' for row in middle)} · no reply (not marked): "
      f"{sum(row['status'] == 'error' for row in middle)}")
print("BOARD " + json.dumps({"score": evalkit.score(middle), "scores": scores, "cost_usd": evalkit.total_cost(middle),
                             "settings": evalkit.normal(settings), "prompt_version": handover_rag.version(),
                             "model": model}))
