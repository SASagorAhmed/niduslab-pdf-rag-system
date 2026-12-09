"""Evidence diagnostics. Acceptance means the retrieved text merits inspection."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from math import log

from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import read_jsonl
from app.retrieval_experiment import RAW_RESULTS, lexical_tokens
from app.retrieval_evaluation import EVAL_DIR

REPORT = EVAL_DIR / "retrieval_report_8_1.json"
# The request patterns identify fields that require explicit support. They do
# not depend on question IDs, source labels, or an answer from the test set.
FIELDS = {
    "individual earnings": (r"\b(?:salar(?:y|ies)|individual (?:annual )?incomes?)\b",
                            r"(?:salary|salaries|annual income).{0,30}(?:\$\s*\d|\d[\d ,]* dollars)"),
    "exact coordinates": (r"\b(?:(?:raw|exact|every|all)\b.{0,40}\b(?:coordinate|(?:x and y )?data value)|coordinate pairs)\w*",
                          r"(?:\(\s*[-−]?\d+(?:\.\d+)?\s*,\s*[-−]?\d+(?:\.\d+)?\s*\).{0,70}){3}"),
    "street addresses": (r"\b(?:street addresses?|home addresses?)\b",
                        r"\b\d{1,5}\s+[\w -]{2,40}\b(?:street|avenue|road|lane)\b"),
    "software version": (r"\b(?:(?:package|software) version|version number of)\b",
                         r"\b(?:version|v)\s*\d+(?:\.\d+){1,3}\b"),
    "random seed": (r"\brandom seed\b", r"\b(?:random seed|random_state)\s*(?:is|was|=|:)?\s*\d+\b"),
    "repository revision": (r"\b(?:commit hash|source code repository)\b",
                            r"\b[0-9a-f]{12,40}\b"),
    "business revenue": (r"\b(?:revenue|turnover)\b",
                         r"(?:revenue|turnover).{0,36}(?:\$\s*\d|\d[\d ,]* dollars)"),
    "before/after accuracy": (r"\baccuracy\b.*\bbefore and after\b",
                             r"(?:accuracy.{0,25}\d+(?:\.\d+)?\s*%).{0,100}(?:accuracy.{0,25}\d+(?:\.\d+)?\s*%)"),
}
CURVE_REQUESTS = {
    "early-stop epoch": (r"\b(?:exact|precise)\b.*\bepoch\b", r"\bepoch\b"),
    "negative activation slope": (r"\b(?:exact|precise)\b.*\bslope\b.*\bleaky relu\b", r"\bslope\b"),
}
POLICIES = ("cosine_only", "coverage_only", "cosine_and_coverage", "coherent_multi",
            "coherent_multi_required", "field_guard", "coverage_and_field_guard")


@dataclass(frozen=True)
class SourceSignal:
    distance: float
    coverage: float
    parent_ids: tuple[str, ...]
    cross_score: float | None = None


def lexical_set(text):
    return {token for token in lexical_tokens(text) if not token.isnumeric()}


def source_signals(question, hits, parents, weights):
    q_tokens = lexical_set(question)
    denominator = sum(weights[token] for token in q_tokens)

    def coverage(tokens):
        return sum(weights[word] for word in q_tokens & tokens) / denominator if denominator else 0.0

    found = {}
    grouped = defaultdict(list)
    for hit in hits:
        pid = hit["source"]["original_record_id"]
        if pid in found:
            continue
        parent = parents[pid]
        tokens = lexical_set(parent["text"])
        distance = hit["cosine_distance"]
        found[pid] = SourceSignal(distance, coverage(tokens), (pid,), hit.get("cross_encoder_score"))
        if tokens & q_tokens:
            grouped[parent["section"]].append((distance, tokens, pid))
    combined = []
    for group in grouped.values():
        if len(group) < 2:
            continue
        union = set().union(*(tokens for _, tokens, _ in group))
        combined.append(SourceSignal(max(distance for distance, _, _ in group),
                                     coverage(union), tuple(pid for _, _, pid in group)))
    return list(found.values()), combined


def missing_fields(question, hits, parents):
    # Candidate support is checked in one complete record. Generic proximity
    # to a finance or plotting topic is not proof of an exact value.
    candidates = [parents[hit["source"]["original_record_id"]] for hit in hits]
    bodies = [re.sub(r"\s+", " ", parent["text"]) for parent in candidates]
    missing = []
    for label, (request, support) in FIELDS.items():
        if re.search(request, question, re.I) and not any(re.search(support, text, re.I) for text in bodies):
            missing.append(label)
    for label, (request, note_key) in CURVE_REQUESTS.items():
        if re.search(request, question, re.I) and any(
            re.search(note_key, note, re.I)
            for record in candidates for note in record.get("source", {}).get("manual_review", [])
        ):
            missing.append(label + " (source flags precision as unverified)")
    return missing


def passing_sources(item, policy, distance, coverage):
    single, combined, missing = item["signals"]
    if policy in {"field_guard", "coverage_and_field_guard", "cross_field_guard"} and missing:
        return []
    if policy in {"cosine_only", "field_guard"}:
        return [entry for entry in single if entry.distance <= distance]
    if policy == "coverage_only":
        return [entry for entry in single if entry.coverage >= coverage]
    if policy in {"cross_relevance", "cross_field_guard"}:
        return [entry for entry in single if entry.cross_score is not None and entry.cross_score >= coverage]
    signals = (
        combined if policy == "coherent_multi_required"
        else single + combined if policy == "coherent_multi"
        else single
    )
    return [entry for entry in signals if entry.distance <= distance and entry.coverage >= coverage]


def decide(item, policy, distance, coverage):
    return bool(passing_sources(item, policy, distance, coverage))


def scored(items, policy, distance, coverage):
    eligible = [passing_sources(q, policy, distance, coverage) for q in items]
    result = rates(items, [bool(found) for found in eligible])
    result["gold_parents_passing_evidence_screen"] = sum(
        any(q["gold_id"] in signal.parent_ids for signal in found)
        for q, found in zip(items, eligible, strict=True) if q["gold_id"] is not None
    )
    return result


def rates(items, decisions):
    positives = [(q, accept) for q, accept in zip(items, decisions, strict=True) if q["gold"]]
    negatives = [(q, accept) for q, accept in zip(items, decisions, strict=True) if not q["gold"]]
    nr = sum(not accept for _, accept in negatives)
    pr = sum(not accept for _, accept in positives)
    return {
        "answerable": len(positives), "out_of_book": len(negatives),
        "out_of_book_rejected": nr,
        "out_of_book_rejection_rate": round(nr / len(negatives), 6),
        "false_acceptance_count": len(negatives) - nr,
        "false_acceptance_rate": round(1 - nr / len(negatives), 6),
        "false_rejection_count": pr, "false_rejection_rate": round(pr / len(positives), 6),
        "accepted_with_gold_in_top_5": sum(accept and item["rank"] is not None and item["rank"] <= 5
                                           for item, accept in positives),
        "false_acceptance_ids": [q["id"] for q, accept in negatives if accept],
        "false_rejection_ids": [q["id"] for q, accept in positives if not accept],
    }


def calibrate(items, policy):
    signals = [sig for q in items for collection in q["signals"][:2] for sig in collection]
    distances = sorted({0.0, 2.0, *(signal.distance for signal in signals)})
    coverages = sorted({0.0, 1.0, *(signal.coverage for signal in signals)})
    if policy in {"cosine_only", "field_guard"}:
        coverages = [0.0]
    if policy == "coverage_only":
        distances = [2.0]
    if policy in {"cross_relevance", "cross_field_guard"}:
        distances = [2.0]
        coverages = sorted({-1e9, 1e9, *(signal.cross_score for signal in signals if signal.cross_score is not None)})
    # Comparing observed breakpoints is enough. Candidate decisions only
    # change at a measured score. Fit exclusively on original Phase 8 cases.
    def criterion(cut):
        distance, coverage = cut
        result = scored(items, policy, distance, coverage)
        return (result["false_acceptance_rate"] + result["false_rejection_rate"],
                -result["gold_parents_passing_evidence_screen"], result["false_acceptance_rate"], distance, -coverage)
    return min(product(distances, coverages), key=criterion)


def corpus_weights(parents):
    counts = defaultdict(int)
    for parent in parents.values():
        for token in lexical_set(parent["text"]):
            counts[token] += 1
    return defaultdict(lambda: log(1 + len(parents)), {
        token: log(1 + len(parents) / frequency) for token, frequency in counts.items()
    })


def evaluate():
    raw = json.loads(RAW_RESULTS.read_text(encoding="utf-8"))
    parents = {r["id"]: r for r in read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")}
    weights = corpus_weights(parents)
    comparisons = {}
    field_diagnostics = {}
    for strategy in raw["strategies"]:
        items = []
        for case in raw["questions"]:
            rank = case["observed"][strategy]
            singles, combined = source_signals(case["question"], rank["top_5"], parents, weights)
            fields = missing_fields(case["question"], rank["top_5"], parents)
            items.append({"id": case["id"], "gold": case["gold"], "split": case["split"],
                          "rank": rank["expected_rank"], "gold_id": case["gold_parent_id"],
                          "signals": (singles, combined, fields)})
        training = [q for q in items if q["split"] == "phase8"]
        held = [q for q in items if q["split"] == "extension"]
        policies = POLICIES if strategy in (
            "phase8_hybrid", "expanded_rrf", "cross_encoder_12", "cross_encoder_24"
        ) else ("cosine_only",)
        if strategy.startswith("cross_encoder"):
            policies += ("cross_relevance", "cross_field_guard")
        evaluations = {}
        for policy in policies:
            distance, coverage = calibrate(training, policy)
            evaluations[policy] = {
                "calibrated_max_cosine_distance": distance if not policy.startswith("cross_") else None,
                "calibrated_min_weighted_coverage": coverage if not policy.startswith("cross_") else None,
                "calibrated_min_cross_encoder_score": coverage if policy.startswith("cross_") else None,
                "phase8_calibration": scored(training, policy, distance, coverage),
                "extension": scored(held, policy, distance, coverage),
                "all": scored(items, policy, distance, coverage),
            }
        comparisons[strategy] = evaluations
        if strategy in ("phase8_hybrid", "cross_encoder_12"):
            field_diagnostics[strategy] = {
                q["id"]: q["signals"][2] for q in items if q["signals"][2]
            }
    return {
        "question_count": raw["question_count"],
        "ranking_report": RAW_RESULTS.name,
        "calibration_method": "Observed breakpoints from the original 38 questions only. Minimize the sum of false-acceptance and false-rejection rates; ties first retain more gold parent records that pass the evidence rule.",
        "evidence_definition": "A tentative screen for support. Weighted lexical coverage is computed over distinct complete parent records. Coherent union combines records in one section. Explicit requested fields require visible support.",
        "comparisons": comparisons, "requested_fields_without_support": field_diagnostics,
    }


if __name__ == "__main__":
    result = evaluate()
    REPORT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for strategy, policies in result["comparisons"].items():
        for name, item in policies.items():
            held = item["extension"]
            print(strategy, name, item["calibrated_max_cosine_distance"],
                  item["calibrated_min_weighted_coverage"], item["calibrated_min_cross_encoder_score"],
                  held["out_of_book_rejected"], held["false_rejection_count"])
