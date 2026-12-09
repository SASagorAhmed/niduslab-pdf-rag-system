"""Independent Phase 13 diagnostics. Run from backend with python -m evaluation.phase13_qa."""
import argparse
import json
import shutil
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import pymupdf
from fastapi.testclient import TestClient

from app.config import ACTIVE_CHUNKED_DIR, BACKEND_DIR, CHROMA_DIR, REFERENCE_PDF
from app.cross_encoder import load
from app.embeddings import OUTPUT_DIR, file_sha256, read_jsonl
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import expected_rank, metrics, resolve_gold
from app.retrieval_experiment import LexicalIndex, retrieve_cross_reranked
from app.retriever import open_retriever
from app.timing import timings
from app.vector_store import verify_collection
from ui_api import create_ui_app


def protected():
    root = BACKEND_DIR.parent
    folders = ("app", "data", "extracted", "chunked", "chroma_db", "embeddings", "versions", "evaluation")
    return {str(p.relative_to(root)): file_sha256(p)
            for p in [*root.glob("*.pdf"), *(p for f in folders for p in (BACKEND_DIR / f).rglob("*"))]
            if p.is_file() and p.suffix != ".pyc" and not p.name.startswith("phase13_")}


def audit_index():
    vectors = np.load(OUTPUT_DIR / "vectors.npy", allow_pickle=False)
    with TemporaryDirectory() as tmp:
        index = shutil.copytree(CHROMA_DIR, Path(tmp) / "index")
        with open_retriever(index, embedder=object()) as local:
            return verify_collection(local.collection, list(local.parents.values()), list(local.segments.values()), vectors)


def retrieval():
    cases = load_cases()
    with TemporaryDirectory() as tmp:
        index = shutil.copytree(CHROMA_DIR, Path(tmp) / "index")
        with open_retriever(index) as local:
            cross = load()
            lexical = LexicalIndex(local.segments.values())
            test_text = [cases[0]["question"]]
            repeat = np.array_equal(local.embedder.encode(test_text), local.embedder.encode(test_text))
            ranks = {key: [] for key in ("hybrid", "cross_encoder_12")}
            common = {key: [] for key in ranks}
            rows = []
            for case in cases:
                gold = resolve_gold(case, local.parents.values())
                row = {"id": case["id"], "category": case["category"], "gold_parent": gold}
                question = case["question"]
                for name in ranks:
                    token = timings.set({})
                    start = perf_counter()
                    try:
                        hits = (local.retrieve(question, top_k=len(local.segments)) if name == "hybrid"
                                else retrieve_cross_reranked(local, cross, lexical, question, top_k=len(local.segments)))
                        elapsed = (perf_counter() - start) * 1000
                        row[name] = {"rank": expected_rank(hits, gold) if gold else None,
                                     "top5": [h.parent["id"] for h in hits[:5]],
                                     "ms": elapsed, **timings.get()}
                    finally:
                        timings.reset(token)
                    if gold:
                        ranks[name].append(row[name]["rank"])
                        if case["split"] == "phase8":
                            common[name].append(row[name]["rank"])
                rows.append(row)
    return {"consistent_query_vector": repeat, "metrics_42": {k: metrics(v) for k, v in ranks.items()},
            "metrics_phase8_overlap": {k: metrics(v) for k, v in common.items()},
            "median_ms": {k: {field: median(r[k][field] for r in rows) for field in ("ms", "embedding_ms")} for k in ranks},
            "rows": rows}


def live(selected):
    cases = [c for c in load_cases() if c["id"] in selected]
    records = read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
    rows = []
    startup = perf_counter()
    with pymupdf.open(REFERENCE_PDF) as pdf, TestClient(create_ui_app()) as client:
        startup_ms = (perf_counter() - startup) * 1000
        generator = client.app.state.generator
        answer = generator.answer

        def capture(question, **options):
            result = answer(question, **options)
            captured.append(result)
            return result

        generator.answer = capture
        for case in cases:
            captured = []
            start = perf_counter()
            response = client.post("/ui/ask", json={"question": case["question"]})
            result, = captured
            gold = resolve_gold(case, records)
            citations = []
            for source in result.sources:
                parent = generator.retriever.parents[source["source_id"]]
                assert (source["page"], source["printed_page_label"], source["section"], source["type"], source["label"]) == (
                    parent["pdf_page"], parent["printed_page_label"], parent["section"], parent["citation_type"], parent["label"])
                label = pdf[source["page"] - 1].get_label()
                assert not source["printed_page_label"] or source["printed_page_label"] == label
                citations.append(source)
            quotes = list(result.verified_quotes)
            for quote in quotes:
                parent = generator.retriever.parents[quote["source_id"]]
                assert " ".join(quote["quote"].split()) in " ".join(parent["text"].split())
            payload = response.json()
            if response.is_success:
                assert {"answer", "sources", "evidence"} <= set(payload)
                assert len(payload["sources"]) == len(payload["evidence"])
                for source, evidence in zip(payload["sources"], payload["evidence"], strict=True):
                    assert set(source) == {"section", "page", "type", "label"}
                    assert any(all(c[k] == v for k, v in source.items()) for c in citations)
                    assert evidence
            row = {"id": case["id"], "question": case["question"], "category": case["category"],
                   "expected": case.get("expected_answer"), "gold_parent": gold, "http": response.status_code,
                   "status": result.status, "provider_status": result.provider_status,
                   "gemini_called": result.gemini_called, "gemini_ms": result.gemini_seconds * 1000,
                   "total_ms": (perf_counter() - start) * 1000, "response": payload, "citations": citations,
                   "quotes": quotes}
            rows.append(row)
            print(case["id"], result.status, result.provider_status, flush=True)
    return {"startup_ms": startup_ms, "rows": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("retrieval", "live", "integrity"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--case", action="append", default=[])
    args = parser.parse_args()
    before = protected()
    if args.mode == "retrieval":
        result = retrieval()
    elif args.mode == "live":
        result = live(set(args.case))
    else:
        result = audit_index()
    assert before == protected()
    result["protected_file_count"] = len(before)
    result["protected_hashes_unchanged"] = True
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
    print({k:v for k,v in result.items() if k != "rows"}, flush=True)
