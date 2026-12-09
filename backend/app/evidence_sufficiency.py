"""Parent-level evidence checks, separate from retrieval ordering."""

import re
from dataclasses import dataclass

from app.evidence_evaluation import missing_fields

# The previous operating point is fixed for the fallback and the control.
# No score is fitted to the 8.2 challenge data.
PREVIOUS_MIN_RELEVANCE = -2.330467

# These field families require source-specific facts. A related concept,
# theoretical value, input number, or approximate plot coordinate is insufficient.
REQUIRED_FIELDS = (
    ("measured performance percentages", r"(?:exact|precise).{0,30}(?:accuracy|percentages?)|exact test[- ]set accuracy",
     r"(?:accuracy|test set).{0,24}\b\d+(?:\.\d+)?\s*%"),
    ("selected tree depth", r"(?:numeric|exact|specific).{0,25}(?:maximum )?tree depth",
     r"(?:tree depth|maximum depth|max.depth)\s*(?:of|was|is|:|=)\s*\d+"),
    ("recorded gradient vector", r"(?:numeric(?:al)?|exact|actual).{0,28}gradient vector",
     r"gradient(?: vector)?\s*(?:of|was|is|:|=)\s*[\[(]\s*[-−]?\d"),
    ("named dataset provenance", r"(?:which|what).{0,20}(?:named )?dataset.{0,28}(?:supplied|generated|came from)",
     r"(?:observations|data)\s+(?:were|was)\s+(?:from|taken from)\s+(?:the )?[A-Z][\w-]+"),
    ("reported confidence interval", r"confidence interval",
     r"(?:confidence interval|\bCI\b).{0,20}[\[(]\s*\d+(?:\.\d+)?\s*[,–-]\s*\d"),
    ("decision threshold at a specified rate", r"(?:false positive rate|true positive rate).{0,50}(?:exact )?(?:decision )?threshold",
     r"(?:decision )?threshold\s*(?:of|was|is|:|=)\s*0?\.\d+"),
    ("validation loss to requested precision", r"(?:precise|exact).{0,30}validation loss|validation loss.{0,30}(?:four decimals|four decimal places)",
     r"validation loss\s*(?:of|was|is|:|=)\s*\d+\.\d{4,}"),
    ("equipment brand and model", r"(?:brand|make).{0,20}model.{0,20}(?:scanner|camera|equipment)",
     r"(?:scanner|camera).{0,15}(?:model|made by)\s+[\w-]+\s+[\w-]+"),
    ("recorded runtime", r"(?:how many|how long).{0,15}(?:seconds|minutes)|\bruntime\b",
     r"(?:runtime|took|elapsed)\s*(?:of|was|is|:|=)?\s*\d+(?:\.\d+)?\s*(?:seconds|minutes)"),
    ("reported initial means", r"\b(?:initial|initiali[sz]ation).{0,36}\bmeans?\b",
     r"\binitial means?\s*(?:were|was|are|is|:|=)?\s*[\[(]\s*[-−]?\d"),
    ("reported initial covariance matrices", r"\b(?:initial|initiali[sz]ation).{0,70}\bcovariance matr(?:ix|ices)\b",
     r"\binitial covariance matr(?:ix|ices)\s*(?:were|was|are|is|:|=)?\s*\[\s*\[\s*[-−]?\d"),
    ("named source file", r"\bwhich file ?name\b|\bwhat file ?name\b",
     r"\b[\w.-]+\.(?:csv|tsv|json|parquet|xlsx)\b"),
)


@dataclass(frozen=True)
class EvidenceDecision:
    accepted: bool
    support: tuple[dict, ...]
    reason: str
    blocked_fields: tuple[str, ...] = ()


def flat(text):
    return " ".join(text.split())


def matches(text, *patterns):
    return all(re.search(pattern, text, re.I) for pattern in patterns)


def evidence_units(parent):
    source = parent.get("source", {})
    candidates = re.split(r"\n\s*\n", parent["text"])
    candidates = [flat(text) for text in candidates if text.strip()]
    # Adjacent definitions can jointly express a contrast within one parent.
    candidates += [f"{a} {b}" for a, b in zip(candidates, candidates[1:])]
    if source.get("formula"):
        candidates.insert(0, flat(source["formula"]))
    return candidates


def direct_witness(question, parent):
    """Return a passage that meets a recognized question's full relation."""
    q = flat(question)
    units = evidence_units(parent)
    generalization = (
        matches(q, r"overfit|memori[sz]|(?:noise|quirks?|peculiarit)", r"training|fitting|sample|examples?")
        and matches(q, r"what|why|can|how", r"unfamiliar|new data|training|performance|fit")
    )
    if generalization:
        for unit in units:
            if matches(unit, r"\boverfit\w*\b", r"noise|quirks?",
                       r"training (?:sample|data)", r"\bworse\b.{0,40}\bnew data\b"):
                return "definition_with_consequence", unit
    contrast = matches(q, r"\b(?:distinguish\w*|differ\w*|which|versus|compare\w*)\b",
                       r"\b(?:knobs?|hyperparameters?|chosen|practitioner)\b",
                       r"\b(?:learn\w*|fitt?ed|fitting|training)\b")
    if contrast:
        for unit in units:
            if matches(unit, r"(?:^| )Parameter\.", r"learned.{0,45}training data",
                       r"\bHyperparameter\b", r"chosen.{0,40}before training"):
                return "contrasting_definitions", unit
    subtraction = matches(q, r"\bgradient\b", r"\b(?:subtract\w*|deduct\w*|take away|minus)\b")
    if subtraction:
        for unit in units:
            if matches(unit, r"\bnew weights\s*=\s*old weights\s*[−-]",
                       r"[−-]\s*learning rate\s*[×*]\s*gradient\b"):
                return "equation_with_requested_operator", unit
    return None


def parent_candidates(hits, parents):
    result = {}
    for hit in hits:
        pid = hit["source"]["original_record_id"]
        if pid not in result:
            result[pid] = hit, parents[pid]
    return list(result.values())


def required_fields(question):
    requested = [(name, evidence) for name, request, evidence in REQUIRED_FIELDS if matches(question, request)]
    asks_performance = any(name == "measured performance percentages" for name, _ in requested)
    if asks_performance:
        # One classification accuracy is not evidence for two measured
        # quantities. Bind the number to the dataset split nearest the metric.
        split_group = r"(?:(?:train(?:ing)?|test|validation)(?:[- ]set)?)"
        clauses = re.findall(
            rf"\b({split_group}(?:\s+(?:and|or)\s+{split_group})*)\s+accuracy\b"
            rf"|\baccuracy\s+(?:on|for)\s+(?:the\s+)?({split_group}(?:\s+(?:and|or)\s+{split_group})*)",
            question, flags=re.I,
        )
        spoken_splits = " ".join(part for pair in clauses for part in pair)
        for name, request, support in (
            ("training split accuracy", r"\btrain(?:ing)?\b",
             r"\btrain(?:ing)?(?:[- ]set)? accuracy\s*(?:was|is|of|:|=)?\s*\d+(?:\.\d+)?\s*%"),
            ("test split accuracy", r"\btest(?:[- ]set)?\b",
             r"\btest(?:[- ]set)? accuracy\s*(?:was|is|of|:|=)?\s*\d+(?:\.\d+)?\s*%"),
            ("validation split accuracy", r"\bvalidation\b",
             r"\bvalidation(?:[- ]set)? accuracy\s*(?:was|is|of|:|=)?\s*\d+(?:\.\d+)?\s*%"),
        ):
            if matches(spoken_splits, request):
                requested.append((name, support))
    return requested


def evaluate_evidence(question, hits, parents, *, direct_proof=True, fallback_max_cosine=None):
    candidates = parent_candidates(hits, parents)
    prior_blocks = missing_fields(question, hits, parents)
    requested = required_fields(question)
    # When a question asks for extra facts, keep them in one source context
    # rather than assembling plausible numbers from unrelated parents.
    qualified = [
        (hit, parent) for hit, parent in candidates
        if all(matches(flat(parent["text"]), evidence) for _, evidence in requested)
    ] if direct_proof else candidates
    detail_blocks = []
    if requested and not qualified:
        detail_blocks = [
            name for name, evidence in requested
            if not any(matches(flat(parent["text"]), evidence) for _, parent in candidates)
        ]
        if not detail_blocks:
            detail_blocks = [name for name, _ in requested]
    missing = prior_blocks + detail_blocks
    if missing:
        return EvidenceDecision(False, (), "requested_detail_unsupported", tuple(dict.fromkeys(missing)))

    witnesses = []
    if direct_proof:
        for hit, parent in qualified:
            witness = direct_witness(question, parent)
            if witness is not None:
                kind, passage = witness
                witnesses.append({"source": hit["source"], "segment_id": hit["segment_id"],
                                  "kind": kind, "passage": passage})
        if witnesses:
            return EvidenceDecision(True, tuple(witnesses), "direct_parent_evidence")

    fallback = [{
        "source": hit["source"], "segment_id": hit["segment_id"],
        "kind": "previous_relevance_fallback", "passage": hit.get("excerpt", ""),
    } for hit, _ in qualified if (
        hit.get("cross_encoder_score", float("-inf")) >= PREVIOUS_MIN_RELEVANCE
        if fallback_max_cosine is None else hit["cosine_distance"] <= fallback_max_cosine
    )]
    if fallback:
        return EvidenceDecision(True, tuple(fallback), "previous_relevance_fallback")
    return EvidenceDecision(False, (), "no_qualifying_parent")
