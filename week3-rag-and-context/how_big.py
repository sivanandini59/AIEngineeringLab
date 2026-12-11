"""EXTEND (Lab 1): how big can BillBandi's folder grow before "the whole folder" stops working?
Run it:   uv run how_big.py

Three FREE token counts (count_tokens writes no answer, so nothing is billed), then arithmetic: the whole folder
against search's 5 pages, at today's size and bigger. No model call, no cost.
"""
import handover_rag
from common import LONG_PROMPT_THRESHOLD, MODEL, PRICES, client, load_prompt

TIMES = 20              # CHANGE ME: imagine BillBandi's documents 20 times bigger (try 10, then 200)
QUESTION = "How often does payments-sync run?"
WINDOW = 1_000_000      # Haiku 5.5's context window: the most it can read in one call
WRITES = 150            # about how many tokens one answer takes to write, thinking included (your Lab 1 run shows yours)
A_MONTH = 1_000 * 30    # an on-call assistant asked 1,000 questions a day


def tokens_in(pages: list[dict]) -> int:
    """A free count of the tokens the model would read for QUESTION with these pages."""
    prompt = load_prompt(handover_rag.PROMPT_FILE, pages=handover_rag.as_text(pages), question=QUESTION)
    return client.messages.count_tokens(model=MODEL, messages=[{"role": "user", "content": prompt}]).input_tokens


def cost(tokens: int) -> float:
    """USD for one question: tokens in plus the answer written, every rate x5 past the 100K cliff (Week 1)."""
    rate, times = PRICES[MODEL], 5 if tokens > LONG_PROMPT_THRESHOLD else 1
    return (tokens * rate["input"] + WRITES * rate["output"]) * times / 1_000_000


# %% 1 · COUNT one question three ways (free)
alone = tokens_in([])
five = tokens_in(handover_rag.pages_for(QUESTION, "keyword", 5))
folder = tokens_in(handover_rag.pages_for(QUESTION, handover_rag.WHOLE_FOLDER))
print(f"ONE QUESTION: HOW MANY TOKENS THE MODEL READS        (counted free by the API)\n")
print(f"  the instructions and the question alone:   {alone:>9,}")
print(f"  ... with search's 5 pages:                 {five:>9,}")
print(f"  ... with the whole folder (45 documents):  {folder:>9,}\n")

# %% 2 · GROW the folder: the same arithmetic at TIMES its size
print(f"IF BILLBANDI'S FOLDER WERE BIGGER            tokens in    a question    a month (1,000 questions a day)")
for size in sorted({1, 10, TIMES, 200}):
    big = alone + (folder - alone) * size
    if big > WINDOW:
        verdict = "doesn't fit: over the model's 1M-token window"
    else:
        cliff = "   past the 100K cliff: every rate x5" if big > LONG_PROMPT_THRESHOLD else ""
        verdict = f"${cost(big):.4f}      ${cost(big) * A_MONTH:,.0f}{cliff}"
    print(f"  whole folder x{size:<4}{'(TIMES)' if size == TIMES else '':<10}  {big:>12,}    {verdict}")
print(f"  search, 5 pages, at any size        {five:>12,}    ${cost(five):.4f}      ${cost(five) * A_MONTH:,.0f}")
print("\nSearch sends 5 pages whatever the folder's size. That's why teams search: to stay cheap and inside the window.")
