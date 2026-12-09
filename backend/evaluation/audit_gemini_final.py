"""Independently check saved Phase 9 responses against the active v2 records."""

import json
import sys
from collections import Counter
from pathlib import Path

import pymupdf

from app.answer_generator import UNKNOWN, approximate_percentages, normalize, numbers
from app.config import ACTIVE_CHUNKED_DIR, REFERENCE_PDF
from app.embeddings import read_jsonl
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import resolve_gold

CRITICAL = {"O05", "O08", "H01", "J02"}


def audit(report, *, complete=False):
    records = {r["id"]: r for r in read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")}
    cases = {r["id"]: r for r in load_cases()}
    rows = report["rows"]
    ids = {r["id"] for r in rows}
    assert len(rows) == len(ids) and ids <= cases.keys()
    if complete:
        assert ids == set(cases) and len(ids) == 78
    with pymupdf.open(REFERENCE_PDF) as pdf:
        assert len(pdf) == 48
        printed_labels = {i: page.get_label() if i != 1 else None for i, page in enumerate(pdf, 1)}
    totals = Counter()
    for row in rows:
        case = cases[row["id"]]
        gold = resolve_gold(case, records.values())
        assert row["question"] == case["question"] and row["gold_parent"] == gold
        if row["status"] != "answered":
            assert row["answer"] == UNKNOWN and not row["sources"]
        if gold is None:
            totals["unsupported_questions"] += 1
            totals["unsupported_refusals"] += row["answer"] == UNKNOWN and not row["sources"]
            totals["unsupported_blocked_before_api"] += not row["gemini_called"]
        else:
            totals["answerable_questions"] += 1
            totals["answerable_answered"] += row["status"] == "answered"
        if row["id"] in CRITICAL:
            assert not gold and row["answer"] == UNKNOWN and not row["sources"] and not row["gemini_called"]
            totals["critical_unsupported_blocked"] += 1
        if row["status"] != "answered":
            continue
        citations = row["sources"]
        sources = {item["source_id"] for item in citations}
        assert sources and len(sources) == len(citations)
        quotes = row["verified_quotes"]
        assert sources == {q["source_id"] for q in quotes}
        totals["single_source_answers" if len(sources) == 1 else "multiple_source_answers"] += 1
        for source in citations:
            parent = records[source["source_id"]]
            assert source["page"] == parent["pdf_page"]
            assert source["printed_page_label"] == parent["printed_page_label"] == printed_labels[source["page"]]
            assert source["section"] == parent["section"]
            assert source["type"] == parent["citation_type"] and source["label"] == parent["label"]
            totals["verified_citations"] += 1
        approx = set()
        for quote in quotes:
            source_text = records[quote["source_id"]]["text"]
            assert normalize(quote["quote"]) in normalize(source_text)
            totals["verified_quotes"] += 1
            approx |= approximate_percentages(source_text)
        used = approx & numbers(row["answer"])
        assert used <= approximate_percentages(row["answer"]), row["id"]
        totals["answers_with_qualified_percentages"] += bool(used)
        totals["checked_approximate_percentages"] += len(used)
    return dict(totals)


if __name__ == "__main__":
    path = Path(sys.argv[1])
    report = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(audit(report, complete="--complete" in sys.argv), indent=2))
