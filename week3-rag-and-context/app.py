"""The project's front door: a web page for the handover assistant, on YOUR laptop. Homework, not a lab.

Run it:   uv run app.py          then open http://127.0.0.1:7860 in your browser. Ctrl+C in the terminal stops it.

You type a question; it searches BillBandi's documents, answers from the 5 pages it found, and shows under the
answer the exact sentences it quoted and which page each came from (the API's citations).

Two rules:
- It runs on this laptop only. Never add share=True: a public link would let anyone spend your keys.
- Scores come from the exam (the labs), never from this page. One good answer here proves nothing.
"""
import os

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")      # Gradio sends no usage statistics from your laptop
import gradio as gr  # noqa: E402

import handover_rag  # noqa: E402


def ask(question: str, how: str):
    """One question in; the answer with its quotes, and the pages it was given, out (both as Markdown)."""
    if not question.strip():
        return "Type a question first.", ""
    try:
        reply = handover_rag.answer_with_citations(question, how, 5)
    except SystemExit as stop:                    # a plain STOP message (no Voyage key, no network)
        return f"```\n{str(stop).strip()}\n```", ""
    except Exception as err:                      # show the kind of error, never a key
        return f"Something went wrong: {type(err).__name__}. Run `uv run week3_check.py` in the terminal.", ""
    answer, quotes = "", []
    for text, cited in reply["parts"]:
        answer += text
        for source, quoted in cited:
            quotes.append(f"> {' '.join(quoted.split())}\n>\n> — *{source}*")
    shown = answer.strip() + ("\n\n**What it quoted**\n\n" + "\n\n".join(quotes) if quotes else
                              "\n\n*(No quotes: this answer isn't backed by a sentence from the pages.)*")
    shown += f"\n\n<sub>cost: ${reply['usage']['cost_usd']:.5f}</sub>"
    pages = "\n".join(f"{p['rank']}. `{p['source']}` ({p['date'] or 'no date'})" for p in reply["pages"])
    return shown, pages


with gr.Blocks(title="BillBandi handover assistant") as demo:
    gr.Markdown("# BillBandi handover assistant\nAsk about BillBandi's systems. It answers only from the team's "
                "documents, and shows the sentences it quoted.")
    question = gr.Textbox(label="Your question", placeholder="Which port does reports-service listen on?")
    how = gr.Radio(["keyword", "meaning"], value="keyword", label="Search by")
    button = gr.Button("Ask", variant="primary")
    answer = gr.Markdown()
    with gr.Accordion("The 5 pages it was given", open=False):
        pages = gr.Markdown()
    button.click(ask, [question, how], [answer, pages])
    question.submit(ask, [question, how], [answer, pages])

if __name__ == "__main__":
    # This laptop only (127.0.0.1). Never share=True: a public link would let anyone spend your keys.
    demo.launch(quiet=True, inbrowser=True, prevent_thread_lock=True)
    print(f"The page is at {demo.local_url} (this laptop only; it should open in your browser). Ctrl+C here stops it.")
    demo.block_thread()
