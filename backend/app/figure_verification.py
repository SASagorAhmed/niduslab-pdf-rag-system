"""Combine visual figure annotations with the Phase 3 source records."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from app.config import EXTRACTED_DIR, REFERENCE_PDF
from app.pdf_processor import SOURCE_SHA256, write_json

ANNOTATIONS = REFERENCE_PDF.with_name("figure_annotations.json")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_audit(records, pages, headings, expected, id_field, extra_fields):
    issues = []
    ids = set()
    incomplete = 0
    for record in records:
        current = []
        identifier = record.get(id_field)
        if not identifier or identifier in ids:
            current.append("Missing or duplicate source identifier.")
        ids.add(identifier)
        page = pages.get(record.get("pdf_page"))
        if page is None:
            current.append("Missing or invalid PDF viewer page.")
        else:
            for key in ("pdf_navigation_label", "printed_page_label"):
                if key not in record or record[key] != page[key]:
                    current.append(f"{key} disagrees with the page record.")
        if record.get("section") not in headings:
            current.append("Section is missing or absent from the extracted headings.")
        for key in extra_fields:
            if not record.get(key):
                current.append(f"Missing {key}.")
        if current:
            incomplete += 1
            issues.append({"record": identifier, "issues": current})
    if len(records) != expected:
        issues.append({"record": None, "issues": [f"Expected {expected} records, found {len(records)}."]})
    return {"expected": expected, "found": len(records),
            "complete": len(records) - incomplete, "issues": issues}


def compile_verification(extracted):
    original_report = read_json(extracted / "extraction_report.json")
    if original_report["source_sha256"] != SOURCE_SHA256:
        raise ValueError("The annotations apply to the visually reviewed reference PDF edition.")
    pages = {
        page: read_json(extracted / "text" / f"page-{page:02}.json")
        for page in range(1, original_report["total_pages_processed"] + 1)
    }
    headings = {item["section"] for page in pages.values() for item in page["headings"]}
    figures = read_json(extracted / "figures" / "figures.json")
    annotations = read_json(ANNOTATIONS)
    if len(figures) != 18 or {item["label"] for item in figures} != annotations.keys():
        raise ValueError("The figure inventory does not match the 18 reviewed annotations.")

    audits = {}
    for name, filename, expected, id_field, fields in (
        ("figures", "figures/figures.json", 18, "label", ("caption", "caption_bbox", "render")),
        ("tables", "tables/tables.json", 15, "label", ("caption", "caption_bbox", "bbox")),
        ("numbered_formulas", "formulas/numbered_formulas.json", 4, "label", ("raw_blocks", "explanation")),
        ("worked_examples", "formulas/worked_examples.json", 10, "title", ("blocks", "text")),
    ):
        records = figures if name == "figures" else read_json(extracted / filename)
        audits[name] = source_audit(records, pages, headings, expected, id_field, fields)
    if audits["figures"]["issues"]:
        raise ValueError(f"Figure source metadata audit failed: {audits['figures']['issues']}")

    verified = []
    for figure in figures:
        annotation = annotations[figure["label"]]
        if not annotation["description"].strip() or not annotation["labels_and_legend"]:
            raise ValueError(f"Missing visual annotation for {figure['label']}")
        verified.append({
            **figure,
            **annotation,
            "phase3_verification": figure["verification"],
            "phase3_description_status": figure["description_status"],
            "verification": "visually_verified",
            "description_status": "verified_with_notes" if annotation["manual_review"] else "verified",
        })

    report = deepcopy(original_report)
    report["phase"] = 4
    report["prior_report"] = "extraction_report.json"
    report["source_metadata_audit"] = audits
    report["figures"].update({
        "verified": len(verified),
        "searchable_descriptions": len(verified),
        "verification_scope": "Artwork and source metadata, with visually checked descriptions, labels, axes and relationships as applicable.",
        "verified_records": "figures/verified_figures.json",
        "manual_content_review_required": [
            item["label"] for item in verified if item["manual_review"]
        ],
        "unresolved_details": [
            {"label": item["label"], "details": item["manual_review"]}
            for item in verified if item["manual_review"]
        ],
    })
    return verified, report


def format_figure(figure):
    text = [
        f"{figure['label']} | PDF page {figure['pdf_page']} | printed {figure['printed_page_label']}",
        figure["section"], figure["caption"], figure["description"],
    ]
    for field in ("labels_and_legend", "axes", "relationships", "manual_review"):
        if figure[field]:
            text.append(f"{field.replace('_', ' ').capitalize()}: " + " | ".join(figure[field]))
    text.extend(" → ".join(path) for path in figure.get("verified_branch_paths", []))
    return "\n".join(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, default=EXTRACTED_DIR)
    args = parser.parse_args()
    records, report = compile_verification(args.extracted)
    write_json(args.extracted / "figures" / "verified_figures.json", records)
    (args.extracted / "figures" / "verified_figures.txt").write_text(
        "\n\n".join(format_figure(record) for record in records) + "\n", encoding="utf-8"
    )
    write_json(args.extracted / "phase4_extraction_report.json", report)
    print(f"{len(records)}/18 figures visually verified.")
    for name, audit in report["source_metadata_audit"].items():
        print(f"{name}: {audit['complete']}/{audit['expected']} source metadata complete.")
    if any(audit["issues"] for audit in report["source_metadata_audit"].values()):
        parser.exit(1, "Review the source metadata audit.\n")


if __name__ == "__main__":
    main()
