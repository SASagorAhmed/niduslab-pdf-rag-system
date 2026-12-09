"""Re-run local retrieval and independently compare evidence policies."""

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from app.cross_encoder import load
from app.config import CHROMA_DIR
from app.evidence_sufficiency import PREVIOUS_MIN_RELEVANCE, evaluate_evidence
from app.retrieval_evaluation import DATASET, EVAL_DIR, expected_rank, fingerprint, hit_summary, metrics, resolve_gold
from app.retrieval_experiment import EXTENSION, LexicalIndex, retrieve_cross_reranked
from app.retriever import open_retriever
from app.embeddings import file_sha256

CHALLENGE = EVAL_DIR / "evidence_challenge_8_2.json"
FOLLOWUP = EVAL_DIR / "evidence_followup_8_2.json"
REPORT = EVAL_DIR / "evidence_report_8_2.json"


def load_cases():
    loaded = []
    for group, path in (("phase8", DATASET), ("phase8_1_extension", EXTENSION), ("phase8_2_challenge", CHALLENGE), ("phase8_2_followup", FOLLOWUP)):
        for case in json.loads(path.read_text(encoding="utf-8")):
            if group.startswith("phase8_2_"):
                case = {**case, "category": "out_of_book", "gold": None}
            loaded.append({**case, "split": group})
    return loaded


def tally(rows, key):
    yes = [q for q in rows if q["gold_parent_id"] is not None]
    no = [q for q in rows if q["gold_parent_id"] is None]
    false_rejects = [q["id"] for q in yes if not q[key]["accepted"]]
    false_accepts = [q["id"] for q in no if q[key]["accepted"]]
    approved_gold = sum(any(h["source"]["original_record_id"] == q["gold_parent_id"]
                            for h in q[key]["support"]) for q in yes)
    return {
        "in_book": len(yes), "out_of_book": len(no),
        "false_acceptance_ids": false_accepts, "false_rejection_ids": false_rejects,
        "false_acceptance_rate": len(false_accepts) / len(no) if no else None,
        "out_of_book_rejection_rate": 1 - len(false_accepts) / len(no) if no else None,
        "false_rejection_rate": len(false_rejects) / len(yes) if yes else None,
        "gold_parent_passed_evidence": approved_gold,
    }


def evaluate():
    cases = load_cases()
    active = fingerprint()
    previous_paths = [DATASET, EXTENSION, EVAL_DIR / "retrieval_report.json",
                      EVAL_DIR / "retrieval_rankings_8_1.json", EVAL_DIR / "retrieval_report_8_1.json",
                      EVAL_DIR / "PHASE_8_1_REPORT.md"]
    before = {path.name: file_sha256(path) for path in previous_paths}
    found = []
    with TemporaryDirectory() as temporary:
        copy = Path(temporary) / "i"
        shutil.copytree(CHROMA_DIR, copy)
        with open_retriever(copy) as retriever:
            cross = load()
            lexical = LexicalIndex(retriever.segments.values())
            for i, case in enumerate(cases, 1):
                gold = resolve_gold(case, retriever.parents.values())
                hits = retrieve_cross_reranked(
                    retriever, cross, lexical, case["question"], top_k=len(retriever.segments)
                )
                summaries = []
                for hit in hits[:5]:
                    item = hit_summary(hit)
                    item["cross_encoder_score"] = round(-hit.rank_score, 6)
                    summaries.append(item)
                control = evaluate_evidence(case["question"], summaries, retriever.parents, direct_proof=False)
                improved = evaluate_evidence(case["question"], summaries, retriever.parents)
                found.append({**case, "gold_parent_id": gold, "gold_rank": expected_rank(hits, gold) if gold else None,
                              "top_5": summaries, "phase8_1_control": asdict(control),
                              "phase8_2": asdict(improved)})
                if i % 10 == 0:
                    print(f"Evaluated {i}/{len(cases)} questions.", flush=True)

    assert active == fingerprint()
    assert before == {path.name: file_sha256(path) for path in previous_paths}
    return {
        "question_count": len(found),
        "retrieval": metrics([q["gold_rank"] for q in found if q["gold_parent_id"]]),
        "evidence_cutoff_retained_from_8_1": PREVIOUS_MIN_RELEVANCE,
        "challenge_dataset_sha256": file_sha256(CHALLENGE),
        "followup_dataset_sha256": file_sha256(FOLLOWUP),
        "comparisons": {label: {key: tally(rows, key) for key in ("phase8_1_control", "phase8_2")}
                        for label, rows in (
                            ("original_62", [q for q in found if not q["split"].startswith("phase8_2_")]),
                            ("added_challenge", [q for q in found if q["split"] == "phase8_2_challenge"]),
                            ("followup_challenge", [q for q in found if q["split"] == "phase8_2_followup"]),
                            ("combined", found),
                        )},
        "active_artifact_hashes_unchanged": active,
        "previous_evaluation_hashes_unchanged": before,
        "questions": found,
    }


if __name__ == "__main__":
    report = evaluate()
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(report["retrieval"])
    print(json.dumps(report["comparisons"], indent=2))
