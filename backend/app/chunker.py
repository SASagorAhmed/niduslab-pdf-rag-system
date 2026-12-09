"""Build citation-ready records and tokenizer-sized search segments."""

import argparse
import hashlib
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from tokenizers import Tokenizer

from app.config import BACKEND_DIR, EXTRACTED_DIR
from app.pdf_processor import SOURCE_SHA256

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
TOKENIZER = BACKEND_DIR / "data" / "minilm_tokenizer.json"
TOKENIZER_HASH = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
MODEL_LIMIT = 256
OVERLAP = 24
CONTEXT_TARGET = 500
CONTEXT_MAX = 600
CHUNKED_DIR = BACKEND_DIR / "chunked"
FIGURE_TOPS = dict(zip(
    ("1.5.1", "2.2.1", "2.3.1", "3.2.1", "3.3.1", "3.4.1", "4.1.1", "5.2.1",
     "5.3.1", "5.5.1", "6.1.1", "7.1.1", "7.1.2", "7.3.1", "8.1.1", "8.2.1",
     "9.1.1", "9.3.1"),
    (87, 145, 210, 47, 106, 47, 46, 46, 46, 465, 490, 405, 181, 46, 46, 435, 435, 242),
    strict=True,
))
SOURCE_KEYS = ("pdf_page", "printed_page_label", "section")
FRONT_MATTER = ["Cover", "Preface", "Contents", "Contents"]
CHAPTER_STARTS = {5: "Chapter 1", 10: "Chapter 2", 15: "Chapter 3", 20: "Chapter 4",
                  24: "Chapter 5", 29: "Chapter 6", 33: "Chapter 7", 38: "Chapter 8",
                  43: "Chapter 9", 47: "Appendix A"}
STRUCTURED_FILES = (
    ("table", "tables/tables.json", 15),
    ("figure", "figures/verified_figures.json", 18),
    ("formula", "formulas/numbered_formulas.json", 4),
    ("worked_example", "formulas/worked_examples.json", 10),
    ("formula", "formulas/prose_relations.json", 3),
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def stable_id(kind, *parts):
    serialized = json.dumps([SOURCE_SHA256, *parts], ensure_ascii=False, sort_keys=True)
    return f"{kind}-{hashlib.sha256(serialized.encode()).hexdigest()}"


def load_tokenizer():
    if hashlib.sha256(TOKENIZER.read_bytes()).hexdigest() != TOKENIZER_HASH:
        raise ValueError("The checked MiniLM tokenizer file does not match its expected SHA-256.")
    tokenizer = Tokenizer.from_file(str(TOKENIZER))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def count(tokenizer, text, special=False):
    return len(tokenizer.encode(text, add_special_tokens=special).ids)


BOUNDARIES = (r"\n\n+", r"(?<=[.!?])\s+", r"\n", r"\s+")


def preferred_boundary(text, minimum, level=0):
    """Fall back recursively from paragraphs to sentences, lines and words."""
    if level == len(BOUNDARIES):
        return len(text)
    matches = list(re.finditer(BOUNDARIES[level], text))
    if matches and matches[-1].end() >= minimum:
        return matches[-1].end()
    return preferred_boundary(text, minimum, level + 1)


def spans(text, tokenizer, budget):
    """Recursively prefer paragraph, sentence, line and word boundaries."""
    start = 0
    while start < len(text):
        remainder = text[start:]
        offsets = tokenizer.encode(remainder, add_special_tokens=False).offsets
        if len(offsets) <= budget:
            yield start, len(text)
            return
        tentative = offsets[budget - 1][1]
        minimum = offsets[max(0, budget // 2 - 1)][1]
        cut = preferred_boundary(remainder[:tentative], minimum)
        # A WordPiece offset can be inside a word. Verify the standalone slice.
        while cut > 0 and count(tokenizer, remainder[:cut]) > budget:
            cut -= 1
        if cut <= 0:
            raise ValueError("No tokenizer-safe boundary found.")
        yield start, start + cut
        start += cut


def metadata(source, kind, label=""):
    return {**{key: source[key] for key in SOURCE_KEYS}, "content_type": kind,
            "label": label, "citation_type": "formula" if kind == "worked_example" else kind}


def structured_record(kind, source):
    label = source.get("label", "")
    name = label or source["title"]
    meta = metadata(source, kind, label if kind in ("table", "figure") else "")
    parts = [name, source["section"]]
    if kind == "table":
        parts += [source["caption"], " | ".join(source["headers"])]
        if source["axis_labels"]:
            parts.append(" | ".join(f"{k}: {v}" for k, v in source["axis_labels"].items()))
        parts += [" | ".join(row) for row in source["rows"]]
    elif kind == "figure":
        parts += [source["caption"], source["description"]]
        for field in ("labels_and_legend", "axes", "relationships"):
            parts += source[field]
        parts += [" → ".join(path) for path in source.get("verified_branch_paths", [])]
    else:
        parts += [source[key] for key in ("formula", "explanation", "text") if source.get(key)]
    text = "\n".join(parts)
    identifier = stable_id("record", meta, name, text)
    return {"id": identifier, **meta, "text": text, "source": source, "source_blocks": []}


def belongs_to(record, block):
    kind, source = record["content_type"], record["source"]
    if kind == "formula":
        return any(raw["bbox"] == block["bbox"] for raw in source["raw_blocks"])
    if kind == "worked_example":
        return any(raw["bbox"] == block["bbox"] for raw in source["blocks"])
    _, top, _, bottom = block["bbox"]
    if kind == "figure":
        start = FIGURE_TOPS[record["label"].split()[1]]
        end = source["caption_bbox"][3]
        return top >= start and bottom <= end + 0.1
    if block["bbox"] == source["caption_bbox"]:
        return True
    left, first, right, last = source["bbox"]
    x0, _, x1, _ = block["bbox"]
    if record["label"] == "Table 5.3.1":
        left, first = 127, 550  # include the two matrix axis headings
    return top >= first - 2 and bottom <= last + 2 and x0 >= left - 2 and x1 <= right + 2


def prose_records(blocks, page, tokenizer):
    records = []
    group = []
    section = None

    def emit():
        if not group:
            return
        text = "\n\n".join(item["text"] for item in group)
        meta = metadata({**page, "section": section}, "text")
        refs = [{key: item[key] for key in ("index", "start", "end", "bbox")} for item in group]
        records.append({"id": stable_id("record", meta, refs, text), **meta,
                        "text": text, "source_blocks": refs})
        group.clear()

    for block in blocks:
        if not block["indexable"]:
            emit()
            continue
        next_section = block["section"] or "Chapter introduction"
        if group and next_section != section:
            emit()
        section = next_section
        for start, end in spans(block["text"], tokenizer, CONTEXT_MAX):
            piece = {**block, "start": start, "end": end, "text": block["text"][start:end]}
            text = "\n\n".join([*(item["text"] for item in group), piece["text"]])
            if group and (count(tokenizer, text) > CONTEXT_MAX or
                          count(tokenizer, "\n\n".join(item["text"] for item in group)) >= CONTEXT_TARGET):
                emit()
            group.append(piece)
    emit()
    return records


def build_records(extracted, tokenizer):
    records, pages = [], []
    by_page = defaultdict(list)
    report = read_json(extracted / "phase4_extraction_report.json")
    if report["source_sha256"] != SOURCE_SHA256 or report["total_pages_processed"] != 48:
        raise ValueError("Phase 4 extraction source does not match the reviewed reference PDF.")
    if any(audit["issues"] for audit in report["source_metadata_audit"].values()):
        raise ValueError("Resolve source metadata audit issues before chunking.")
    for kind, path, expected in STRUCTURED_FILES:
        source_list = read_json(extracted / path)
        if len(source_list) != expected:
            raise ValueError(f"{path}: expected {expected} complete records.")
        for source in source_list:
            record = structured_record(kind, source)
            records.append(record)
            by_page[record["pdf_page"]].append(record)

    for number in range(1, 49):
        filename = f"text/page-{number:02}.json"
        page = read_json(extracted / filename)
        blocks = []
        introduction = CHAPTER_STARTS.get(number)
        for index, raw in enumerate(page["blocks"]):
            _, top, _, _ = raw["bbox"]
            running_text = (number > 1 and top < 38) or (
                top > 650 and raw["text"].strip() == page["printed_page_label"]
            )
            owners = [record for record in by_page[number] if belongs_to(record, raw)]
            block_ref = {"index": index, "start": 0, "end": len(raw["text"]), "bbox": raw["bbox"]}
            if len(owners) > 1:
                raise ValueError(f"Overlapping structured records for page {number} block {index}.")
            if owners:
                owners[0]["source_blocks"].append(block_ref)
            section = raw["section"]
            if number <= 4:
                section = FRONT_MATTER[number - 1]
            elif introduction and not any(h["bbox"][1] <= top for h in page["headings"]):
                section = introduction
            blocks.append({**raw, "index": index, "section": section,
                           "indexable": not running_text and not owners,
                           "role": "page_furniture" if running_text else "content"})
        records.extend(prose_records(blocks, page, tokenizer))
        pages.append({
            "pdf_page": number, "printed_page_label": page["printed_page_label"],
            "source_file": filename,
            "blocks": [{"index": b["index"], "role": b["role"], "text": b["text"], "bbox": b["bbox"]}
                       for b in blocks],
        })
    return records, pages


def segment_record(record, tokenizer):
    text = record["text"]
    limit = MODEL_LIMIT - count(tokenizer, "", special=True)
    is_prose = record["content_type"] == "text"
    if count(tokenizer, text) <= limit:
        cores = [(0, len(text))]
    elif is_prose:
        cores = list(spans(text, tokenizer, limit - OVERLAP))
    else:
        # Current structured records fit whole. Reject a future oversize record
        # explicitly rather than separating cells, formulae or worked examples.
        raise ValueError(f"Structured record exceeds the tokenizer budget: {record['id']}")
    for core_start, end in cores:
        start = core_start
        if core_start:
            earlier = tokenizer.encode(text[:core_start], add_special_tokens=False).offsets
            earliest = earlier[-OVERLAP][0] if len(earlier) >= OVERLAP else 0
            for boundary in re.finditer(r"(?<!\S)\S", text[earliest:core_start]):
                candidate = earliest + boundary.start()
                if candidate and not text[candidate - 1].isspace():
                    continue
                if count(tokenizer, text[candidate:core_start]) <= OVERLAP and count(
                    tokenizer, text[candidate:end], special=True
                ) <= MODEL_LIMIT:
                    start = candidate
                    break
        segment = text[start:end]
        meta = {key: record[key] for key in (*SOURCE_KEYS, "content_type", "label", "citation_type")}
        yield {"id": stable_id("segment", record["id"], start, core_start, end),
               "original_record_id": record["id"], **meta, "text": segment,
               "start": start, "core_start": core_start, "end": end,
               "word_pieces": count(tokenizer, segment, special=True)}


def verify(records, pages, segments, tokenizer):
    record_by_id = {record["id"]: record for record in records}
    if len(record_by_id) != len(records) or len({segment["id"] for segment in segments}) != len(segments):
        raise ValueError("Duplicate record or segment IDs.")
    page_by_number = {page["pdf_page"]: page for page in pages}
    coverage = defaultdict(list)
    for record in records:
        page = page_by_number[record["pdf_page"]]
        references = record["source_blocks"]
        if record["content_type"] == "text":
            exact = "\n\n".join(
                page["blocks"][ref["index"]]["text"][ref["start"]:ref["end"]] for ref in references
            )
            if exact != record["text"]:
                raise ValueError("Prose text does not match its source offsets.")
        for ref in references:
            key = record["pdf_page"], ref["index"]
            coverage[key].append((ref["start"], ref["end"]))

    source_blocks = 0
    furniture = 0
    for page in pages:
        for block in page["blocks"]:
            source_blocks += 1
            key = page["pdf_page"], block["index"]
            ranges = coverage.pop(key, [])
            if block["role"] == "page_furniture" and not ranges:
                furniture += 1
                continue
            check_intervals(ranges, len(block["text"]), f"page {key[0]} block {key[1]}")
    if coverage:
        raise ValueError("Records reference unknown source blocks.")

    cores = defaultdict(list)
    for segment in segments:
        record = record_by_id[segment["original_record_id"]]
        for key in (*SOURCE_KEYS, "content_type", "label", "citation_type"):
            if segment[key] != record[key]:
                raise ValueError(f"Segment metadata differs: {key}")
        start, core, end = (segment[key] for key in ("start", "core_start", "end"))
        size = count(tokenizer, segment["text"], special=True)
        if not 0 <= start <= core < end <= len(record["text"]):
            raise ValueError("Invalid segment bounds.")
        if segment["text"] != record["text"][start:end] or size != segment["word_pieces"]:
            raise ValueError("Segment text or token count differs from the source slice.")
        if size > MODEL_LIMIT:
            raise ValueError("Segment is too long for MiniLM.")
        if count(tokenizer, record["text"][start:core]) > OVERLAP:
            raise ValueError("Segment overlaps the previous core by more than the configured limit.")
        cores[record["id"]].append((core, end))
    for record in records:
        check_intervals(cores[record["id"]], len(record["text"]), record["id"])
        if record["content_type"] != "text" and len(cores[record["id"]]) != 1:
            raise ValueError("A structured record was split.")
    return {
        "source_blocks": source_blocks,
        "source_blocks_linked": source_blocks - furniture,
        "page_furniture_retained_without_indexing": furniture,
        "uncovered_source_blocks": 0,
        "uncovered_record_characters": 0,
        "over_limit_segments": 0,
    }


def check_intervals(intervals, length, source):
    previous = 0
    for start, end in sorted(intervals):
        if start != previous or end <= start or end > length:
            raise ValueError(f"Missing or duplicated coverage at {source}.")
        previous = end
    if previous != length:
        raise ValueError(f"Uncovered content at {source}.")


def sizes(values):
    return {"min": min(values), "max": max(values), "average": round(statistics.mean(values), 2)}


def build(extracted, output):
    tokenizer = load_tokenizer()
    records, pages = build_records(extracted, tokenizer)
    segments = [segment for record in records for segment in segment_record(record, tokenizer)]
    verification = verify(records, pages, segments, tokenizer)
    report = {
        "source_sha256": SOURCE_SHA256,
        "tokenizer": {"model": MODEL, "revision": REVISION, "sha256": TOKENIZER_HASH,
                      "model_limit_including_special_tokens": MODEL_LIMIT,
                      "special_tokens": count(tokenizer, "", special=True)},
        "context_target_word_pieces": CONTEXT_TARGET,
        "context_max_word_pieces": CONTEXT_MAX,
        "maximum_overlap_word_pieces": OVERLAP,
        "original_records": len(records),
        "searchable_segments": len(segments),
        "original_records_by_content_type": dict(Counter(r["content_type"] for r in records)),
        "segments_by_content_type": dict(Counter(s["content_type"] for s in segments)),
        "searchable_segment_sizes_with_special_tokens": sizes([s["word_pieces"] for s in segments]),
        "prose_record_sizes_without_special_tokens": sizes(
            [count(tokenizer, r["text"]) for r in records if r["content_type"] == "text"]
        ),
        "prose_segments_with_overlap": sum(s["start"] < s["core_start"] for s in segments),
        "verification": verification,
        "limitations": [
            "The source-block role geometry is specific to the reviewed PDF edition.",
            "Short sections and page boundaries can produce prose records below the contextual target.",
            "Phase 4 uncertainties remain in the complete figure records as manual-review notes.",
        ],
    }
    if output.resolve().is_relative_to(extracted.resolve()):
        raise ValueError("Choose an output directory outside the original extraction tree.")
    output.mkdir(parents=True, exist_ok=True)
    for name, items in (("records", records), ("segments", segments), ("source_pages", pages)):
        with (output / f"{name}.jsonl").open("w", encoding="utf-8", newline="\n") as file:
            for item in items:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
    (output / "chunking_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, default=EXTRACTED_DIR)
    parser.add_argument("--output", type=Path, default=CHUNKED_DIR)
    args = parser.parse_args()
    report = build(args.extracted, args.output)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
