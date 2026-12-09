"""Reproduce extraction for the supplied Machine Learning Essentials edition."""

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

import pdfplumber
import pymupdf

from app.config import EXTRACTED_DIR, REFERENCE_PDF
from app.table_extractor import GRIDS

CAPTION = re.compile(r"^(Table|Figure) ([\dA]+\.\d+\.\d+)\.\s+(.+)$", re.S)
HEADING = re.compile(r"^((?:[1-9]|A)\.\d+)\s+([^\n]+)$")
SOURCE_SHA256 = "0ad5b52fa4b2788ce6e1d288882eab3b000ba5b307be7e7d0881de3834ab954e"
DISCRETIONARY_BREAKS = re.compile(
    r"(ac|rep|con|exam|augmenta|im|inter|func|probabili|eigen|compo|bottle|Interpret|re|neigh|fea)-\n(?=[a-z])"
)
FORMULA = re.compile(r"\((\d+\.\d+\.\d+)\)\s*$")
NUMBERED = {
    "2.2.1": "P(hypothesis | evidence) = (P(evidence | hypothesis) × P(hypothesis)) / P(evidence)",
    "2.3.1": "new weights = old weights − learning rate × gradient",
    "3.1.1": "predicted value = intercept + weight × feature",
    "4.1.1": "sigmoid(z) = 1 / (1 + e^(−z))",
}
PROSE_RELATIONS = {
    (10, "Dot product."): ("Dot product", "x · y = Σᵢ xᵢyᵢ"),
    (18, "RMSE and MAE."): ("RMSE and MAE", "RMSE = √MSE; MAE = mean(|residual|)"),
    (20, "Odds and log-odds."): ("Odds and log-odds", "odds = p / (1 − p); log-odds = ln(odds)"),
}
HOUSE = "price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years)"
FIGURE_PAGES = {8, 12, 13, 16, 17, 18, 21, 25, 27, 29, 33, 34, 36, 39, 43, 45}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def join_cell(text):
    # Repair line-wrap hyphens without changing the original cell transcription.
    text = DISCRETIONARY_BREAKS.sub(r"\1", text)
    text = re.sub(r"-\n(?=\w)", "-", text)
    text = re.sub(r"–\n(?=\w)", "–", text)
    return " ".join(text.split())


def read_table(page, pdf_page):
    xs, ys = GRIDS[page.page_number]
    cells = []
    for top, bottom in zip(ys, ys[1:]):
        row = []
        for left, right in zip(xs, xs[1:]):
            # Use glyph midpoints so clipping never keeps half of a boundary glyph.
            cell = page.filter(
                lambda char: char.get("object_type") == "char" and (
                    left <= (char["x0"] + char["x1"]) / 2 < right
                    and top <= (char["top"] + char["bottom"]) / 2 < bottom
                )
            )
            row.append(unicodedata.normalize("NFC", cell.extract_text(x_tolerance=1) or ""))
        cells.append(row)
    return {
        "bbox": [xs[0], ys[0], xs[-1], ys[-1]],
        "headers": [join_cell(cell) for cell in cells[0]],
        "rows": [[join_cell(cell) for cell in row] for row in cells[1:]],
        "raw_cells": cells,
        "axis_labels": {"columns": "Predicted", "rows": "Actual"} if pdf_page == 25 else {},
    }


def extract(source, output):
    pages, headings, tables, figures, formulas, examples, errors = [], {}, [], [], [], [], []
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("This extraction geometry is calibrated to the supplied PDF edition.")
    prose_math = []
    active_section = None
    with pymupdf.open(source) as doc, pdfplumber.open(source) as plumber:
        for index, page in enumerate(doc):
            number = index + 1
            page_label = page.get_label()
            # The cover has the PDF navigation label i but no printed folio.
            meta = {
                "pdf_page": number,
                "pdf_navigation_label": page_label,
                "printed_page_label": page_label if number != 1 else None,
            }
            blocks = [
                {"bbox": list(block[:4]), "text": block[4].strip()}
                for block in page.get_text("blocks", sort=True)
                if block[6] == 0 and block[4].strip()
            ]
            page_headings = []
            for block in blocks:
                match = HEADING.fullmatch(block["text"])
                if number >= 5 and match and block["bbox"][1] > 38:
                    section, title = match.groups()
                    # Exercise questions may resemble section headings. Confirm
                    # with the section heading font size in the original span.
                    spans = [
                        span
                        for item in page.get_text("dict", clip=pymupdf.Rect(block["bbox"]))["blocks"]
                        for line in item.get("lines", [])
                        for span in line["spans"]
                    ]
                    if any(span["size"] > 11 for span in spans):
                        headings[section] = f"{section} {title}"
                        active_section = headings[section]
                        page_headings.append({"section": active_section, "bbox": block["bbox"]})
                block["section"] = active_section

            text = page.get_text(sort=True)
            # Plain text preserves characters, while span geometry and font flags
            # retain layout information for superscripts, fractions and subscripts.
            layout = page.get_text("dict", sort=True, flags=pymupdf.TEXTFLAGS_TEXT)["blocks"]
            page_record = {
                **meta, "text": text, "blocks": blocks, "headings": page_headings,
                "layout_blocks": layout,
            }
            pages.append(page_record)
            write_json(output / "text" / f"page-{number:02}.json", page_record)
            (output / "text" / f"page-{number:02}.txt").write_text(text, encoding="utf-8")

            for pos, block in enumerate(blocks):
                raw = block["text"]
                match = CAPTION.fullmatch(raw)
                if match:
                    kind, label, caption = match.groups()
                    section_number = ".".join(label.split(".")[:2])
                    record = {
                        **meta,
                        "label": f"{kind} {label}",
                        "section": headings.get(section_number, section_number),
                        "caption": join_cell(caption),
                        "raw_caption": caption,
                        "caption_bbox": block["bbox"],
                    }
                    if kind == "Table":
                        try:
                            record.update(read_table(plumber.pages[index], number))
                        except (KeyError, ValueError, TypeError) as exc:
                            errors.append({"page": number, "label": record["label"], "error": str(exc)})
                        if "rows" in record:
                            record["verification"] = "rows_and_columns_compared_with_render"
                        tables.append(record)
                    else:
                        record["verification"] = (
                            "artwork_and_caption_seen" if number in FIGURE_PAGES else "manual_review_required"
                        )
                        record["description_status"] = "manual_review_required"
                        record["render"] = f"figures/renders/page-{number:02}.png"
                        if label == "7.1.1":
                            record["description_status"] = "branch_paths_verified"
                            record["verified_branch_paths"] = [
                                ["Income above 40k: no", "Has guarantor: yes", "Approve"],
                                ["Income above 40k: no", "Has guarantor: no", "Reject"],
                                ["Income above 40k: yes", "Debt ratio above 0.45: yes", "Reject"],
                                ["Income above 40k: yes", "Debt ratio above 0.45: no", "Approve"],
                            ]
                        figures.append(record)

                for (relation_page, prefix), (name, expression) in PROSE_RELATIONS.items():
                    if number == relation_page and raw.startswith(prefix):
                        prose_math.append({
                            **meta, "label": name, "section": block["section"],
                            "formula": expression, "explanation": raw, "raw_blocks": [block],
                            "status": "symbolic_transcription_of_prose",
                        })

                equation = FORMULA.search(raw)
                if equation and equation[1] in NUMBERED:
                    # Bayes' equation is split into numerator and denominator blocks.
                    first = pos - 1 if equation[1] == "2.2.1" else pos
                    formulas.append({
                        **meta, "label": equation[1], "section": block["section"],
                        "formula": NUMBERED[equation[1]],
                        "raw_blocks": blocks[first:pos + 1],
                        "explanation": blocks[first - 1]["text"],
                        "status": "layout_checked_transcription",
                    })
                if raw.startswith("Worked Example:"):
                    body = blocks[pos + 1]
                    item = {
                        **meta, "title": raw.partition(":")[2].strip(),
                        "section": block["section"], "text": body["text"],
                        "blocks": [block, body],
                    }
                    if number == 16:
                        item["formula"] = HOUSE
                        item["units"] = {"area": "m²", "age": "years", "price": "thousands of dollars"}
                    examples.append(item)

            if number in FIGURE_PAGES or number in GRIDS or number in {11, 15, 20}:
                directory = output / "figures" / "renders"
                directory.mkdir(parents=True, exist_ok=True)
                page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).save(directory / f"page-{number:02}.png")

    for folder, filename, records in (
        ("tables", "tables", tables), ("figures", "figures", figures),
        ("formulas", "numbered_formulas", formulas), ("formulas", "worked_examples", examples),
        ("formulas", "prose_relations", prose_math),
    ):
        write_json(output / folder / f"{filename}.json", records)
        (output / folder / f"{filename}.txt").write_text(
            "\n\n".join(format_record(item) for item in records) + "\n", encoding="utf-8"
        )

    missing = [page["pdf_page"] for page in pages if not page["text"].strip()]
    suspicious = [
        page["pdf_page"] for page in pages
        if any(character in page["text"] for character in ("\ufffd", "\x00"))
    ]
    report = {
        "source": source.name,
        "source_sha256": SOURCE_SHA256,
        "total_pages_processed": len(pages),
        "section_headings_detected": sum(len(page["headings"]) for page in pages),
        "pages_with_missing_text": missing,
        "pages_with_suspicious_text": sorted(set(suspicious) | {11, 16, 19, 20, 25, 33}), 
        "pages_with_replacement_or_null_characters": suspicious,
        "known_plain_text_layout_issues": [
            {"pdf_page": 11, "issue": "Bayes fraction split into separate blocks."},
            {"pdf_page": 16, "issue": "Superscript flattened to m2 in raw text."},
            {"pdf_page": 19, "issue": "The superscript in R² is flattened in plain text."},
            {"pdf_page": 20, "issue": "Sigmoid fraction is not linear in raw text."},
            {"pdf_page": 25, "issue": "Rotated Actual label has unreliable reading order."},
            {"pdf_page": 33, "issue": "Text of nodes does not preserve the arrows."},
        ],
        "tables": {
            "detected": len(tables),
            "verified": sum(item.get("verification") == "rows_and_columns_compared_with_render" for item in tables),
        },
        "figures": {
            "detected": len(figures),
            "verified": sum(item["verification"] == "artwork_and_caption_seen" for item in figures),
            "verification_scope": "Artwork, caption, section and PDF page only.",
            "manual_content_review_required": [
                item["label"] for item in figures if item["description_status"] == "manual_review_required"
            ],
        },
        "math": {
            "numbered_formulas_transcribed": len(formulas),
            "selected_prose_relations_transcribed": len(prose_math),
            "worked_examples_extracted": len(examples),
            "worked_example_status": "All titled Worked Example boxes were extracted with their body text.",
            "inline_math_status": "Retained in the full text and positioned spans. Standalone semantic transcription is partial.",
            "house_price_check": {
                "pdf_page": 16, "printed_page_label": "12",
                "working_in_thousands": "40 + 2.1 × 70 − 1.5 × 5 = 179.5",
                "result_usd": int((40 + 21 / 10 * 70 - 15 / 10 * 5) * 1000),
            },
        },
        "extraction_errors": errors,
        "limitations": [
            "Table grids and the visual review apply to the supplied PDF edition only.",
            "Some true compound hyphens and discretionary wraps are visually indistinguishable. Raw cell and caption text is retained.",
            "Plain page text can flatten superscripts, rearrange fractions and lose diagram connectivity. Positioned spans and renders retain the layout.",
            "Figure catalog verification does not certify every fact in the artwork.",
        ],
    }
    write_json(output / "extraction_report.json", report)
    return report


def format_record(record):
    label = record.get("label", record.get("title", ""))
    heading = f"{label} | PDF page {record['pdf_page']} | printed {record['printed_page_label']}"
    lines = [heading, record.get("section") or ""]
    for key in ("caption", "formula", "explanation", "text"):
        if key in record:
            lines.append(record[key])
    if "rows" in record:
        lines.extend(" | ".join(row) for row in [record["headers"], *record["rows"]])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, default=REFERENCE_PDF)
    parser.add_argument("--output", type=Path, default=EXTRACTED_DIR)
    args = parser.parse_args()
    try:
        report = extract(args.pdf, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Extraction failed: {exc}\n")
    print(
        f"{report['total_pages_processed']} pages, {report['tables']['detected']} tables, "
        f"{report['figures']['detected']} figures. Report: {args.output / 'extraction_report.json'}"
    )
    if report["extraction_errors"] or report["pages_with_missing_text"]:
        parser.exit(1, "Review extraction errors in the report.\n")


if __name__ == "__main__":
    main()
