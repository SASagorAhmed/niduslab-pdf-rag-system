"""Live Phase 9 benchmark using the earlier frozen question sets."""

import argparse
import json
import shutil
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory
from time import perf_counter

from app.answer_generator import UNKNOWN, ProviderError, open_answer_generator
from app.config import ACTIVE_CHUNKED_DIR, CHROMA_DIR
from app.embeddings import read_jsonl
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import EVAL_DIR, fingerprint, resolve_gold

REPORT = EVAL_DIR / "gemini_report.json"


def verify_again(result, records):
    for source in result["sources"]:
        record = records[source["source_id"]]
        if {key: source[key] for key in ("page", "printed_page_label", "section", "type", "label")} != {
            "page": record["pdf_page"], "printed_page_label": record["printed_page_label"],
            "section": record["section"], "type": record["citation_type"], "label": record["label"],
        }:
            return False
    return bool(result["sources"]) == (result["status"] == "answered")


def live_eval(selected=None):
    before = fingerprint()
    cases = load_cases()
    records = {r["id"]: r for r in read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")}
    if selected:
        cases = [case for case in cases if case["id"] in selected]
        if len(cases) != len(selected):
            raise ValueError("One or more requested case IDs do not exist.")
    rows = []
    with TemporaryDirectory() as temporary:
        db_copy = Path(temporary) / "i"
        shutil.copytree(CHROMA_DIR, db_copy)
        with open_answer_generator(db_copy) as pipeline:
            model = pipeline.gemini.model
            for case in cases:
                start = perf_counter()
                result = asdict(pipeline.answer(case["question"]))
                gold = resolve_gold(case, records.values())
                rows.append({
                    "id": case["id"], "question": case["question"], "gold_parent": gold,
                    "expected_answer": case.get("expected_answer"), **result,
                    "viewer_and_printed_metadata_verified": verify_again(result, records),
                    "gold_parent_cited": gold is not None and gold in {s["source_id"] for s in result["sources"]},
                    "total_seconds": round(perf_counter() - start, 4),
                })
                print(case["id"], result["status"], flush=True)
    if fingerprint() != before:
        raise ValueError("A verified v2 input changed during evaluation.")
    positives = [x for x in rows if x["gold_parent"]]
    negatives = [x for x in rows if not x["gold_parent"]]
    calls = [x["gemini_seconds"] for x in rows if x["gemini_called"]]
    returned = [x for x in rows if x["status"] == "answered"]
    return {
        "mode": "real_gemini", "model": model, "model_availability_verified_with": "Gemini models.get",
        "corpus": "transcription-v2", "reranking": "optional 12-pair cross-encoder enabled for benchmark",
        "questions": len(rows), "in_book": len(positives), "unsupported": len(negatives),
        "answerable_questions_answered": sum(x["status"] == "answered" for x in positives),
        "supported_questions_refused": sum(x["status"] != "answered" for x in positives),
        "unsupported_refused": sum(x["answer"] == UNKNOWN and not x["sources"] for x in negatives),
        "unsupported_blocked_before_gemini": sum(not x["gemini_called"] for x in negatives),
        "citation_metadata_verified_for_answers": sum(x["viewer_and_printed_metadata_verified"] for x in returned),
        "answers_returned": len(returned), "designated_parent_cited": sum(x["gold_parent_cited"] for x in positives),
        "statuses": dict(Counter(r["status"] for r in rows)),
        "api_status_codes": dict(Counter(str(r["provider_status"]) for r in rows if r["status"] == "gemini_api_error")),
        "model_calls": len(calls), "api_seconds": {
            "mean": round(mean(calls), 4), "median": round(median(calls), 4), "max": round(max(calls), 4),
        } if calls else None,
        "source_verification": "Parent ID, exact normalized-whitespace quote and claim numeral checks. Semantic grounding assessed separately.",
        "rows": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append")
    parser.add_argument("--output", type=Path, default=REPORT)
    args = parser.parse_args()
    try:
        report = live_eval(set(args.case) if args.case else None)
    except ProviderError as exc:
        report = {"mode": "real_gemini", "status": "provider_preflight_failed", "http_status": exc.status}
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print({k: v for k, v in report.items() if k != "rows"})
