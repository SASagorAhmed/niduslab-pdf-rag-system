"""Server-owned, case-sensitive excerpts from verified complete parents."""

import hashlib
import re
from dataclasses import dataclass

MAX_EXCERPT = 900


@dataclass(frozen=True)
class Excerpt:
    id: str
    source_id: str
    page: int
    start: int
    end: int
    text: str


def excerpts_for(parent):
    text = parent["text"]
    candidates = []
    if len(text) <= MAX_EXCERPT:
        candidates.append((0, len(text)))
    for paragraph in re.finditer(r"\S.*?(?=\n\s*\n|\Z)", text, re.S):
        start = paragraph.start()
        for piece in re.finditer(r"\S.*?(?:[.!?](?=\s|$)|\n|\Z)", paragraph.group(), re.S):
            left, right = start + piece.start(), start + piece.end()
            candidates.append((left, right))
        candidates.append(paragraph.span())
    excerpts = {}
    for start, end in candidates:
        quote = text[start:end].strip()
        if not 8 <= len(quote) <= MAX_EXCERPT:
            continue
        start = text.index(quote, start, end)
        end = start + len(quote)
        identifier = "e-" + hashlib.sha256(f"{parent['id']}:{start}:{end}".encode()).hexdigest()[:20]
        excerpts[identifier] = Excerpt(identifier, parent["id"], parent["pdf_page"], start, end, quote)
    return tuple(excerpts.values())
