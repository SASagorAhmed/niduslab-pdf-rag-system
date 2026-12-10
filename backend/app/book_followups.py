"""Optional presentation derived only from the sources used in a verified answer."""
import re

from app.answer_generator import normalize
from app.query_understanding import DEFINITION, HEADING

MAX_TOPICS = 3


def words(text):
    return set(re.findall(r"[^\W_]+", text.casefold()))


def book_followups(question, result, references, parents, sources):
    if result.status != "answered" or not references:
        return {}
    indices = {(s.section, s.page, s.type, s.label): i for i, s in enumerate(sources)}
    query_words = words(question)
    answer_words = words(result.answer)
    topics = {}
    for ref in references:
        parent = parents[ref.source_id]
        source_index = indices[(ref.section, ref.page, ref.type, ref.label)]
        text = parent["text"]
        for match in (*DEFINITION.finditer(text), *HEADING.finditer(text)):
            title = match[1].strip()
            if not 3 <= len(title) <= 60:
                continue
            # Keep only terms appearing in the verified supporting passages
            # or discussed by the answer from this cited parent.
            key = title.casefold()
            if not (words(title) & query_words or words(title) <= answer_words) and key not in " ".join(ref.supporting_quotes).casefold():
                continue
            if match.re is HEADING and not re.match(r"\s+\S", text[match.end() - 1:]):
                continue
            score = len(words(title) & query_words)
            topics.setdefault(key, (score, title, source_index))
    ranked = sorted(topics.values(), key=lambda item: -item[0])[:MAX_TOPICS]
    suggestions = []
    for _, title, index in ranked:
        if words(title) <= query_words:
            continue
        suggestions.append({"question": f"How does the book explain {title}?", "source_index": index})
    passages = list(dict.fromkeys(normalize(quote) for ref in references for quote in ref.supporting_quotes))
    source_indices = {ref.source_id: indices[(ref.section, ref.page, ref.type, ref.label)] for ref in references}
    natural_suggestions = []
    for item in getattr(result, "suggested_questions", ()) or ():
        if not isinstance(item, dict):
            continue
        q_text = item.get("question")
        sid = item.get("source_id")
        if isinstance(q_text, str) and sid in source_indices:
            natural_suggestions.append({"question": q_text, "source_index": source_indices[sid]})
    if natural_suggestions:
        final_suggestions = natural_suggestions[:MAX_TOPICS]
    else:
        if len(ranked) >= 2:
            (_, first, index), (_, second, other_index) = ranked[:2]
            # Only suggest a comparison when a cited passage explicitly relates both terms.
            if index == other_index and any(
                first.casefold() in quote.casefold() and second.casefold() in quote.casefold()
                and re.search(r"\b(?:unlike|whereas|in contrast|compared with|versus)\b", quote, re.I)
                for quote in passages
            ) and not (words(first) | words(second)) <= query_words:
                suggestions.insert(0, {"question": f"How does the book compare {first} and {second}?",
                                       "source_index": index})
        final_suggestions = suggestions[:MAX_TOPICS]
    return {
        "book_passages": [] if result.calculation else passages,
        "related_topics": [{"title": title, "source_index": i} for _, title, i in ranked],
        "suggested_questions": final_suggestions,
    }
