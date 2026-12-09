"""Structural lookup over the complete tables in the approved active corpus."""

import re
import unicodedata


REFERENCE = re.compile(r"\bTable (?:[A-Z]|\d+)\.\d+\.\d+\b", re.I)
CELL = re.compile(r"^According to (?P<label>Table (?:[A-Z]|\d+)\.\d+\.\d+), "
                  r"what does the (?P<column>.+?) column say for (?P<row>.+?)\??$", re.I)
YES_NO = re.compile(r"^(?:does|can) (?P<query>.+?)\??$", re.I)
WHICH = re.compile(r"^which (?:regression )?(?:method|model|algorithm) (?:can )?(?P<row>.+?)\??$", re.I)
DISPLAY = re.compile(r"^(?:show|display|open)(?: me)? (Table (?:[A-Z]|\d+)\.\d+\.\d+)(?: from the book)?[.?!]?$", re.I)
COMPARE = re.compile(r"^what is the difference between (.+?) and (.+?)\??$", re.I)


def normalized(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def words(value):
    substitutions = {"coefficients": "weights", "coefficient": "weights", "weight": "weights", "sets": "set"}
    modifiers = {"some", "model", "regression", "to", "can", "a", "the", "any"}
    return tuple(substitutions.get(word, word) for word in re.findall(r"[^\W_]+", value.casefold())
                 if word not in modifiers)


def binary_terms(value):
    value = re.sub(r"\b(?:turn|make)\s+(?:any |a )?(?:[\w ]{1,35}'s )?"
                   r"(?:weight|coefficient)s?\s+(?:into )?(?:an )?exact zero\b",
                   "set weights exactly zero", value, flags=re.I)
    return words(value)

def approved_tables(parents):
    return (parent for parent in parents.values()
            if parent.get("content_type") == "table" and parent.get("source", {}).get("rows"))


def named_table_witnesses(question, retriever):
    labels = {match.group().casefold() for match in REFERENCE.finditer(question)}
    tables = tuple(approved_tables(retriever.parents))
    identifiers = {table["id"] for table in tables if table["label"].casefold() in labels}
    if not labels:
        query = " " + " ".join(re.findall(r"[^\W_]+", normalized(question))) + " "
        query_words = " " + " ".join(words(question)) + " "

        def mentions(value):
            phrase = " ".join(re.findall(r"[^\W_]+", normalized(value)))
            if len(phrase) >= 5 and f" {phrase} " in query:
                return True
            canon = " ".join(words(value))
            return len(canon) >= 5 and f" {canon} " in query_words

        candidates = []
        for table in tables:
            source = table["source"]
            by_caption = mentions(source["caption"])
            by_fields = any(mentions(heading) for heading in source["headers"][1:]) and any(
                mentions(row[0]) or any(mentions(cell) for cell in row[1:]) for row in source["rows"]
            )
            if by_caption or by_fields:
                candidates.append(table["id"])
        if len(candidates) == 1:
            identifiers.add(candidates[0])
    if not identifiers:
        return ()
    return tuple({"source": segment, "segment_id": segment["id"],
                  "kind": "named_table", "passage": ""}
                 for segment in retriever.segments.values() if segment["original_record_id"] in identifiers)


def structured_lookup(question, parents):
    """Return answer text and literal witnesses only for unambiguous table requests."""
    question = question.strip()
    display, cell, binary, which, compare = (pattern.fullmatch(question) for pattern in (DISPLAY, CELL, YES_NO, WHICH, COMPARE))
    if not any((display, cell, binary, which, compare)):
        return None
    matches = []
    for table in approved_tables(parents):
        source = table["source"]
        caption, headers, rows = source["caption"], source["headers"], source["rows"]
        label = table["label"]
        header = " | ".join(headers)
        if display and display[1].casefold() == label.casefold():
            matches.append((table, caption, (caption,)))
        if cell and cell["label"].casefold() == label.casefold():
            columns = [i for i, heading in enumerate(headers) if normalized(heading) == normalized(cell["column"])]
            row_name = cell["row"].casefold()
            if source.get("axis_labels"):
                row_axis = source["axis_labels"].get("rows", "")
                if row_axis:
                    row_name = row_name.removeprefix(row_axis.casefold() + " ")
                else:
                    row_name = row_name.removeprefix("actual ")
            ordinal = re.fullmatch(r"row ([1-9]\d*)", row_name)
            for index, row in enumerate(rows, 1):
                row_matches = index == int(ordinal[1]) if ordinal else row[0].casefold() == row_name
                if row_matches and len(columns) == 1:
                    i = columns[0]
                    shown_row = f"data row {index} ({row[0]})" if ordinal else row[0]
                    matches.append((table, f"In {label}, the entry for {shown_row} under {headers[i]} is **{row[i]}**.",
                                    (header, " | ".join(row))))
        if compare:
            columns = [[i for i, heading in enumerate(headers[1:], 1) if words(heading) == words(name)]
                       for name in compare.groups()]
            if all(len(indices) == 1 for indices in columns) and columns[0] != columns[1]:
                left, right = columns[0][0], columns[1][0]
                differences = [row for row in rows if row[left] != row[right]]
                if differences:
                    answer = "\n".join((f"{label} compares **{headers[left]}** and **{headers[right]}**:",
                                        *(f"- {row[0]}: {row[left]} vs. {row[right]}." for row in differences)))
                    matches.append((table, answer, (header, *(" | ".join(row) for row in differences))))
        if binary or which:
            for row in rows:
                if len(row) < 3 or not all(value.casefold() in {"yes", "no"} for value in row[1:]):
                    continue
                positives = [headers[i] for i, value in enumerate(row) if i and value.casefold() == "yes"]
                if which and words(which["row"]) == words(row[0]) and positives:
                    matches.append((table, f"{label} marks **{', '.join(positives)}** yes for “{row[0]}”.",
                                    (header, " | ".join(row))))
                if binary:
                    for i, heading in enumerate(headers[1:], 1):
                        if binary_terms(binary["query"]) != words(heading) + words(row[0]):
                            continue
                        answer = f"{row[i].capitalize()}. {label} marks **{heading}** {row[i]} for “{row[0]}”."
                        if row[i].casefold() == "no" and len(positives) == 1:
                            answer += f" It marks **{positives[0]}** yes."
                        matches.append((table, answer, (header, " | ".join(row))))
    if len(matches) != 1:
        return None
    table, answer, quotes = matches[0]
    quotes = tuple(quote.strip() for quote in quotes)
    if all(quote and quote in table["text"] for quote in quotes):
        return table["id"], answer, quotes
    return None
