"""Printable exports of stored conversation content and source metadata."""

import re
from html import escape
from io import BytesIO

import pymupdf


STYLES = """
body { font-family: sans-serif; color: #203127; font-size: 10.5pt; line-height: 1.45; }
h1 { font-size: 23pt; margin: 0 0 8pt; color: #233e2d; }
h2 { font-size: 14pt; margin: 20pt 0 6pt; color: #233e2d; }
h3 { font-size: 11pt; margin: 10pt 0 4pt; }
p { margin: 0 0 7pt; }
.date { color: #4b6152; border-bottom: 1pt solid #c9d5cd; padding-bottom: 8pt; }
.content { white-space: pre-wrap; }
.reference { padding-left: 8pt; border-left: 2pt solid #c9d5cd; }
.timing { color: #4b6152; font-size: 9.5pt; padding-left: 8pt; border-left: 2pt solid #d9824f; }
"""


def format_duration_ms(ms):
    if ms < 1000:
        return f"{round(ms)} ms"
    return f"{ms / 1000:.2f} s"


def timing_markup(trace):
    if not isinstance(trace, dict) or not isinstance(trace.get("total_ms"), (int, float)):
        return []
    total = format_duration_ms(trace["total_ms"])
    steps = trace.get("steps") or []
    parts = [f"Total: {total}" + (" (cached)" if trace.get("cached") else "")]
    step_items = [
        f"{step['label']}: {format_duration_ms(step['ms'])}"
        for step in steps
        if isinstance(step, dict) and isinstance(step.get("label"), str) and isinstance(step.get("ms"), (int, float))
    ]
    if step_items:
        parts.append(" | ".join(step_items))
    return ["<h3>Response timing</h3>", paragraph("\n".join(parts), "timing")]


def printable(value, limit=28):
    # MuPDF's HTML layout otherwise lets long tokens run off the page.
    wrapped = re.sub(rf"\S{{{limit}}}(?=\S)", lambda match: match[0] + "\u200b", value)
    return escape(wrapped).replace("\n", "<br>")


def paragraph(value, style="content"):
    # Explicit line breaks preserve paragraphs and worked-calculation steps.
    return f'<p class="{style}">{printable(value)}</p>'


def answer_markup(answer):
    parts = []
    if answer.get("conversational_reply"):
        parts.append(paragraph(answer["conversational_reply"]))
    if answer.get("book_passages"):
        parts.append("<h3>Book Answer</h3>")
        parts.extend(paragraph(passage) for passage in answer["book_passages"])
    parts.extend(("<h3>NidusLab Explanation</h3>", paragraph(answer["answer"])))
    if answer["sources"]:
        parts.append("<h3>Verified PDF references</h3>")
    evidence = answer.get("evidence", [])
    for index, source in enumerate(answer["sources"]):
        label = f" | {source['label']}" if source["label"] else ""
        parts.append(paragraph(f"{source['section']} | PDF page {source['page']} | {source['type']}{label}", "reference"))
        if index < len(evidence):
            parts.extend(paragraph(quote, "reference") for quote in evidence[index])
    if answer.get("figures"):
        parts.append("<h3>Figure metadata</h3>")
    for figure in answer.get("figures", []):
        parts.append(paragraph(
            f"Figure {figure['figure_number']} | PDF page {figure['pdf_page']}\n"
            f"{figure['caption']}\n{figure['asset_reference']}", "reference",
        ))
    parts.extend(timing_markup(answer.get("pipeline_trace")))
    return parts


def conversation_pdf(chat):
    created = chat["created_at"].split("+", 1)[0].replace("T", " ").split(".", 1)[0]
    parts = [f"<h1>{printable(chat['title'], 16)}</h1>", paragraph(f"Conversation created {created} UTC", "date")]
    if not chat["turns"]:
        parts.append(paragraph("No messages in this conversation."))
    for index, turn in enumerate(chat["turns"], 1):
        parts.extend((f"<h2>Question {index}</h2>", paragraph(turn["question"])))
        if turn.get("answer") is not None:
            parts.extend(answer_markup(turn["answer"]))
        else:
            parts.append(paragraph("No answer was saved."))

    page = pymupdf.paper_rect("a4")
    content = pymupdf.Rect(48, 45, page.width - 48, page.height - 45)
    output = BytesIO()
    writer = pymupdf.DocumentWriter(output)
    try:
        story = pymupdf.Story(html="".join(parts), user_css=STYLES)
        story.write(writer, lambda *_: (page, content, None))
    finally:
        writer.close()
    return output.getvalue()
