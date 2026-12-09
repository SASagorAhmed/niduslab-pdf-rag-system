"""Verify adaptive evidence against saved supplementary cases and a held-out composition sample."""
import argparse
import json
import os
import shutil
from contextlib import nullcontext
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pymupdf
from app.answer_generator import GroundedAnswerGenerator, build_ranker, normalize, open_gemini
from app.config import CHROMA_DIR, REFERENCE_PDF
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import expected_rank, metrics, resolve_gold
from app.retriever import open_retriever
from evaluation.phase13_qa import protected

SAMPLES = {
    "F05": ("What happens to the path when the learning rate changes from 0.1 to 0.6 in the contour plots?", [13]),
    "ML1": ("What is ML?", [5]),
    "ML2": ("What does ML stand for?", [5]),
    "ML3": ("Define machine learning.", [5]),
    "ML4": ("Explain machine learning in simple terms.", [5]),
    "ML5": ("What is machine language?", []),
    "JOINT1": ("What does overfitting do to training versus new-data performance, and what does adding one to every feature count prevent in a Naïve Bayes classifier?", [16, 31]),
    "JOINT2": ("Which algorithms are slow to scale to big data, and does the loan tree approve income above 40k with a debt ratio of 0.5?", [47, 33]),
    "JOINT3": ("How does Ridge differ from Lasso on exact zero weights, and what is subtracted from the old weights in the gradient-descent equation?", [18, 13]),
    "OVERFIT_REG": ("Explain overfitting and regularization.", [16, 17]),
    "RIDGE_LASSO": ("Ridge versus Lasso", [17, 18]),
    "GRAD_RATE": ("Explain gradient descent and learning rate.", [13]),
    "THREE": ("Define machine learning, overfitting, and regularization.", [5, 16, 17]),
    "SYN": ("How does memorising noise in a training sample affect performance on unseen examples?", [16]),
    "AMB": ("How does it work?", []),
}


class Probe:
    def __init__(self, provider):
        self.provider = provider
        self.context = []
        self.raw = None

    def generate(self, question, evidence):
        self.context = evidence
        if self.provider is None:
            return '{"status":"insufficient","claims":[]}'
        self.raw = self.provider.generate(question, evidence)
        return self.raw


def run(live, selected=()):
    baseline = protected()
    samples = dict(SAMPLES)
    for case in load_cases():
        if case["id"] in {"TB01", "F01", "M02", "W01", "P09", "W03", "TB02", "O05", "O08", "H01", "J02"}:
            samples[case["id"]] = (case["question"], [])
    if selected:
        samples = {key: value for key, value in samples.items() if key in selected}
    rows = []
    with TemporaryDirectory() as tmp, pymupdf.open(REFERENCE_PDF) as pdf:
        path = shutil.copytree(CHROMA_DIR, Path(tmp) / "index")
        with open_retriever(path) as local, (open_gemini() if live else nullcontext()) as provider:
            ranker = build_ranker(local)
            probe = Probe(provider)
            generator = GroundedAnswerGenerator(local, probe, ranker)
            benchmark = {}
            if not live:
                cases = [case for case in load_cases() if case["gold"] is not None]
                for strategy in ("hybrid", "reranked"):
                    ranks = []
                    for case in cases:
                        q = case["question"]
                        hits = (ranker(q, top_k=len(local.segments)) if strategy == "reranked"
                                else local.retrieve(q, top_k=len(local.segments)))
                        ranks.append(expected_rank(hits, resolve_gold(case, local.parents.values())))
                    benchmark[strategy] = metrics(ranks)
            for key, (question, expected_pages) in samples.items():
                probe.context, probe.raw = [], None
                start = perf_counter()
                result = generator.answer(question)
                for source in result.sources:
                    parent = local.parents[source["source_id"]]
                    assert source["page"] == parent["pdf_page"]
                    assert source["printed_page_label"] == parent["printed_page_label"]
                    assert source["section"] == parent["section"]
                    assert source["type"] == parent["citation_type"] and source["label"] == parent["label"]
                    if source["printed_page_label"]:
                        assert source["printed_page_label"] == pdf[source["page"] - 1].get_label()
                for witness in result.verified_quotes:
                    parent = local.parents[witness["source_id"]]
                    assert normalize(witness["quote"]) in normalize(parent["text"])
                context = [{"source_id": e["source_id"], "page": local.parents[e["source_id"]]["pdf_page"],
                            "facets": e["facets"], "excerpt_count": len(e["excerpts"]),
                            "text_chars": len(e["text"])} for e in probe.context]
                assert len({e["source_id"] for e in context}) == len(context)
                rows.append({"id": key, "question": question, "expected_pages": expected_pages,
                             "plan": [asdict(f) for f in generator.query_understanding.plan(question)],
                             "context": context, "raw": probe.raw, **asdict(result),
                             "ms": (perf_counter() - start) * 1000})
                print(key, result.status, result.provider_status,
                      [e["page"] for e in context], [s["page"] for s in result.sources], flush=True)
    assert protected() == baseline
    previous = json.loads(Path("evaluation/phase13_improvement_baseline.json").read_text(encoding="utf-8"))
    accounted = {name: "unchanged" if digest == baseline.get(name) else "changed_owned_code"
                 for name, digest in previous.items()}
    assert {name for name, status in accounted.items() if status != "unchanged"} <= {
        str(Path("backend/app/answer_generator.py")), str(Path("backend/app/main.py")),
    }
    return {"mode": "live" if live else "offline", "frozen_ranking": benchmark, "rows": rows,
            "original_files_accounted_for": len(accounted), "baseline_unchanged": sum(s == "unchanged" for s in accounted.values()),
            "hashes_stable_during_run": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--case", action="append", default=[])
    args = parser.parse_args()
    result = run(os.getenv("NIDUS_ADAPTIVE_LIVE") == "1", args.case)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
    print(result["frozen_ranking"], flush=True)
