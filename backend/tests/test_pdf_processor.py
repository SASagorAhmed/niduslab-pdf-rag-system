import json
import pytest

from app.config import REFERENCE_PDF
from app.pdf_processor import extract


@pytest.fixture(scope="module")
def extraction(tmp_path_factory):
    output = tmp_path_factory.mktemp("extracted")
    return output, extract(REFERENCE_PDF, output)


def read_json(output, name):
    return json.loads((output / name).read_text(encoding="utf-8"))


def test_page_coverage_and_metadata(extraction):
    output, report = extraction
    assert report["total_pages_processed"] == 48
    assert report["pages_with_missing_text"] == []
    assert report["extraction_errors"] == []
    pages = [read_json(output, f"text/page-{number:02}.json") for number in range(1, 49)]
    assert [page["pdf_page"] for page in pages] == list(range(1, 49))
    assert all(page["text"].strip() and page["blocks"] and page["layout_blocks"] for page in pages)
    assert [page["printed_page_label"] for page in pages[:5]] == [None, "ii", "iii", "iv", "1"]
    assert pages[32]["printed_page_label"] == "29"
    assert pages[46]["printed_page_label"] == "43"
    assert pages[32]["headings"][0]["section"] == "7.1 Decision Trees"
    assert (output / "text/page-33.txt").read_text(encoding="utf-8") == pages[32]["text"]


def test_table_integrity_and_wrapped_cells(extraction):
    output, report = extraction
    tables = read_json(output, "tables/tables.json")
    assert report["tables"] == {"detected": 15, "verified": 15}
    assert len({entry["label"] for entry in tables}) == 15
    assert [(len(x["rows"]), len(x["headers"])) for x in tables] == [
        (5, 6), (4, 4), (5, 4), (5, 4), (6, 3), (2, 3), (5, 3), (3, 4),
        (4, 3), (6, 3), (5, 3), (3, 3), (5, 3), (5, 4), (8, 5),
    ]
    assert all(
        len(row) == len(table["headers"]) and all(row)
        for table in tables for row in table["rows"]
    )
    by_label = {table["label"]: table for table in tables}
    appendix = by_label["Table A.1.1"]
    assert appendix["pdf_page"] == 47
    assert appendix["headers"][3] == "Scales to big data"
    assert [row[0] for row in appendix["rows"] if row[3] == "slow"] == [
        "k-nearest neighbours", "Kernel SVM"
    ]
    assert appendix["rows"][1][4] == "small, low-dimensional data"
    assert by_label["Table 3.5.1"]["rows"][2] == ["Sets weights exactly to zero", "no", "no", "yes"]
    assert by_label["Table 5.3.1"]["axis_labels"] == {"rows": "Actual", "columns": "Predicted"}
    assert by_label["Table 8.2.1"]["rows"][1][1] == "−1 to 1"


def test_figures_and_review_status(extraction):
    output, report = extraction
    figures = read_json(output, "figures/figures.json")
    assert report["figures"]["verified"] == 18
    assert len({item["label"] for item in figures}) == 18
    assert len(report["figures"]["manual_content_review_required"]) == 17
    assert all(item["caption"] and item["section"] and (output / item["render"]).is_file() for item in figures)
    loan = next(item for item in figures if item["label"] == "Figure 7.1.1")
    assert loan["pdf_page"] == 33
    assert loan["verified_branch_paths"][2] == [
        "Income above 40k: yes", "Debt ratio above 0.45: yes", "Reject"
    ]


def test_math_integrity(extraction):
    output, report = extraction
    formulas = read_json(output, "formulas/numbered_formulas.json")
    assert {item["label"] for item in formulas} == {"2.2.1", "2.3.1", "3.1.1", "4.1.1"}
    assert all(item["explanation"] and item["raw_blocks"] for item in formulas)
    assert len(formulas[0]["raw_blocks"]) == 2
    assert "/ P(evidence)" in formulas[0]["formula"]
    assert len(read_json(output, "formulas/prose_relations.json")) == 3
    examples = read_json(output, "formulas/worked_examples.json")
    assert len(examples) == 10
    house = next(item for item in examples if item["pdf_page"] == 16)
    assert "2.1 × area (m²) − 1.5 × age (years)" in house["formula"]
    assert "220 thousand" in house["text"]
    assert report["math"]["house_price_check"]["result_usd"] == 179500


def test_different_edition_rejected(tmp_path):
    other = tmp_path / "other.pdf"
    other.write_bytes(b"not the reference PDF")
    output = tmp_path / "extracted"
    with pytest.raises(ValueError, match="supplied PDF edition"):
        extract(other, output)
    assert not output.exists()


def test_phase4_figure_inventory_and_metadata(extraction):
    from app.figure_verification import compile_verification

    output, _ = extraction
    before = read_json(output, "figures/figures.json")
    verified, report = compile_verification(output)
    assert len(verified) == 18
    for original, figure in zip(before, verified, strict=True):
        for key in ("label", "caption", "pdf_page", "printed_page_label", "section"):
            assert figure[key] == original[key]
        assert figure["description"].strip()
        assert figure["labels_and_legend"]
        assert figure["verification"] == "visually_verified"
    assert {name: audit["complete"] for name, audit in report["source_metadata_audit"].items()} == {
        "figures": 18, "tables": 15, "numbered_formulas": 4, "worked_examples": 10,
    }
    assert all(not audit["issues"] for audit in report["source_metadata_audit"].values())
    assert read_json(output, "figures/figures.json") == before


def test_phase4_preserves_branches_numbers_and_review_notes(extraction):
    from app.figure_verification import compile_verification, format_figure

    output, _ = extraction
    verified, report = compile_verification(output)
    figures = {record["label"]: record for record in verified}
    original = read_json(output, "figures/figures.json")
    loan = next(record for record in original if record["label"] == "Figure 7.1.1")
    assert figures["Figure 7.1.1"]["verified_branch_paths"] == loan["verified_branch_paths"]
    roc_text = format_figure(figures["Figure 5.3.1"])
    assert all(term in roc_text for term in ("AUC = 0.95", "AUC = 0.86", "False positive rate"))
    assert "Figure 5.5.1" in report["figures"]["manual_content_review_required"]
    assert "Figure 7.1.1" not in report["figures"]["manual_content_review_required"]


def test_metadata_audit_reports_unmatched_printed_page(extraction):
    from app.figure_verification import source_audit

    output, _ = extraction
    table = read_json(output, "tables/tables.json")[0]
    page = read_json(output, "text/page-06.json")
    table["printed_page_label"] = "6"
    result = source_audit([table], {6: page}, {table["section"]}, 1, "label", ("caption",))
    assert result["complete"] == 0
    assert "printed_page_label" in result["issues"][0]["issues"][0]


def test_phase5_chunking_preserves_content_and_is_reproducible(extraction, tmp_path):
    from app.chunker import build
    from app.figure_verification import compile_verification
    from app.pdf_processor import write_json

    source, _ = extraction
    figures, phase4 = compile_verification(source)
    write_json(source / "figures" / "verified_figures.json", figures)
    write_json(source / "phase4_extraction_report.json", phase4)
    first = tmp_path / "first"
    other = tmp_path / "other"
    report = build(source, first)
    assert build(source, other) == report
    for path in first.iterdir():
        assert path.read_bytes() == (other / path.name).read_bytes()

    assert report["verification"]["uncovered_source_blocks"] == 0
    assert report["verification"]["uncovered_record_characters"] == 0
    assert report["verification"]["source_blocks"] == 771
    for kind, expected in (("figure", 18), ("table", 15), ("formula", 7), ("worked_example", 10)):
        assert report["original_records_by_content_type"][kind] == expected
        assert report["segments_by_content_type"][kind] == expected

    records = [json.loads(line) for line in (first / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    segments = [json.loads(line) for line in (first / "segments.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(segment["word_pieces"] <= 256 for segment in segments)
    table = next(record for record in records if record["label"] == "Table A.1.1")
    linked = [segment for segment in segments if segment["original_record_id"] == table["id"]]
    assert len(linked) == 1 and linked[0]["text"] == table["text"]
    assert "k-nearest neighbours | medium | yes | slow" in linked[0]["text"]
    assert linked[0]["printed_page_label"] == "43" and linked[0]["pdf_page"] == 47
    assert report["prose_segments_with_overlap"] > 0


def test_phase5_exact_wordpiece_boundary_and_overflow():
    from app.chunker import load_tokenizer, segment_record

    tokenizer = load_tokenizer()
    record = {
        "id": "boundary-test", "pdf_page": 5, "printed_page_label": "1",
        "section": "Test", "label": "", "content_type": "text", "citation_type": "text",
        "text": " ".join(["word"] * 254),
    }
    whole = list(segment_record(record, tokenizer))
    assert len(whole) == 1 and whole[0]["word_pieces"] == 256
    record["text"] += " word"
    split = list(segment_record(record, tokenizer))
    assert len(split) == 2
    assert "".join(item["text"][item["core_start"] - item["start"]:] for item in split) == record["text"]
    assert split[1]["start"] < split[1]["core_start"]
    record["content_type"] = "formula"
    with pytest.raises(ValueError, match="Structured record exceeds"):
        list(segment_record(record, tokenizer))
