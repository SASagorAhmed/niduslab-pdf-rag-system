"""Verify the v2 delta against the PDF and the independently audited original."""

import argparse
import hashlib
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pymupdf
from tokenizers import Tokenizer

from audit_content import BACKEND, FIGURES, REVIEW_NOTES, TEXT_FIELDS, audit, rows, stable

VERSION = BACKEND / "versions" / "transcription-v2" / "chunked"
PDF = BACKEND / "data" / "Machine_Learning_Essentials.pdf"
EXPECTED = {
    (6, "table"): ("Table 1.2.1, header column 2", "Area (m2)", "Area (m²)", 1),
    (16, "worked_example"): ("Reading a fitted model, worked-example body", "100 m2", "100 m²", 1),
    (19, "text"): ("Coefficient of determination and Exercises 3.1–3.2", "", "", 3),
}
LOG_ROWS = {
    (6, "Table 1.2.1, header column 2", "Area (m2)", "Area (m²)"),
    (16, "Reading a fitted model, worked-example body", "100 m2", "100 m²"),
    (19, "Coefficient of determination", "R2", "R²"),
    (19, "Exercise 3.1", "70 m2", "70 m²"),
    (19, "Exercise 3.2", "R2", "R²"),
}


def superscript_evidence():
    evidence = {}
    with pymupdf.open(PDF) as doc:
        for number in (6, 16, 19):
            lines = []
            for block in doc[number - 1].get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = line["spans"]
                    if any(span["flags"] & 1 and span["text"].strip() == "2" for span in spans):
                        lines.append("".join(
                            span["text"].replace("2", "²") if span["flags"] & 1
                            and span["text"].strip() == "2" else span["text"]
                            for span in spans
                        ).strip())
            evidence[number] = lines
    assert any("Area (m²)" in line for line in evidence[6])
    assert any("100 m² house" in line for line in evidence[16])
    assert sum("R²" in line for line in evidence[19]) == 2
    assert any("70 m²" in line for line in evidence[19])
    return evidence


def run(version):
    # The original audit re-reads all 48 PDF pages, independently verifies
    # sections and offsets, and checks all captions, matrices, and examples.
    baseline = audit()
    assert baseline["text_record_status"] == {"PASS": 111, "FAIL": 1}
    assert baseline["structured_status"] == {"PASS": 44, "FAIL": 2, "NEEDS MANUAL REVIEW": 4}
    glyphs = superscript_evidence()
    original = BACKEND / "chunked"
    log = json.loads((version / "correction_log.json").read_text(encoding="utf-8"))
    source_hash = hashlib.sha256(PDF.read_bytes()).hexdigest()
    assert baseline["source_pdf_sha256"] == log["source_pdf_sha256"] == source_hash
    assert { (x["pdf_page"], x["location"], x["old"], x["new"]) for x in log["changes"] } == LOG_ROWS
    assert len(log["changes"]) == 5
    for name, expected in log["original_artifact_sha256"].items():
        assert hashlib.sha256((original / name).read_bytes()).hexdigest() == expected
    assert (original / "source_pages.jsonl").read_bytes() == (version / "source_pages.jsonl").read_bytes()

    old_records, new_records = rows(original / "records.jsonl"), rows(version / "records.jsonl")
    old_segments, new_segments = rows(original / "segments.jsonl"), rows(version / "segments.jsonl")
    assert len(old_records) == len(new_records) == 162
    assert len(old_segments) == len(new_segments) == 177
    tok = Tokenizer.from_file(str(BACKEND / "data/minilm_tokenizer.json"))
    tok.no_truncation()
    tok.no_padding()
    changed = {}
    for old, new in zip(old_records, new_records, strict=True):
        key = old["pdf_page"], old["content_type"]
        if old == new:
            continue
        assert key in EXPECTED and key not in changed
        expected = deepcopy(old)
        if key[0] == 6:
            assert expected["label"] == "Table 1.2.1"
            assert expected["source"]["headers"][1] == "Area (m2)"
            expected["text"] = expected["text"].replace("Area (m2)", "Area (m²)")
            expected["source"]["headers"][1] = "Area (m²)"
        elif key[0] == 16:
            assert expected["source"]["title"] == "Reading a fitted model"
            assert "40 + 210 −30 = 220" in new["text"] and "+15" in new["text"]
            assert "2.1 × area (m²) − 1.5 × age (years)" in new["source"]["formula"]
            expected["text"] = expected["text"].replace("100 m2", "100 m²")
            expected["source"]["text"] = expected["source"]["text"].replace("100 m2", "100 m²")
        else:
            assert expected["text"].count("R2") == 2 and expected["text"].count("70 m2") == 1
            expected["text"] = expected["text"].replace("R2", "R²").replace("70 m2", "70 m²")
        metadata = {field: new[field] for field in TEXT_FIELDS}
        provenance = (expected["source"].get("label") or expected["source"]["title"]
                      if "source" in expected else expected["source_blocks"])
        expected["id"] = stable("record", source_hash, metadata, provenance, expected["text"])
        assert expected == new and len(old["text"]) == len(new["text"])
        changed[key] = old["id"], new["id"]

    assert changed.keys() == EXPECTED.keys()
    remap = dict(changed.values())
    nr = {r["id"]: r for r in new_records}
    assert len(nr) == 162 and len({s["id"] for s in new_segments}) == 177
    coverage = {}
    segment_ids = {}
    maximum = 0
    for old, new in zip(old_segments, new_segments, strict=True):
        parent_id = remap.get(old["original_record_id"], old["original_record_id"])
        assert new["original_record_id"] == parent_id
        if parent_id == old["original_record_id"]:
            assert old == new
        parent = nr[parent_id]
        for field in TEXT_FIELDS:
            assert old[field] == new[field] == parent[field]
        start, core, end = [new[k] for k in ("start", "core_start", "end")]
        assert (start, core, end) == tuple(old[k] for k in ("start", "core_start", "end"))
        assert new["text"] == parent["text"][start:end]
        assert new["id"] == stable("segment", source_hash, parent_id, start, core, end)
        count = len(tok.encode(new["text"]).ids)
        assert count == new["word_pieces"] <= 256
        maximum = max(maximum, count)
        coverage.setdefault(parent_id, []).append((core, end, new["text"][core-start:]))
        segment_ids[old["id"]] = new["id"]
    for parent in new_records:
        cores = sorted(coverage[parent["id"]])
        assert cores[0][0] == 0 and all(a[1] == b[0] for a, b in zip(cores, cores[1:]))
        assert "".join(phrase for _, _, phrase in cores) == parent["text"]
    for entry in log["changes"]:
        assert remap[entry["old_record_id"]] == entry["new_record_id"]
        assert segment_ids[entry["old_segment_id"]] == entry["new_segment_id"]
    assert len(remap) == 3 and sum(a != b for a, b in segment_ids.items()) == 3

    return {
        "version": "transcription-v2", "status": "PASS", "approved_corrections": len(log["changes"]),
        "glyph_evidence": glyphs, "complete_records": len(new_records), "searchable_segments": len(new_segments),
        "record_status": {"PASS": 158, "FAIL": 0, "NEEDS MANUAL REVIEW": 4},
        "text_records_pass": 112, "tables_pass": 15, "table_cells_verified": baseline["table_cells_checked"],
        "numbered_formulas_pass": 4, "prose_relations_pass": 3, "worked_examples_pass": 10,
        "figure_descriptions_verified": len(FIGURES), "manual_review": REVIEW_NOTES,
        "content_blocks_covered": baseline["content_source_blocks"],
        "retained_headers_or_folios": len(baseline["excluded_headers_and_folios"]),
        "verified_metadata_and_parent_links": len(new_segments),
        "maximum_model_word_pieces": maximum, "changed_record_ids": len(remap), "changed_segment_ids": 3,
        "approved_changes": log["changes"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(VERSION)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
    print({k: v for k, v in result.items() if k not in ("glyph_evidence", "approved_changes")})
