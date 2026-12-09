"""Audit PDF -> complete records -> searchable segments without importing app code."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf
from tokenizers import Tokenizer

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[1]
TEXT_FIELDS = ("pdf_page", "printed_page_label", "section", "content_type", "label", "citation_type")
CHAPTER = {5: "Chapter 1", 10: "Chapter 2", 15: "Chapter 3", 20: "Chapter 4", 24: "Chapter 5",
           29: "Chapter 6", 33: "Chapter 7", 38: "Chapter 8", 43: "Chapter 9", 47: "Appendix A"}
TITLES = ["Cover", "Preface", "Contents", "Contents"]
MATH = {
    "2.2.1": (11, "P(hypothesis | evidence) = (P(evidence | hypothesis) × P(hypothesis)) / P(evidence)"),
    "2.3.1": (13, "new weights = old weights − learning rate × gradient"),
    "3.1.1": (15, "predicted value = intercept + weight × feature"),
    "4.1.1": (20, "sigmoid(z) = 1 / (1 + e^(−z))"),
    "Dot product": (10, "x · y = Σᵢ xᵢyᵢ"),
    "RMSE and MAE": (18, "RMSE = √MSE; MAE = mean(|residual|)"),
    "Odds and log-odds": (20, "odds = p / (1 − p); log-odds = ln(odds)"),
}
WORK = {
    "A medical test": (11, ["1%", "95%", "5%", "10 000", "100", "95", "9 900", "495", "590", "16%"]),
    "Reading a fitted model": (16, ["40", "2.1", "−1.5", "100 m2", "20 years", "40 + 210 −30 = 220", "235", "+15"]),
    "Interpreting a credit model": (21, ["0.4", "log-odds", "1.5", "−0.7", "halve"]),
    "From scores to probabilities": (22, ["2.0", "1.0", "0.1", "66%", "24%", "10%", "“cat”"]),
    "Why accuracy can mislead": (26, ["10 000", "100", "120", "80", "99.4%", "67%", "80%", "73%", "99.0%", "0%"]),
    "Classifying a new customer": (30, ["four repaid and one defaulted", "k = 5", "likely to repay", "80%"]),
    "Filtering a message": (31, ["40%", "“offer”", "“meeting”", "four times", "80%"]),
    "One training step in words": (40, ["$250 000", "$230 000", "$20 000", "shrink slightly"]),
    "Segmenting customers": (44, ["three clusters", "frequent high spenders", "occasional high spenders", "frequent low spenders"]),
    "Compressing images": (45, ["64", "20", "90%", "two-thirds"]),
}
FIGURES = {
    "1.5.1": (8, ["new data", "Final test", "validation set", "Tune → train"]),
    "2.2.1": (12, ["μ = 0, σ = 1", "μ = 0, σ = 2", "μ = 2, σ = 0.7", "ρ = 0.7", "x₂ ticks"]),
    "2.3.1": (13, ["η = 0.1", "η = 0.6", "(0, 0)", "zigzag", "w₁", "w₂"]),
    "3.2.1": (16, ["ŷ = 1.91x + 3.43", "30", "Target y", "Feature x", "residuals"]),
    "3.3.1": (17, ["Degree 1", "Degree 3", "Degree 12", "Dashed gray", "0.0, 0.5, 1.0"]),
    "3.4.1": (18, ["Bias²", "Variance", "Expected test error", "Irreducible noise", "sweet spot"]),
    "4.1.1": (21, ["σ(z)", "e⁻ᶻ", "0.5 at z = 0", "x₁ and x₂", "0.90"]),
    "5.2.1": (25, ["training fold", "validation fold", "Round 1–5", "average of the five scores"]),
    "5.3.1": (27, ["AUC=0.86", "AUC=0.95", "k=15", "False positive rate", "true positive rate", "Random guess"]),
    "5.5.1": (27, ["early stop", "Training loss", "Validation loss", "Epoch ticks", "before the epoch-80 tick"]),
    "6.1.1": (29, ["k = 1", "k = 15", "k = 75", "oversmoothed", "no printed tick"]),
    "7.1.1": (33, ["Income above 40k: no → Has guarantor: yes → Approve",
                   "Income above 40k: no → Has guarantor: no → Reject",
                   "Income above 40k: yes → Debt ratio above 0.45: yes → Reject",
                   "Income above 40k: yes → Debt ratio above 0.45: no → Approve"]),
    "7.1.2": (34, ["Entropy (bits)", "Gini ×2", "Misclassification", "p = 0.5"]),
    "7.3.1": (36, ["Maximum-margin hyperplane", "RBF kernel boundary", "three circled support vectors", "x₁", "x₂"]),
    "8.1.1": (39, ["Input (3) → Hidden 1 (4) → Hidden 2 (4) → Output (2)", "46 parameters"]),
    "8.2.1": (39, ["Sigmoid", "tanh", "ReLU", "Leaky ReLU", "shallow slope", "z ticks −4"]),
    "9.1.1": (43, ["After 1 iteration", "After 2 iterations", "After 10 iterations", "Black crosses"]),
    "9.3.1": (45, ["PC1", "PC2", "8×8", "Cumulative", "Individual", "0.9", "20 components", "64"]),
}
REVIEW_NOTES = {
    "3.4.1": "Sweet-spot x coordinate is unlabelled and its annotation overlaps the legend.",
    "5.5.1": "The dashed line is near epoch 76, but no exact epoch is printed.",
    "8.2.1": "The exact negative slope of Leaky ReLU is unlabelled.",
    "9.3.1": "The 90% crossing is approximate and individual bar heights are unlabelled.",
}
TEXT_TYPOGRAPHY = {
    "Coefficient of determination.": ("R2", "R²"),
    "3.1 Using the house-price": ("70 m2", "70 m²"),
    "3.2 A model has": ("R2", "R²"),
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def flatten(text):
    return " ".join(text.split())


def stable(prefix, pdf_sha, *pieces):
    message = json.dumps([pdf_sha, *pieces], ensure_ascii=False, sort_keys=True).encode()
    return f"{prefix}-{hashlib.sha256(message).hexdigest()}"


def table_reference():
    result = {}
    for line in (HERE / "visual_tables.txt").read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            label = line[1:-1]
            result[label] = []
        else:
            result[label].append(line.split("|"))
    return result


def audit():
    extracted, chunked = BACKEND / "extracted", BACKEND / "chunked"
    pdf = BACKEND / "data/Machine_Learning_Essentials.pdf"
    sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
    source_pages = {p["pdf_page"]: p for p in rows(chunked / "source_pages.jsonl")}
    records = rows(chunked / "records.jsonl")
    segments = rows(chunked / "segments.jsonl")
    assert len(records) == 162 and len({r["id"] for r in records}) == 162
    assert len(segments) == 177 and len({s["id"] for s in segments}) == 177
    parents = {r["id"]: r for r in records}
    catalogs = {
        "table": ("tables/tables.json",),
        "figure": ("figures/verified_figures.json",),
        "formula": ("formulas/numbered_formulas.json", "formulas/prose_relations.json"),
        "worked_example": ("formulas/worked_examples.json",),
    }
    extracted_sources = {
        (kind, item.get("label") or item["title"]): item
        for kind, paths in catalogs.items() for path in paths for item in load(extracted / path)
    }
    by_parent, block_use = defaultdict(list), defaultdict(list)
    tok = Tokenizer.from_file(str(BACKEND / "data/minilm_tokenizer.json"))
    tok.no_truncation()
    tok.no_padding()
    for s in segments:
        parent = parents[s["original_record_id"]]
        assert all(s[k] == parent[k] for k in TEXT_FIELDS)
        assert 0 <= s["start"] <= s["core_start"] < s["end"] <= len(parent["text"])
        assert s["text"] == parent["text"][s["start"]:s["end"]]
        actual_size = len(tok.encode(s["text"]).ids)
        assert actual_size == s["word_pieces"] <= 256
        assert s["id"] == stable("segment", sha, parent["id"], s["start"], s["core_start"], s["end"])
        by_parent[parent["id"]].append(s)

    typography, exclusions, text_items, status = [], [], [], []
    extracted_blocks, section_at, headings = {}, {}, {}
    with pymupdf.open(pdf) as document:
        assert len(document) == len(source_pages) == 48
        active = ""
        for n, page in enumerate(document, 1):
            origin = load(extracted / "text" / f"page-{n:02}.json")
            parsed = [(list(b[:4]), b[4].strip()) for b in page.get_text("blocks", sort=True)
                      if b[6] == 0 and b[4].strip()]
            assert parsed == [(b["bbox"], b["text"]) for b in origin["blocks"]]
            assert page.get_text(sort=True) == origin["text"]
            archived = source_pages[n]
            printed = None if n == 1 else page.get_label()
            assert archived["printed_page_label"] == origin["printed_page_label"] == printed
            assert parsed == [(b["bbox"], b["text"]) for b in archived["blocks"]]
            source_headings = {}
            for element in page.get_text("dict")["blocks"]:
                lines = element.get("lines", [])
                display_lines = ["".join(span["text"] for span in line["spans"]).strip() for line in lines]
                heading = " ".join(display_lines)
                if n >= 5 and re.fullmatch(r"(?:[1-9]|A)\.\d+ .+", heading) and any(
                    span["size"] > 11 for line in lines for span in line["spans"]
                ):
                    source_headings[round(element["bbox"][1], 3)] = heading
                    headings[heading.split()[0]] = heading
                for line, display in zip(lines, display_lines, strict=True):
                    spans = line["spans"]
                    if n in (6, 16, 19) and any(s["flags"] & 1 for s in spans):
                        typography.append({"pdf_page": n, "text": display,
                                           "superscript_spans": [s["text"] for s in spans if s["flags"] & 1]})
            if n in CHAPTER:
                active = CHAPTER[n]
            if n <= 4:
                active = TITLES[n - 1]
            for index, (bbox, text) in enumerate(parsed):
                if round(bbox[1], 3) in source_headings:
                    active = source_headings[round(bbox[1], 3)]
                section_at[n, index] = active
                extracted_blocks[n, index] = (bbox, text)
                if archived["blocks"][index]["role"] == "page_furniture":
                    lines = text.splitlines()
                    assert printed in lines
                    remainder = [line for line in lines if line != printed]
                    assert not remainder or (
                        len(remainder) == 1 and remainder[0] == remainder[0].upper()
                        and (remainder[0] == "CONTENTS" or remainder[0].startswith("CHAPTER ")
                             or re.match(r"^\d+\.\d+ ", remainder[0]))
                    )
                    assert bbox[1] < 38 or (bbox[1] > 650 and not remainder)
                    exclusions.append({"pdf_page": n, "printed_page": printed, "text": text,
                                       "status": "PASS", "reason": "Running header/folio only"})

        for r in records:
            n = r["pdf_page"]
            assert r["printed_page_label"] == source_pages[n]["printed_page_label"]
            children = sorted(by_parent[r["id"]], key=lambda s: s["core_start"])
            assert children and children[0]["core_start"] == 0 and children[-1]["end"] == len(r["text"])
            assert all(a["end"] == b["core_start"] for a, b in zip(children, children[1:]))
            joined = "".join(child["text"][child["core_start"] - child["start"]:] for child in children)
            assert joined == r["text"]
            expected_meta = {k: r[k] for k in TEXT_FIELDS}
            expected_citation_type = "formula" if r["content_type"] == "worked_example" else r["content_type"]
            assert r["citation_type"] == expected_citation_type
            assert bool(r["label"]) == (r["content_type"] in {"table", "figure"})
            block_refs = r["source_blocks"]
            assert block_refs
            parts = []
            for ref in block_refs:
                key = (n, ref["index"])
                bbox, text = extracted_blocks[key]
                assert bbox == ref["bbox"] and 0 <= ref["start"] < ref["end"] <= len(text)
                parts.append(text[ref["start"]:ref["end"]])
                block_use[key].append((ref["start"], ref["end"]))
            if r["content_type"] == "text":
                assert "\n\n".join(parts) == r["text"]
                assert all(section_at[n, ref["index"]] == r["section"] for ref in block_refs)
                assert r["id"] == stable("record", sha, expected_meta, block_refs, r["text"])
                flagged = [
                    {"actual": prev, "expected": correct, "prose_prefix": prefix}
                    for prefix, (prev, correct) in TEXT_TYPOGRAPHY.items()
                    if n == 19 and any(p.startswith(prefix) and prev in p for p in parts)
                ]
                text_items.append({"record_id": r["id"], "pdf_page": n, "section": r["section"],
                    "segment_ids": [c["id"] for c in children], "status": "FAIL" if flagged else "PASS",
                    "typography": flagged})
            else:
                assert len(children) == 1
                src = r["source"]
                assert all(src[k] == r[k] for k in ("pdf_page", "printed_page_label", "section"))
                name = src.get("label") or src["title"]
                assert src == extracted_sources.pop((r["content_type"], name))
                assert r["id"] == stable("record", sha, expected_meta, name, r["text"])
                if r["content_type"] in {"figure", "table"}:
                    section_number = name.split()[1].rsplit(".", 1)[0]
                    assert r["section"] == headings[section_number] and r["label"] == name
                    assert src["caption"] in r["text"]
                    caption_source = flatten(document[n-1].get_text(clip=pymupdf.Rect(src["caption_bbox"]) + (-0.1, -0.1, 0.1, 0.1)))
                    raw_caption = re.sub(r"[\s\-]+", "", caption_source)
                    reviewed_caption = re.sub(r"[\s\-]+", "", f"{name}. {src['caption']}")
                    assert raw_caption == reviewed_caption, name
                elif r["content_type"] == "worked_example":
                    assert r["section"] == section_at[n, block_refs[0]["index"]]
                else:
                    assert r["section"] == section_at[n, block_refs[0]["index"]]

        assert not extracted_sources
        furniture_keys = {(p["pdf_page"], b["index"]) for p in source_pages.values()
                          for b in p["blocks"] if b["role"] == "page_furniture"}
        assert len(exclusions) == 47 and len(extracted_blocks) == 771
        for key, (_, text) in extracted_blocks.items():
            intervals = sorted(block_use[key])
            if key in furniture_keys:
                assert not intervals
                continue
            assert intervals and intervals[0][0] == 0 and intervals[-1][1] == len(text)
            assert all(a[1] == b[0] for a, b in zip(intervals, intervals[1:]))

        expected_tables = table_reference()
        assert len(expected_tables) == 15
        for t in (r for r in records if r["content_type"] == "table"):
            source, label = t["source"], t["label"]
            expected = expected_tables.pop(label)
            actual = [source["headers"], *source["rows"]]
            assert [len(row) for row in actual] == [len(row) for row in expected]
            mismatches = [
                {"row": y, "column": x, "actual": a, "expected": e}
                for y, (actual_row, expected_row) in enumerate(zip(actual, expected), 0)
                for x, (a, e) in enumerate(zip(actual_row, expected_row), 1) if a != e
            ]
            table_lines = [" | ".join(row) for row in actual]
            cursor = 0
            for line in table_lines:
                cursor = t["text"].index(line, cursor) + len(line)
            if label == "Table 5.3.1":
                assert source["axis_labels"] == {"columns": "Predicted", "rows": "Actual"}
                assert "columns: Predicted" in t["text"] and "rows: Actual" in t["text"]
            status.append({"kind": "table", "label": label, "pdf_page": t["pdf_page"],
                           "status": "FAIL" if mismatches else "PASS", "cells_checked": sum(map(len, expected)),
                           "cell_mismatches": mismatches})
        assert not expected_tables

        for f in (r for r in records if r["content_type"] == "figure"):
            label = f["label"].split()[1]
            page, checks = FIGURES[label]
            assert page == f["pdf_page"]
            for field in ("description", "axes", "labels_and_legend", "relationships"):
                value = f["source"][field]
                assert all(part in f["text"] for part in (value if isinstance(value, list) else [value]))
            missing = [term for term in checks if term not in f["text"]]
            assert not missing, (f["label"], missing)
            status.append({"kind": "figure", "label": f["label"], "pdf_page": page,
                           "status": "NEEDS MANUAL REVIEW" if label in REVIEW_NOTES else "PASS",
                           "visually_checked": checks, "unresolved": REVIEW_NOTES.get(label, "")})

        for r in (r for r in records if r["content_type"] == "formula"):
            source = r["source"]
            name = source["label"]
            page, formula = MATH[name]
            assert r["pdf_page"] == page and source["formula"] == formula and formula in r["text"]
            assert source["explanation"] in r["text"]
            assert all(b["text"] in r["text"] or (b["bbox"], b["text"]) in extracted_blocks.values()
                       for b in source["raw_blocks"])
            original = document[page-1].get_text()
            if name[0].isdigit():
                assert f"({name})" in original
            else:
                assert name.split(" and ")[0] in original
            status.append({"kind": "numbered formula" if name[0].isdigit() else "prose relation",
                           "label": name, "pdf_page": page, "status": "PASS", "verified_expression": formula})

        for r in (r for r in records if r["content_type"] == "worked_example"):
            source = r["source"]
            title = source["title"]
            page, values = WORK[title]
            assert r["pdf_page"] == page and len(r["source_blocks"]) == 2
            title_index, body_index = [ref["index"] for ref in r["source_blocks"]]
            assert extracted_blocks[page, title_index][1] == f"Worked Example: {title}"
            assert extracted_blocks[page, body_index][1] == source["text"]
            assert source["text"] in r["text"] and all(v in flatten(r["text"]) for v in values)
            if page == 16:
                assert "40 + 2.1 × area (m²) − 1.5 × age (years)" in r["text"]
                assert 40 + 2.1 * 100 - 1.5 * 20 == 220
            status.append({"kind": "worked example", "label": title, "pdf_page": page,
                           "status": "FAIL" if page == 16 else "PASS",
                           "source_values_checked": values,
                           "issue": "Worked prose renders 100 m² as 100 m2; added formula and unit field are correct." if page == 16 else ""})

    assert len(text_items) == 112
    assert Counter(s["kind"] for s in status) == {
        "table": 15, "figure": 18, "numbered formula": 4, "prose relation": 3, "worked example": 10,
    }
    return {
        "status": "FAIL" if any(item["status"] == "FAIL" for item in status + text_items) else "PASS",
        "source_pdf_sha256": sha, "pdf_pages": 48, "complete_records": len(records), "searchable_segments": len(segments),
        "text_record_status": dict(Counter(item["status"] for item in text_items)),
        "structured_status": dict(Counter(item["status"] for item in status)),
        "table_cells_checked": sum(item.get("cells_checked", 0) for item in status),
        "content_source_blocks": len(extracted_blocks) - len(exclusions),
        "uncovered_content_blocks": 0, "metadata_and_parent_checks": len(segments),
        "excluded_headers_and_folios": exclusions, "source_superscript_evidence": typography,
        "structured_records": status, "text_records": text_items,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    result = audit()
    with parser.parse_args().output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in result.items() if not isinstance(v, list)}, indent=2))
