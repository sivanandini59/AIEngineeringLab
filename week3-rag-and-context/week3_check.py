"""Week 3 setup check: run it at home before Saturday.   uv run week3_check.py

It checks your Python, this week's packages, your .env with BOTH keys (without ever printing them), the project
folder and your team's git remotes. Then it tests each key with a call that costs nothing: a free token count for
Claude, and one tiny embedding and one tiny rerank for Voyage AI (inside the free tokens).
"""
import importlib
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
problems = []


def check(ok: bool, good: str, bad: str) -> None:
    print(("  OK    " if ok else "  FIX   ") + (good if ok else bad))
    if not ok:
        problems.append(bad)


print("Week 3 setup check\n")
check(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", "Python 3.11 or newer is needed: run it with uv run")

for package in ("anthropic", "pydantic", "httpx", "chromadb", "bm25s", "pytest", "ipykernel", "dotenv"):
    try:
        importlib.import_module(package)
        check(True, f"package {package}", "")
    except ImportError:
        check(False, "", f"package {package} is missing: run this file with `uv run week3_check.py`, not `python`")
check(importlib.util.find_spec("gradio") is not None, "package gradio (for the homework web page)",
      "package gradio is missing: run this file with `uv run week3_check.py`, not `python`")

env = HERE / ".env"
lines = env.read_text(encoding="utf-8").splitlines() if env.exists() else []
has_claude = any(line.startswith("ANTHROPIC_API_KEY=sk-ant-") and "REPLACE_ME" not in line for line in lines)
has_voyage = any(line.startswith("VOYAGE_API_KEY=") and len(line.strip()) > 20 and "REPLACE_ME" not in line
                 for line in lines)
check(has_claude, ".env has your Claude key (not shown)",
      ".env is missing or has no Claude key: copy it from your Week 2 folder (the setup page, step 2, "
      "shows the command for the team repo's owner and for teammates)")
check(has_voyage, ".env has your Voyage AI key (not shown)",
      ".env has no Voyage AI key yet: add the line VOYAGE_API_KEY=... from Thursday's private message")

check((HERE.parent / "handover" / "questions.jsonl").exists(), "the project folder handover/ is here",
      "handover/ is missing next to this folder: run git pull --no-rebase --no-edit upstream main")

try:
    remotes = subprocess.run(["git", "remote", "-v"], cwd=HERE, capture_output=True, text=True, timeout=20).stdout
except (OSError, subprocess.SubprocessError):
    remotes = ""
check("origin" in remotes, "git: origin is your team's repo", "git: no origin remote. Is this folder a clone of "
      "your team's repo? (Bridge 2, step 7)")
check("arunmariappan/AIEngineeringLab" in remotes, "git: upstream is the course repo",
      "git: no upstream remote. Add it: git remote add upstream https://github.com/arunmariappan/AIEngineeringLab.git")

if has_claude:
    try:
        from common import MODEL, client
        count = client.messages.count_tokens(model=MODEL, messages=[{"role": "user", "content": "Ready for Week 3?"}])
        check(count.input_tokens > 0, f"your Claude key works ({MODEL} counted {count.input_tokens} tokens, free)", "")
    except Exception as err:                       # show the kind of error, never the key
        check(False, "", f"the Claude key didn't work: {type(err).__name__}. Check .env, or post this line in the group")

if has_voyage:
    try:
        import search
        vector = search.embed(["Ready for Week 3?"], "query")[0]
        best = search.rerank("Which port?", ["reports-service listens on 8443.", "Tea costs 15 rupees."], 1)
        check(len(vector) > 0 and len(best) == 1,
              f"your Voyage AI key works (an embedding of {len(vector)} numbers, and the reranker; free tokens)", "")
    except SystemExit as stop:                     # search.py's plain STOP message, never the key
        check(False, "", "the Voyage AI key didn't work:" + str(stop).split("\n")[1].replace("STOP:", ""))

try:
    import chromadb
    chromadb.EphemeralClient().get_or_create_collection("check", embedding_function=None)
    check(True, f"the search database (Chroma {chromadb.__version__}) starts", "")
except Exception as err:
    check(False, "", f"the search database (Chroma) didn't start: {type(err).__name__}. Post this line in the group")

print()
if problems:
    print(f"{len(problems)} thing(s) to fix. Fix them, run this again, and post the result in the group if you're stuck.")
    sys.exit(1)
print("Ready for Saturday.")
