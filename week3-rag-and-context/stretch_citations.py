"""Stretch (for coders): the API's own citations. Which sentence of which page did the answer come from?

The labs ask the model to fill in a form, with a sources box it fills in itself: the pages it SAYS it used.
The API can do better: send the pages as search_result blocks with citations on, and every part of the answer
comes back with the exact text it quoted (cited_text) and its page (source). The catch: citations and a form
can't be combined (a 400 error), which is why the exam keeps the form. app.py uses this.

Run it:   uv run stretch_citations.py
          uv run stretch_citations.py "When are production deploys not allowed?"
About a tenth of a cent. The quoted text isn't billed as output tokens.
"""
import sys

import handover_rag

QUESTION = sys.argv[1] if len(sys.argv) > 1 else "How often does payments-sync run?"

reply = handover_rag.answer_with_citations(QUESTION, "keyword", 5)
print(f"QUESTION: {QUESTION}\nPAGES GIVEN: {', '.join(p['source'] for p in reply['pages'])}\n")
for text, cited in reply["parts"]:
    print(text.strip() or "(blank)")
    for source, quoted in cited:
        print(f'    quoted from {source}: "{" ".join(quoted.split())[:160]}"')
print(f"\ncost: ${reply['usage']['cost_usd']:.6f}")
print("Compare: did it quote the page with the later date? Does every sentence of the answer have a quote?")
