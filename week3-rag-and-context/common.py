"""ENGINE ROOM: helpers every Week 3 lab shares. You don't need to open this file.

You met all three in Weeks 1 and 2; here they live in one place.

text_of(message)            the answer's text blocks, picked by type (the first block may be thinking)  Week 1, Lab 1
load_prompt(file, **values) a versioned prompt file, '#' header lines dropped, {placeholders} filled    Week 1, Lab 3
usage_of(message, model)    the receipt: tokens in, tokens out (thinking included) and the cost in USD  Week 1, Lab 2

It also turns setup problems (no key, a wrong key, no network) into a short STOP message, for both keys:
your Claude key (ANTHROPIC_API_KEY) and, new this week, your Voyage AI key (VOYAGE_API_KEY) for search by meaning.
"""
import os
import sys
from pathlib import Path

from anthropic import Anthropic, APIConnectionError, AuthenticationError
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")   # a terminal that can't show a character prints "?" instead of crashing

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")
client = Anthropic(max_retries=5)    # reads ANTHROPIC_API_KEY from .env; waits and retries if the API is busy (429)

MODEL = "claude-haiku-5-5"

# USD per million tokens. Verify before quoting: platform.claude.com/docs/en/about-claude/pricing (checked 5 Dec 2026).
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
}
LONG_PROMPT_THRESHOLD = 100_000      # Haiku 5.5: past 100K input tokens every rate is x5 (Week 1's cliff)


def text_of(message) -> str:
    """Pick text blocks by type - the first block may be a `thinking` block."""
    return "".join(block.text for block in message.content if block.type == "text")


def prompt_body(path: Path) -> str:
    """A prompt file without its '#' header lines: the part the model reads."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return "\n".join(line for line in lines if not line.startswith("#")).strip()


def load_prompt(path: Path, **values: str) -> str:
    """Load a versioned prompt file, drop '#' header lines, fill {placeholders} (not str.format: braces are safe)."""
    body = prompt_body(path)
    for key, value in values.items():
        body = body.replace("{" + key + "}", value)
    return body


def prompt_version(path: Path) -> str:
    """The `# version:` line from a prompt file's header, e.g. "v1"."""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("# version:"):
            return line.split(":", 1)[1].strip()
    return "unversioned"


def usage_of(message, model: str) -> dict:
    """The receipt for one call, with the model that actually answered (it should be the one you asked for)."""
    usage = message.usage
    details = usage.output_tokens_details
    thinking = details.thinking_tokens if details else 0
    rate = PRICES[model]
    times = 5 if model == "claude-haiku-5-5" and usage.input_tokens > LONG_PROMPT_THRESHOLD else 1
    cost = (usage.input_tokens * rate["input"] + usage.output_tokens * rate["output"]) * times / 1_000_000
    return {"model": message.model, "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
            "thinking_tokens": thinking, "cost_usd": round(cost, 6)}


# --------------------------------------------------------------------------- setup problems, in plain words
NO_KEY = r"""
STOP: your Claude key isn't in this folder yet.
  1. Copy the file called .env from your Week 2 folder into this one.
     If this is your own course folder (the team repo's owner):
       Windows:  copy ..\week2-structure-and-measure\.env .env
       macOS:    cp ../week2-structure-and-measure/.env .env
     If you cloned the team repo, your .env is in your own course folder, next to it:
       Windows:  copy ..\..\AIEngineeringLab\week2-structure-and-measure\.env .env
       macOS:    cp ../../AIEngineeringLab/week2-structure-and-measure/.env .env
  2. Add your Voyage AI key to it as a second line (setup page, step 3).
  3. Check it:   uv run week3_check.py"""

BAD_KEY = """
STOP: the API didn't accept the Claude key in .env.
  Copy .env again from your Week 2 folder, add the Voyage line again, then check it:   uv run week3_check.py"""

NO_NETWORK = """
STOP: the API couldn't be reached.
  Check your internet. On a work laptop, try your phone's hotspot. Then:   uv run week3_check.py
  Still stuck? Post this line in the group:"""

KEYWORD_INSTEAD = '  Or use SEARCH = "keyword" for now: it needs no Voyage key.'

VOYAGE_NO_KEY = """
STOP: search by meaning needs your Voyage AI key, and it isn't in .env yet.
  Add it to .env as one more line (it came by private message on Thursday):
       VOYAGE_API_KEY=pa-...your key...
  Then check it:   uv run week3_check.py
""" + KEYWORD_INSTEAD

VOYAGE_BAD_KEY = """
STOP: Voyage AI didn't accept the key in .env (the VOYAGE_API_KEY line).
  Copy it again from the private message: the whole key, no spaces or quotes. Then:   uv run week3_check.py
""" + KEYWORD_INSTEAD

VOYAGE_BUSY = """
STOP: Voyage AI says too many requests, and waiting didn't help.
  Wait one minute and run it again. If the whole room sees this, tell Arun.
""" + KEYWORD_INSTEAD

VOYAGE_NO_NETWORK = """
STOP: Voyage AI couldn't be reached.
  Check your internet. On a work laptop, try your phone's hotspot. Then:   uv run week3_check.py
""" + KEYWORD_INSTEAD

CHROMA_BROKEN = """
STOP: the search database in the chroma/ folder couldn't be opened.
  Delete the chroma/ folder (it's yours, and nothing in it is lost) and run again: it rebuilds itself.
  Is another lab still running in a second terminal? Close it first."""


def plain_error(kind, error, trace) -> None:
    """Python calls this when a program stops on an error. Any other error is shown in full, as usual."""
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if issubclass(kind, TypeError) and not key and "authentication" in str(error):
        print(NO_KEY, file=sys.stderr)
    elif issubclass(kind, AuthenticationError):
        print(NO_KEY if "REPLACE_ME" in key else BAD_KEY, file=sys.stderr)    # .env.example, copied but not filled in
    elif issubclass(kind, APIConnectionError):
        print(NO_NETWORK, error.__cause__ or error, file=sys.stderr)          # the cause never contains the key
    else:
        sys.__excepthook__(kind, error, trace)


sys.excepthook = plain_error
