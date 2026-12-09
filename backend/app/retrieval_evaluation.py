"""Compare retrieval strategies on the active v2 corpus without writing to it."""

import json
import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from app.config import ACTIVE_CHUNKED_DIR, BACKEND_DIR, CHROMA_DIR
from app.embeddings import OUTPUT_DIR, file_sha256, read_jsonl
from app.retriever import (
    CANDIDATE_POOL, DEFAULT_STRATEGY, LEXICAL_BONUS, STRATEGIES, TYPE_BONUS, open_retriever, rank_hits,
)

EVAL_DIR = BACKEND_DIR / "evaluation"
DATASET = EVAL_DIR / "retrieval_questions.json"
THRESHOLDS = (0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80)


def resolve_gold(case, records):
    gold = case["gold"]
    if gold is None:
        return None
    found = [
        record for record in records
        if record["pdf_page"] == gold["pdf_page"]
        and record["content_type"] == gold["content_type"]
        and (record["label"] == gold["anchor"] if record["label"]
             else gold["anchor"].casefold() in " ".join(record["text"].split()).casefold())
    ]
    if len(found) != 1:
        raise ValueError(f"Gold source for {case['id']} must identify one parent: {len(found)} found.")
    return found[0]["id"]


def expected_rank(hits, gold):
    return next((i for i, hit in enumerate(hits, 1) if hit.parent["id"] == gold), None)


def metrics(ranks):
    if not ranks:
        return {}
    result = {f"recall_at_{k}": round(sum(rank is not None and rank <= k for rank in ranks) / len(ranks), 6)
              for k in (1, 3, 5)}
    result["mean_reciprocal_rank"] = round(sum(1 / rank if rank else 0 for rank in ranks) / len(ranks), 6)
    result["answerable_questions"] = len(ranks)
    result["correct_sources_at_5"] = sum(rank is not None and rank <= 5 for rank in ranks)
    return result


def threshold_stats(results, golds, threshold):
    accepted = [bool([hit for hit in hits if hit.cosine_distance <= threshold]) for hits in results]
    correct = [
        expected_rank([hit for hit in hits if hit.cosine_distance <= threshold][:5], gold) is not None
        for hits, gold in zip(results, golds, strict=True)
    ]
    return {
        "max_cosine_distance": threshold,
        "answerable_accepted": sum(a and bool(g) for a, g in zip(accepted, golds, strict=True)),
        "answerable_rejected": sum(not a and bool(g) for a, g in zip(accepted, golds, strict=True)),
        "correct_sources_at_5": sum(correct),
        "out_of_book_accepted": sum(a and not g for a, g in zip(accepted, golds, strict=True)),
        "out_of_book_rejected": sum(not a and not g for a, g in zip(accepted, golds, strict=True)),
    }


def hit_summary(hit):
    return {
        "segment_id": hit.segment["id"],
        "source": hit.source,
        "cosine_distance": round(hit.cosine_distance, 6),
        "ranking_score": round(hit.rank_score, 6),
        "excerpt": " ".join(hit.segment["text"].split())[:220],
    }


def fingerprint():
    return {
        path.relative_to(BACKEND_DIR).as_posix(): file_sha256(path)
        for folder in (ACTIVE_CHUNKED_DIR, OUTPUT_DIR, CHROMA_DIR)
        for path in folder.rglob("*") if path.is_file()
    }


def evaluate():
    cases = json.loads(DATASET.read_text(encoding="utf-8"))
    if len(cases) < 30 or len({item["id"] for item in cases}) != len(cases):
        raise ValueError("Evaluation must contain at least 30 uniquely identified questions.")
    original_hashes = fingerprint()
    records = read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
    golds = [resolve_gold(case, records) for case in cases]
    with TemporaryDirectory() as temp:
        db_copy = Path(temp) / "index"
        shutil.copytree(CHROMA_DIR, db_copy)
        with open_retriever(db_copy) as retriever:
            questions = [case["question"] for case in cases]
            baseline = retriever.retrieve_many(questions, top_k=len(retriever.segments), strategy="cosine")
            if any(len(hits) != len(retriever.segments) for hits in baseline):
                raise ValueError("The evaluation did not retrieve the full collection for MRR.")
            # Verify the actual short-query path agrees with the full-list
            # evaluation for the five returned results every user would see.
            short = {s: retriever.retrieve_many(questions, top_k=5, strategy=s) for s in STRATEGIES}
            filtered = {}
            for case_id, kind in (("TB02", "table"), ("TB03", "table"), ("F02", "figure")):
                idx = next(i for i, case in enumerate(cases) if case["id"] == case_id)
                hits = retriever.retrieve(questions[idx], top_k=5, content_type=kind)
                filtered[case_id] = {"content_type_filter": kind, "expected_rank": expected_rank(hits, golds[idx]),
                                     "top_5": [hit_summary(hit) for hit in hits]}

    rankings = {
        s: [rank_hits(q, hits, s) for q, hits in zip(questions, baseline, strict=True)] for s in STRATEGIES
    }
    comparisons, detail = {}, []
    for strategy, results in rankings.items():
        ranks = [expected_rank(hits, gold) if gold else None for hits, gold in zip(results, golds, strict=True)]
        answerable = [rank for rank, gold in zip(ranks, golds, strict=True) if gold]
        per_category = {
            category: metrics([rank for case, rank in zip(cases, ranks, strict=True)
                               if case["category"] == category])
            for category in sorted({case["category"] for case in cases if case["gold"] is not None})
        }
        top5_agreement = sum(
            [hit.segment["id"] for hit in full[:5]] == [hit.segment["id"] for hit in live]
            for full, live in zip(results, short[strategy], strict=True)
        )
        comparisons[strategy] = {
            **metrics(answerable), "by_category": per_category,
            "full_list_vs_live_top5_exact_agreement": top5_agreement,
            "top5_parent_links_resolved": sum(len(hits) for hits in short[strategy]),
            "top5_parent_links_returned": sum(len(hits) for hits in short[strategy]),
            "threshold_sweep": [threshold_stats(results, golds, t) for t in THRESHOLDS],
        }

    for index, case in enumerate(cases):
        observed = {}
        for name, results in rankings.items():
            hits = results[index]
            rank = expected_rank(hits, golds[index]) if golds[index] else None
            observed[name] = {
                "expected_rank": rank,
                "expected_source_distance": round(hits[rank - 1].cosine_distance, 6) if rank else None,
                "closest_cosine_distance": round(min(hit.cosine_distance for hit in hits), 6),
                "top_5": [hit_summary(hit) for hit in short[name][index]],
            }
        detail.append({**case, "gold_parent_id": golds[index], "observed": observed})

    if original_hashes != fingerprint():
        raise ValueError("An active source artifact changed during evaluation.")
    return {
        "corpus": "transcription-v2",
        "evaluation_dataset_sha256": file_sha256(DATASET),
        "active_input_files_sha256": original_hashes,
        "question_count": len(cases), "by_category": dict(Counter(q["category"] for q in cases)),
        "method": {
            "gold": "One designated parent per in-book question, resolved by page/type/label or anchor.",
            "ranking_unit": "child segment; first segment resolving to the designated parent is a hit",
            "recall_and_mrr": "Answerable questions only; MRR is over the entire 177-segment collection.",
            "candidate_pool_for_reranking": CANDIDATE_POOL,
            "metadata_bonus": TYPE_BONUS, "hybrid_lexical_bonus": LEXICAL_BONUS,
            "threshold": "Raw cosine distance; accepted means at least one candidate survives. This does not verify answerability.",
            "test_design": "Hand-authored diagnostic set. No independent holdout.",
        },
        "selected_default_strategy": DEFAULT_STRATEGY,
        "default_cosine_cutoff": None,
        "observations": {
            "T06": "The long Flexibility subsection blends overfitting with basis functions and polynomial regression. The paraphrase is closer in vector space to the generalisation passage. Parent expansion cannot recover the designated source outside the candidate pool.",
            "TB02": "Page 17 Ridge prose and page 18 Lasso prose rank above the designated comparison table. The query has no explicit table cue.",
            "TB03": "The Lasso prose shares several query terms and stays first. The designated table is second unless the caller filters to tables.",
            "F02": "Cosine alone favors the preceding ROC/AUC definition on page 26. The explicit figure cue promotes the figure with both numeric AUCs.",
            "O05": "The bank worked example is topically close but gives scaled features and no salary amounts.",
            "O08": "The least-squares figure plots the data but does not list the full exact coordinate pairs.",
        },
        "explicit_metadata_filter_probes": filtered,
        "comparisons": comparisons, "questions": detail,
    }


if __name__ == "__main__":
    report = evaluate()
    path = EVAL_DIR / "retrieval_report.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, result in report["comparisons"].items():
        print(name, {key: value for key, value in result.items() if not isinstance(value, (list, dict))})
    print(path)
