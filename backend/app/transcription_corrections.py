"""Publish only the approved superscript fixes to a new chunk version."""

import argparse
import json
from collections import Counter
from pathlib import Path
from shutil import copyfile

from app.chunker import CHUNKED_DIR, SOURCE_KEYS, load_tokenizer, segment_record, sizes, stable_id
from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import file_sha256, read_jsonl

VERSION_DIR = ACTIVE_CHUNKED_DIR


def replace_checked(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError(f"Expected {count} occurrences of {old!r}.")
    return text.replace(old, new)


def make_version(original, output):
    records = read_jsonl(original / "records.jsonl")
    segments = read_jsonl(original / "segments.jsonl")
    report = json.loads((original / "chunking_report.json").read_text(encoding="utf-8"))
    tokenizer = load_tokenizer()
    changes, replacement_segments = [], {}

    for record in records:
        page, kind = record["pdf_page"], record["content_type"]
        if page == 6 and record["label"] == "Table 1.2.1":
            old, new = "Area (m2)", "Area (m²)"
            record["source"]["headers"][1] = replace_checked(record["source"]["headers"][1], old, new)
            edits = [(old, new, 1, ["Table 1.2.1, header column 2"])]
        elif page == 16 and kind == "worked_example":
            old, new = "100 m2", "100 m²"
            record["source"]["text"] = replace_checked(record["source"]["text"], old, new)
            edits = [(old, new, 1, ["Reading a fitted model, worked-example body"])]
        elif page == 19 and kind == "text" and "Coefficient of determination." in record["text"]:
            edits = [
                ("R2", "R²", 2, ["Coefficient of determination", "Exercise 3.2"]),
                ("70 m2", "70 m²", 1, ["Exercise 3.1"]),
            ]
        else:
            continue

        old_id = record["id"]
        for old, new, count, locations in edits:
            record["text"] = replace_checked(record["text"], old, new, count)
        meta = {key: record[key] for key in (*SOURCE_KEYS, "content_type", "label", "citation_type")}
        identity = record["source_blocks"] if kind == "text" else (
            record["source"].get("label") or record["source"]["title"]
        )
        record["id"] = stable_id("record", meta, identity, record["text"])
        children = [segment for segment in segments if segment["original_record_id"] == old_id]
        updated = list(segment_record(record, tokenizer))
        if len(children) != 1 or len(updated) != 1:
            raise ValueError("A transcription override unexpectedly changed segment boundaries.")
        assert len(children[0]["text"]) == len(updated[0]["text"])
        replacement_segments[children[0]["id"]] = updated[0]
        for old, new, _, locations in edits:
            changes.extend({
                "pdf_page": page, "printed_page_label": record["printed_page_label"],
                "section": record["section"], "location": location, "old": old, "new": new,
                "old_record_id": old_id, "new_record_id": record["id"],
                "old_segment_id": children[0]["id"], "new_segment_id": updated[0]["id"],
            } for location in locations)

    if len(changes) != 5 or len(replacement_segments) != 3:
        raise ValueError("Did not resolve exactly five approved corrections in three segments.")
    corrected_segments = [replacement_segments.get(segment["id"], segment) for segment in segments]
    report.update({
        "version": "transcription-v2",
        "source_version": "phase5-original",
        "transcription_corrections": len(changes),
        "original_records_by_content_type": dict(Counter(record["content_type"] for record in records)),
        "segments_by_content_type": dict(Counter(segment["content_type"] for segment in corrected_segments)),
        "searchable_segment_sizes_with_special_tokens": sizes([item["word_pieces"] for item in corrected_segments]),
        "prose_record_sizes_without_special_tokens": sizes([
            len(tokenizer.encode(record["text"], add_special_tokens=False).ids)
            for record in records if record["content_type"] == "text"
        ]),
    })
    # The original text block archive stays literal. The log explains the five
    # approved differences between original glyph extraction and display text.
    report["verification"] = {"status": "see separate versioned independent audit"}
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in (("records.jsonl", records), ("segments.jsonl", corrected_segments)):
        with (output / name).open("x", encoding="utf-8", newline="\n") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    copyfile(original / "source_pages.jsonl", output / "source_pages.jsonl")
    log = {
        "version": report["version"], "source_pdf_sha256": report["source_sha256"],
        "original_artifact_sha256": {name: file_sha256(original / name) for name in (
            "records.jsonl", "segments.jsonl", "chunking_report.json", "source_pages.jsonl"
        )},
        "changes": changes, "unchanged_record_ids": len(records) - 3, "unchanged_segment_ids": len(segments) - 3,
        "id_reason": "Existing ID scheme hashes record text and includes parent ID in each segment ID.",
    }
    for name, data in (("correction_log.json", log), ("chunking_report.json", report)):
        (output / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=VERSION_DIR)
    log = make_version(CHUNKED_DIR, parser.parse_args().output)
    print(f"{len(log['changes'])} changes applied; {log['unchanged_segment_ids']} segment IDs unchanged.")
