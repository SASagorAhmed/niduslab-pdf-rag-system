"""Conservative search planning over terminology attested in the book."""

import re
from collections import defaultdict
from dataclasses import dataclass

# These boundaries introduce a new request. A conjunction alone can connect
# numbers, conditions, a comparison, or arguments to a single formula.
QUESTION_START = r"(?:what|why|how|when|where|which|does|do|is|are|can|would|define|explain|describe|compare|state|give|name)\b"
BOUNDARY = re.compile(
    rf"(?:[?;]\s*|,?\s+and\s+|,?\s+also\s+)(?={QUESTION_START})", re.I,
)
TOPICS = re.compile(r"^(?P<lead>(?:explain|define|describe|what (?:is|are))\s+)(?P<body>.+?)[?.]?$", re.I)
TOPIC = re.compile(r"[A-Za-z][A-Za-z -]{1,47}")
DEFINITION = re.compile(r"\bDefinition\s+\d+(?:\.\d+)+\s*\(([^()]{3,70})\)")
ACRONYM = re.compile(r"\b[A-Z]{2,5}\b")
HEADING = re.compile(r"(?m)(?:^|\n\n)([A-Z][A-Za-z -]{2,39})\.\s")
COMPARE = re.compile(
    r"^(?:(?:how\s+does\s+the\s+(?:book|textbook)\s+explain|explain(?:\s+the)?\s+difference\s+between|"
    r"what\s+is\s+the\s+difference\s+between|difference\s+between|compare)\s+)?"
    r"(?P<left>[A-Za-z -]+?)\s+(?:versus|vs\.?|with)\s+(?P<right>[A-Za-z -]+?)[?.]?$",
    re.I,
)
WRAPPER_PREFIX = re.compile(
    r"^(?:how\s+does\s+the\s+(?:book|textbook)\s+(?:explain|describe|define)|"
    r"what\s+does\s+the\s+(?:book|textbook)\s+say\s+about|"
    r"according\s+to\s+the\s+(?:book|textbook),?\s+|"
    r"can\s+you\s+(?:explain|describe|tell\s+me\s+about)|"
    r"please\s+(?:explain|describe|define)|"
    r"tell\s+me\s+about)\s+(?P<body>.+?)[?.]?$",
    re.I,
)
US_TO_UK_WORDS = (
    (re.compile(r"\b([a-z]{3,})iz(ation|ations|e|ed|es|ing)\b", re.I), r"\1is\2"),
    (re.compile(r"\bneighbou?r(s|hood|ing)?\b", re.I), r"neighbour\1"),
    (re.compile(r"\bbehavio(r|rs|ral)\b", re.I), r"behaviou\1"),
    (re.compile(r"\bmodel(ed|ing)\b", re.I), r"modell\1"),
    (re.compile(r"\bcolor(s|ed|ing)?\b", re.I), r"colour\1"),
    (re.compile(r"\bfavor(s|ed|ing|able)?\b", re.I), r"favour\1"),
)
ABBREVIATION_QUESTION = re.compile(r"^(?:what\s+(?:is|are|does)|define|explain|expand)\b", re.I)
DEPENDENT_REF = re.compile(
    r"\b(?:it|its|they|their|those|the former|the latter|"
    r"(?:this|that)\s+(?:problem|issue|effect|phenomenon|method|concept|term|result|property|failure|setting|model|process|technique|approach)|"
    r"these\s+(?:settings|values|methods|terms|models))\b"
    r"|^(?:which|what)\s+(?:is|are)\s+(?:chosen|learned|used|called|affected)\b",
    re.I,
)
MAX_FACETS = 5


@dataclass(frozen=True)
class Facet:
    question: str
    search: str
    interpretation: str | None = None


class QueryUnderstanding:
    def __init__(self, parents):
        self.definitions = defaultdict(set)
        for identifier, record in parents.items():
            for name in DEFINITION.findall(record["text"]):
                self.definitions[name.strip().lower()].add(identifier)
        terms = self.definitions.keys()
        aliases = defaultdict(set)
        for term in terms:
            parts = term.split()
            if 2 <= len(parts) <= 5 and all(part.isalpha() for part in parts):
                aliases["".join(part[0] for part in parts).upper()].add(term)
        self.terms = terms | {heading.lower() for record in parents.values()
                              for heading in HEADING.findall(record["text"])}
        self.aliases = {abbr: next(iter(names)) for abbr, names in aliases.items() if len(names) == 1}
        literal = " ".join(parent["text"] for parent in parents.values())
        self.book_text = " ".join(literal.lower().split())
        self.attested = {abbr for abbr, term in self.aliases.items()
                         if re.search(rf"\b{re.escape(term)}\s*\({abbr}\)", literal, re.I)}

    def plan(self, question):
        parts = BOUNDARY.split(question)
        facets = []
        for part in parts:
            part = part.strip(" ;")
            comparison = COMPARE.fullmatch(part)
            if comparison:
                topics = [comparison["left"].strip(), comparison["right"].strip()]
                if all(self.known_topic(topic) for topic in topics):
                    facets.extend("Explain " + topic + "?" for topic in topics)
                    continue
            match = TOPICS.fullmatch(part)
            if match:
                topics = re.split(r",\s*(?:and\s+)?|\s+and\s+", match["body"], flags=re.I)
                # Only expand lists of known concepts. Never split conditional
                # statements, numeral lists, or a comparison into definitions.
                if len(topics) > 1 and all(TOPIC.fullmatch(t) and self.known_topic(t) for t in topics):
                    facets.extend(match["lead"] + topic + "?" for topic in topics)
                    continue
            topics = re.split(r"\s+and\s+", part.rstrip("?. "), flags=re.I)
            if len(topics) > 1 and all(TOPIC.fullmatch(t) and self.known_topic(t) for t in topics):
                facets.extend("Explain " + topic + "?" for topic in topics)
                continue
            facets.append(part)
        if len(facets) > MAX_FACETS:
            return ()
        planned = []
        for part in facets:
            facet = self.expand(part)
            # A dependent follow-up inherits the preceding request's subject
            # and numeric constraints. The original question remains intact.
            if planned and DEPENDENT_REF.search(part):
                facet = Facet(part, planned[-1].search.rstrip("?") + ", and " + part)
            planned.append(facet)
        return tuple(planned)

    def conflicting_topic(self, question):
        match = TOPICS.fullmatch(question)
        if not match:
            return False
        topic = match["body"].lower()
        if not TOPIC.fullmatch(topic) or self.known_topic(topic):
            return False
        words = topic.split()
        return (len(words) == 2
                and any(term.startswith(words[0] + " ") for term in self.definitions)
                and not re.search(rf"\b{re.escape(topic)}\b", self.book_text))

    def definition_ids(self, question):
        question = TOPICS.fullmatch(question)
        if not question:
            return set()
        term = question["body"].lower()
        expanded = re.fullmatch(r"(.+) \(([a-z]{2,5})\)", term)
        if expanded and self.aliases.get(expanded[2].upper()) == expanded[1]:
            term = expanded[1]
        return self.definitions.get(term, set())

    def known_topic(self, topic):
        return self.canonical_topic(topic.lower()) in self.terms

    def canonical_topic(self, topic):
        topic = self.book_spelling(topic)
        matches = [term for term in self.terms if term.startswith(topic + " ")]
        return matches[0] if topic not in self.terms and len(matches) == 1 else topic

    def book_spelling(self, topic):
        candidate = re.sub(r"iz(?=ation\b|e\b|ed\b|es\b|ing\b)", "is", topic, flags=re.I)
        candidate = re.sub(r"\bneighbor(s?)\b", r"neighbour\1", candidate, flags=re.I)
        return candidate if candidate in self.terms else topic

    def normalize_book_spelling(self, text):
        """Map US spelling variants to UK forms attested in the book without altering other tokens."""
        result = text
        for pattern, repl in US_TO_UK_WORDS:
            def _swap(match):
                candidate = match.expand(repl)
                return candidate if re.search(rf"\b{re.escape(candidate.lower())}\b", self.book_text) else match.group(0)
            result = pattern.sub(_swap, result)
        return result

    def search_variants(self, question):
        """Return bounded, meaning-preserving search variants for fallback retrieval."""
        variants = []
        seen = {question.casefold()}

        def add(candidate):
            cleaned = " ".join(candidate.split()).strip()
            if cleaned and cleaned.casefold() not in seen:
                seen.add(cleaned.casefold())
                variants.append(cleaned)

        uk = self.normalize_book_spelling(question)
        if uk != question:
            add(uk)
        wrapped = WRAPPER_PREFIX.fullmatch(question.strip())
        if wrapped:
            body = wrapped["body"].strip()
            if len(body) >= 4:
                add(body)
                uk_body = self.normalize_book_spelling(body)
                if uk_body != body:
                    add(uk_body)
        return tuple(variants[:3])

    def expand(self, question):
        definition = TOPICS.fullmatch(question)
        if definition:
            topic = definition["body"]
            spelling = self.canonical_topic(topic.lower())
            if spelling != topic.lower():
                return Facet(question, definition["lead"] + spelling + "?")
        bare = re.fullmatch(r"([A-Za-z]{2,5})[?.]?", question)
        base = f"What is {bare[1].upper()}?" if bare and bare[1].upper() in self.aliases else question
        match_short = re.fullmatch(
            r"((?:what\s+(?:is|are|does)|define|explain|expand)\s+)([A-Za-z]{2,5})(\s+stand\s+for)?([?.]?)",
            base, re.I,
        )
        if match_short and match_short[2].upper() in self.aliases:
            start, end = match_short.span(2)
            base = base[:start] + base[start:end].upper() + base[end:]
        matches = list(ACRONYM.finditer(base))
        if len(matches) != 1 or not ABBREVIATION_QUESTION.match(base):
            return Facet(question, question)
        match, = matches
        abbr = match.group()
        term = self.aliases.get(abbr)
        if not term:
            return Facet(question, question)
        # Initials alone are only an inference. Apply it to short terminology
        # questions, never to arbitrary sentences with competing context.
        short = re.fullmatch(r"(?:what\s+(?:is|are)|define|explain)\s+" + abbr + r"\s*[?.]?", base, re.I)
        stands_for = re.fullmatch(r"what\s+does\s+" + abbr + r"\s+stand\s+for\s*[?.]?", base, re.I)
        if abbr not in self.attested and not (short or stands_for):
            return Facet(question, question)
        search = ("Define " + term + "." if stands_for else
                  base[:match.start()] + term + base[match.end():])
        status = "book-attested alias" if abbr in self.attested else "inferred from initials; not attested as an abbreviation in the book"
        return Facet(question, search, f"{abbr} → {term} ({status})")
