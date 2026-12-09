"""Resolve intent against a bounded history and the active book catalog."""

import re
from dataclasses import dataclass

from app.query_understanding import TOPICS

WINDOW_SIZE = 5
INSUFFICIENT = "I couldn't find sufficient information about this topic in the provided book."

LABEL = re.compile(r"\b(?:figure|table) (?:[0-9]+|[A-Z])(?:\.[0-9]+){2}\b", re.I)
VISUAL_ONLY = re.compile(
    r"(?:(?:can|could|would|will) you\s+)?(?:please\s+)?"
    r"(?:show|display|open|find|give)\s+(?:(?:me|us)\s+)?"
    r"(?:(?:a|an|some|the|that|this|its)\s+)?(?P<kind>diagram|figure|plot|chart|graph|picture|table)"
    r"(?:s)?(?:\s+(?P<topic>.*))?", re.I,
)
DEPENDENT = re.compile(
    r"\b(?:that figure|this figure|that table|this table|that concept|this diagram|"
    r"the (?:first|second|third|fourth|last|previous|earlier) (?:one|figure|diagram|table))\b", re.I,
)
PRONOUN = re.compile(
    r"^(?:(?:how|why|when|where|what|which)\s+)?(?:is|are|was|does|do|can|could|would|will|did|has)\s+it\b"
    r"|^(?:please\s+)?(?:(?:can|could|would) you\s+)?(?:explain|describe|show|compare|tell me about)\s+(?:it|its)\b"
    r"|^what about (?:it|its)\b", re.I,
)
MORE = re.compile(r"(?:please\s+)?(?:explain (?:more|this|that)|tell me more|elaborate|go deeper|why|how)[?.! ]*", re.I)
REFERENCE = re.compile(r"\b(?:that|this|previous|earlier) (?:figure|diagram|table)\b", re.I)
ORDINAL = re.compile(r"\b(?:the )?(first|second|third|fourth|last) (one|figure|diagram|table)\b", re.I)
SHORT_TOPIC = re.compile(r"[\w -]{2,75}", re.UNICODE)
STOP_TOPICS = {"more", "this", "that", "it", "that one", "anything", "something", "any", "i don't know", "i do not know", "not sure"}
REFERENCE_WORDS = set("about according book could does explain figure from give graph how open plot shows show table tell that the this what which with would".split())
CLARIFICATIONS = {
    "figure": "Which topic or concept would you like a diagram for?",
    "table": "Which topic would you like a table for?",
    "reference": "Which figure, table, or topic are you referring to?",
    "abbreviation": "By ML, do you mean machine learning or machine language?",
}


@dataclass(frozen=True)
class ContextTurn:
    question: str
    sources: tuple[dict, ...] = ()
    clarification: str | None = None
    search_interpretation: str | None = None
    insufficient: bool = False
    assistant: str = ""


@dataclass(frozen=True)
class Interpretation:
    question: str
    clarification: str | None = None
    visual_id: str | None = None
    unresolved: bool = False


def visual_request(question):
    text = question.strip().rstrip("?.! ").removesuffix(" please")
    if text.lower() in {"diagram", "figure", "plot", "chart", "graph", "picture", "table"}:
        return ("table" if text.lower() == "table" else "figure"), ""
    match = VISUAL_ONLY.fullmatch(text)
    if not match:
        return None, None
    suffix = match["topic"] or ""
    kind = "table" if match["kind"].lower() == "table" else "figure"
    if LABEL.fullmatch(f"{match['kind']} {suffix}"):
        return kind, f"{match['kind']} {suffix}"
    if suffix and not re.match(r"^(?:for|of|about|on)\s", suffix, re.I):
        return None, None
    return kind, re.sub(r"^(?:for|of|about|on)\s+", "", suffix, flags=re.I)


def normalize_topic(topic):
    return " ".join(re.findall(r"[^\W_]+", topic.casefold()))


def catalog_visual(parents, kind, topic):
    label = LABEL.search(topic)
    wanted = normalize_topic(label[0] if label else topic)
    if not wanted:
        return None
    matches = []
    for identifier, record in parents.items():
        if record["content_type"] != kind:
            continue
        if label:
            match = record["label"].casefold() == label[0].casefold()
        else:
            fields = (record["section"], record["source"].get("caption", ""))
            match = any(f" {wanted} " in f" {normalize_topic(field)} " for field in fields)
        if match:
            matches.append(identifier)
    return matches[0] if len(matches) == 1 else None


def explicit_topic(question):
    match = TOPICS.fullmatch(question)
    if not match or DEPENDENT.search(match["body"]):
        return None
    return re.sub(r"\s+in more detail$", "", match["body"].strip("?.! "), flags=re.I)


def ambiguity(question, previous, kind):
    # A clarification turn gets one attempt. Another underspecified reply
    # ends that exchange without creating another pending prompt.
    if previous and previous.clarification:
        return Interpretation(question, unresolved=True)
    if previous and previous.insufficient and previous.question.casefold() == question.casefold():
        return Interpretation(question, unresolved=True)
    return Interpretation(question, clarification=kind)


def choose_cited_visual(question, expression, sources, generator):
    # A bare demonstrative has no cue. Only ask Gemini to choose when the user
    # supplied words that match metadata from at least one verified citation.
    hints = set(normalize_topic(question).split()) - REFERENCE_WORDS
    hints = {word for word in hints if len(word) >= 4}
    candidates = {}
    for source in sources:
        label = source["label"]
        identifier = catalog_visual(generator.retriever.parents, source["type"], label)
        if not identifier:
            continue
        record = generator.retriever.parents[identifier]
        vocabulary = set(normalize_topic(record["section"] + " " + record["source"]["caption"]).split())
        if hints & vocabulary:
            resolved = question[:expression.start()] + label + question[expression.end():]
            candidates[resolved] = source
    client = getattr(generator, "gemini", None)
    if not candidates or client is None:
        return None
    choice = client.choose_query(question, tuple(candidates)[:4])
    return candidates.get(choice) if choice in tuple(candidates)[:4] else None


def interpret(question, history, generator):
    history = tuple(history)[-(WINDOW_SIZE - 1):]
    previous = history[-1] if history else None
    last = previous
    parents = generator.retriever.parents
    kind, topic = visual_request(question)
    raw_topic = question.strip("?.! ")
    if last and last.clarification:
        if last.clarification == "abbreviation" and normalize_topic(raw_topic) in {"machine learning", "machine language"}:
            return Interpretation(f"What is {normalize_topic(raw_topic)}?")
        if last.clarification in {"figure", "table", "reference"}:
            if LABEL.fullmatch(raw_topic):
                topic, kind = raw_topic, raw_topic.split()[0].lower()
            elif not kind and SHORT_TOPIC.fullmatch(raw_topic) and raw_topic.casefold() not in STOP_TOPICS and not MORE.fullmatch(question) and not DEPENDENT.search(question):
                if explicit_topic(question) is None and not re.match(r"^(?:why|how|when|where|which|show|compare|give|what|explain|can|could|would)\b", raw_topic, re.I):
                    if last.clarification == "reference":
                        return Interpretation(f"Explain {raw_topic}.")
                    kind, topic = last.clarification, raw_topic
        if last.clarification == "abbreviation" and raw_topic.casefold() == "ml":
            return Interpretation(question, unresolved=True)

    label = LABEL.search(question)
    dependent = DEPENDENT.search(question) or PRONOUN.search(question) or MORE.fullmatch(question)
    if label and not kind and LABEL.fullmatch(raw_topic):
        kind, topic = raw_topic.split()[0].lower(), raw_topic

    if kind:
        if not topic and last and not last.insufficient and not last.clarification:
            previous_question = last.search_interpretation or last.question
            topic = explicit_topic(previous_question) or previous_question
            cited_visuals = [source["label"] for source in last.sources if source["type"] == kind]
            if len(cited_visuals) == 1:
                topic = cited_visuals[0]
            elif len(cited_visuals) > 1:
                return ambiguity(question, last, "reference")
        if not topic:
            return ambiguity(question, last, kind)
        identifier = catalog_visual(parents, kind, topic)
        search = f"Show the book's {kind} for {topic.rstrip('?.! ')}."
        return Interpretation(search, visual_id=identifier)

    # A fully named subject, including an explicit competing expansion,
    # remains independent unless the question actually contains a reference.
    if re.fullmatch(r"(?:(?:what is|explain|define)\s+)?ML[?. ]*", question, re.I):
        old = (last.search_interpretation or last.question) if last else ""
        if re.search(r"\bmachine language\b", old, re.I):
            return ambiguity(question, last, "abbreviation")
    if not dependent or label:
        return Interpretation(question)
    if re.search(r"\b(?:earlier|previous) (?:figure|table|diagram)\b", question, re.I):
        # Only an explicit look-back can cross a topic boundary.
        wanted = "table" if re.search(r"\btable\b", question, re.I) else "figure"
        last = next((turn for turn in reversed(history[:-1])
                     if any(source["type"] == wanted for source in turn.sources)), None)
    if not last or last.clarification or last.insufficient:
        return ambiguity(question, previous, "reference")

    ordinal = ORDINAL.search(question)
    visuals = [source for source in last.sources if source["type"] in {"figure", "table"}]
    expression = ordinal or REFERENCE.search(question)
    if expression:
        noun = ordinal[2].lower() if ordinal else expression[0].lower().split()[-1]
        if noun != "one":
            wanted = "table" if noun == "table" else "figure"
            visuals = [source for source in visuals if source["type"] == wanted]
        if ordinal:
            index = dict(first=0, second=1, third=2, fourth=3, last=-1)[ordinal[1].lower()]
            selected = visuals[index] if visuals and index < len(visuals) else None
        else:
            selected = visuals[0] if len(visuals) == 1 else None
            if len(visuals) > 1:
                selected = choose_cited_visual(question, expression, visuals, generator)
        if not selected:
            return ambiguity(question, previous, "reference")
        reference = selected["label"]
        if re.match(r"^(?:(?:can|could) you )?(?:show|open|display)\b", question, re.I):
            return Interpretation(f"Show {reference}.", visual_id=catalog_visual(parents, selected["type"], reference))
        if expression.start() == 0 and expression.end() == len(raw_topic):
            return Interpretation(f"Explain {reference}.")
        return Interpretation(question[:expression.start()] + reference + question[expression.end():])

    anchor = last.search_interpretation or last.question
    topic = explicit_topic(anchor)
    if topic:
        if MORE.fullmatch(question):
            return Interpretation(f"Explain {topic} in more detail.")
        if re.search(r"\b(?:it|its)\b", question, re.I):
            return Interpretation(re.sub(r"\b(it|its)\b", lambda m: topic + ("'s" if m[0].lower() == "its" else ""), question, flags=re.I))
        return Interpretation(f"{question.rstrip('?.! ')} about {topic}?")
    return Interpretation(f"Regarding this earlier request: {anchor[:300].rstrip('?.! ')}, {question}")
