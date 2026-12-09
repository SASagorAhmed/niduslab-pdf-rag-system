"""Bounded spelling recovery. The model can select an approved variant only."""
import re
from difflib import SequenceMatcher

STOP = frozenset("no not never neither nor except without versus under over above below more less than equal least most only can cannot and or if unless all any some exactly about approximately what does is are define explain describe compare give name show".split())
COMMON = {"wht": "what", "whats": "what is"}
INFORMAL_PREFIX = re.compile(r"^(?:can you break down|break down|tell me about|walk me through)\s+(.+?)[?.]?$", re.I)


def variants(question, understanding):
    if len(question) > 180 or not re.fullmatch(r"[A-Za-z][A-Za-z ?.'-]*", question):
        return ()
    informal = INFORMAL_PREFIX.fullmatch(question)
    if informal and informal[1].lower() in understanding.terms:
        return (f"Explain {informal[1]}?",)
    bare = re.fullmatch(r"([A-Za-z]{2,5})[?.]?", question)
    if bare and bare[1].upper() in understanding.aliases:
        alias = bare[1].upper()
        return (f"What is {understanding.aliases[alias]} ({alias})?",)
    tokens = list(re.finditer(r"[A-Za-z]+", question))
    vocabulary = {word for term in understanding.terms for word in term.split() if word.isascii() and word.isalpha()}
    edits = {}
    for left, right in zip(tokens, tokens[1:]):
        a, b = left[0].lower(), right[0].lower()
        if a in STOP or b in STOP or question[left.end():right.start()] != " ":
            continue
        matches = []
        for term in understanding.terms:
            parts = term.split()
            if len(parts) != 2 or not parts[0].startswith(a[0]) or not parts[1].startswith(b[0]):
                continue
            # A two-word typo signal must alter both words. Distinct literal
            # phrases such as "machine language" are left alone.
            if a == parts[0] or b == parts[1]:
                continue
            score = min(SequenceMatcher(None, a, parts[0]).ratio(), SequenceMatcher(None, b, parts[1]).ratio())
            if score >= .78:
                matches.append((score, term))
        matches.sort(reverse=True)
        if matches and (len(matches) == 1 or matches[0][0] - matches[1][0] >= .05):
            edits[(left.start(), right.end())] = matches[0][1]
            break
    for match in tokens:
        word = match[0].lower()
        if any(start <= match.start() < end for start, end in edits):
            continue
        if word in COMMON:
            edits[match.span()] = COMMON[word]
        elif word.upper() in understanding.aliases and len(word) <= 5:
            edits[match.span()] = word.upper()
        elif len(word) >= 5 and word not in vocabulary and word not in STOP:
            ranked = sorted(((SequenceMatcher(None, word, term).ratio(), term) for term in vocabulary
                             if term not in STOP and term[0] == word[0] and abs(len(term) - len(word)) <= 2),
                            reverse=True)
            if ranked and ranked[0][0] >= .78 and (len(ranked) == 1 or ranked[0][0] - ranked[1][0] >= .08):
                edits[match.span()] = ranked[0][1]
    if not 1 <= len(edits) <= 3:
        return ()
    corrected = question
    for (start, end), replacement in reversed(edits.items()):
        corrected = corrected[:start] + replacement + corrected[end:]
    if corrected == question:
        return ()
    expanded = understanding.expand(corrected)
    if expanded.interpretation:
        alias = re.search(r"\b[A-Z]{2,5}\b", corrected).group()
        term = understanding.aliases[alias]
        return (re.sub(re.escape(term), f"{term} ({alias})", expanded.search, count=1),)
    return (corrected,)
