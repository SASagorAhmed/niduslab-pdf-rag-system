"""Offline Phase 8.1 ranking experiments on the immutable v2 corpus."""

import json
import re
import shutil
from collections import Counter
from dataclasses import replace
from math import log
from pathlib import Path
from statistics import mean, median, quantiles
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from app import cross_encoder
from app.config import CHROMA_DIR
from app.retrieval_evaluation import DATASET, EVAL_DIR, expected_rank, fingerprint, hit_summary, metrics, resolve_gold
from app.retriever import CUES, LEXICAL_BONUS, TYPE_BONUS, open_retriever, rank_hits, terms
from app.timing import measure

EXTENSION = EVAL_DIR / "retrieval_extension_8_1.json"
RAW_RESULTS = EVAL_DIR / "retrieval_rankings_8_1.json"
CROSS_DEPTH = 24
STRATEGIES = ("phase8_hybrid", "expanded_hybrid", "hybrid_100", "lexical_bm25",
              "hybrid_rrf", "expanded_rrf", "cross_encoder_12", "cross_encoder_24")


def expand(question):
    patterns = (
        r"\boverfit\w*\b",
        r"\b(?:memori[sz]\w*|accidental|quirks?|peculiarit\w*)\b.*\b(?:samples?|examples?|training|data)\b",
        r"\b(?:training|samples?)\b.*\b(?:quirks?|noise|unfamiliar)\b",
        r"\b(?:fitting|fit)\b.*\b(?:sample|training)\b.*\bnoise\b",
    )
    if any(re.search(pattern, question, re.I) for pattern in patterns):
        return question + " Overfitting: training noise, generalisation and new data."
    return question


def lexical_tokens(text):
    result = []
    for word in re.findall(r"[^\W_]{2,}", text.casefold()):
        if word not in terms(word):
            continue
        if len(word) >= 5:
            word = re.sub(r"(?:ing|ed|es|s)$", "", word)
        result.append(word)
    return result


class LexicalIndex:
    """Small in-memory BM25 index over the same segment text."""

    def __init__(self, segments):
        self.documents = {item["id"]: Counter(lexical_tokens(item["text"])) for item in segments}
        self.lengths = {key: sum(counts.values()) for key, counts in self.documents.items()}
        self.average = mean(self.lengths.values())
        frequencies = Counter(token for counts in self.documents.values() for token in counts)
        n = len(self.documents)
        self.idf = {word: log(1 + (n - count + 0.5) / (count + 0.5)) for word, count in frequencies.items()}

    def rank(self, question, semantic):
        words = set(lexical_tokens(question))
        def score(hit):
            identifier = hit.segment["id"]
            doc = self.documents[identifier]
            norm = 1.2 * (0.25 + 0.75 * self.lengths[identifier] / self.average)
            return sum(self.idf[w] * doc[w] * 2.2 / (doc[w] + norm) for w in words if doc[w])
        return sorted(semantic, key=score, reverse=True)


def fuse(dense, lexical):
    lexical_rank = {hit.segment["id"]: rank for rank, hit in enumerate(lexical, 1)}
    dense_rank = {hit.segment["id"]: rank for rank, hit in enumerate(dense, 1)}
    return sorted(dense, key=lambda h: -sum(
        1 / (10 + ranking[h.segment["id"]]) for ranking in (dense_rank, lexical_rank)
    ))


def wide_hybrid(question, hits):
    cues = {kind for kind, pattern in CUES.items() if re.search(pattern, question, re.I)}
    wanted = terms(question)
    return sorted(hits[:100], key=lambda hit: (
        hit.cosine_distance - TYPE_BONUS * (hit.source["content_type"] in cues)
        - LEXICAL_BONUS * len(wanted & terms(hit.segment["text"])) / max(len(wanted), 1)
    )) + hits[100:]


def cross_order(hits, scores, depth):
    ranked = [replace(hits[i], rank_score=-float(scores[i]))
              for i in sorted(range(depth), key=lambda i: -scores[i])]
    return ranked + hits[depth:]


def retrieve_cross_reranked(retriever, reranker, lexical, question, top_k=5):
    """Use the evaluated 12-pair reranker without changing Phase 8's default."""
    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
        raise ValueError("top_k must be a positive integer.")
    reformulation = expand(question)
    n = len(retriever.segments)
    original = retriever.retrieve(question, top_k=n, strategy="cosine")
    dense = original if reformulation == question else retriever.retrieve(
        reformulation, top_k=n, strategy="cosine"
    )
    candidates = fuse(dense, lexical.rank(reformulation, dense))
    depth = min(12, len(candidates))
    if not depth:
        return []
    with measure("cross_encoder_ms"):
        scores = reranker.predict([(question, h.segment["text"]) for h in candidates[:depth]],
                                  batch_size=12, show_progress_bar=False)
    if not np.all(np.isfinite(scores)):
        raise ValueError("Cross-encoder returned a nonfinite score.")
    raw = {hit.segment["id"]: hit.cosine_distance for hit in original}
    return [replace(hit, cosine_distance=raw[hit.segment["id"]])
            for hit in cross_order(candidates, scores, depth)[:top_k]]


def latency(numbers):
    return {
        "mean_ms": round(mean(numbers), 2), "median_ms": round(median(numbers), 2),
        "p95_ms": round(quantiles(numbers, n=100, method="inclusive")[94], 2),
    }


def time_call(function, *args, **kwargs):
    start = perf_counter()
    output = function(*args, **kwargs)
    return output, (perf_counter() - start) * 1000


def rank_all():
    previous = json.loads(DATASET.read_text(encoding="utf-8"))
    extension = json.loads(EXTENSION.read_text(encoding="utf-8"))
    cases = previous + extension
    before = fingerprint()
    detail = []
    with TemporaryDirectory() as temp:
        copy = Path(temp) / "i"
        shutil.copytree(CHROMA_DIR, copy)
        with open_retriever(copy) as retriever:
            reranker = cross_encoder.load()
            lexical = LexicalIndex(retriever.segments.values())
            # Warm both CPU models before timing. Cross-encoder processing
            # scores a query and a passage together rather than indexing vectors.
            retriever.retrieve("Model warmup.", strategy="cosine")
            reranker.predict([("Model warmup.", "Short sample.")], show_progress_bar=False)
            for i, case in enumerate(cases):
                question = case["question"]
                reformulation = expand(question)
                gold = resolve_gold(case, retriever.parents.values())
                dense, dense_ms = time_call(retriever.retrieve, question, top_k=len(retriever.segments), strategy="cosine")
                base, base_ms = time_call(rank_hits, question, dense, "hybrid")
                if reformulation != question:
                    expanded_dense, expanded_ms = time_call(
                        retriever.retrieve, reformulation, top_k=len(retriever.segments), strategy="cosine"
                    )
                    original_distances = {h.segment["id"]: h.cosine_distance for h in dense}
                    # Expansion is a recall tool. It must not lower the raw
                    # cosine distance used to judge evidence for the original question.
                    expanded_rank, expanded_rank_ms = time_call(rank_hits, reformulation, expanded_dense, "hybrid")
                else:
                    expanded_dense, expanded_ms = dense, dense_ms
                    expanded_rank, expanded_rank_ms = base, base_ms
                    original_distances = None
                wide, wide_ms = time_call(wide_hybrid, question, dense)
                bm25, bm25_ms = time_call(lexical.rank, question, dense)
                fused, fuse_ms = time_call(fuse, dense, bm25)
                if reformulation != question:
                    extra_lexical, extra_ms = time_call(lexical.rank, reformulation, expanded_dense)
                    extra, extra_fuse_ms = time_call(fuse, expanded_dense, extra_lexical)
                    extra_total = dense_ms + expanded_ms + extra_ms + extra_fuse_ms
                else:
                    extra, extra_total = fused, dense_ms + bm25_ms + fuse_ms
                scores, cross_ms = time_call(
                    reranker.predict, [(question, h.segment["text"]) for h in extra[:CROSS_DEPTH]],
                    batch_size=12, show_progress_bar=False,
                )
                short_scores, cross_short_ms = time_call(
                    reranker.predict, [(question, h.segment["text"]) for h in extra[:12]],
                    batch_size=12, show_progress_bar=False,
                )
                if not np.all(np.isfinite(scores)) or not np.all(np.isfinite(short_scores)):
                    raise ValueError("Cross-encoder returned a nonfinite score.")
                permutations = {
                    "phase8_hybrid": (base, dense_ms + base_ms),
                    "expanded_hybrid": (expanded_rank, expanded_ms + expanded_rank_ms + (dense_ms if original_distances else 0)),
                    "hybrid_100": (wide, dense_ms + wide_ms),
                    "lexical_bm25": (bm25, dense_ms + bm25_ms),
                    "hybrid_rrf": (fused, dense_ms + bm25_ms + fuse_ms),
                    "expanded_rrf": (extra, extra_total),
                    "cross_encoder_12": (cross_order(extra, short_scores, 12), extra_total + cross_short_ms),
                    "cross_encoder_24": (cross_order(extra, scores, 24), extra_total + cross_ms),
                }
                observed = {}
                for strategy, (hits, elapsed) in permutations.items():
                    excerpts = [hit_summary(hit) for hit in hits[:5]]
                    if strategy.startswith("cross_encoder"):
                        for excerpt, hit in zip(excerpts, hits[:5], strict=True):
                            excerpt["cross_encoder_score"] = round(-hit.rank_score, 6)
                    if strategy not in ("phase8_hybrid", "expanded_hybrid"):
                        for excerpt in excerpts:
                            excerpt.pop("ranking_score", None)
                    if original_distances is not None and strategy in (
                        "expanded_hybrid", "expanded_rrf", "cross_encoder_12", "cross_encoder_24"
                    ):
                        for hit in excerpts:
                            hit["cosine_distance"] = round(original_distances[hit["segment_id"]], 6)
                    observed[strategy] = {
                        "expected_rank": expected_rank(hits, gold) if gold else None,
                        "elapsed_ms": round(elapsed, 4), "top_5": excerpts,
                    }
                detail.append({**case, "split": "phase8" if i < len(previous) else "extension",
                               "gold_parent_id": gold, "expansion": reformulation, "observed": observed})
                if (i + 1) % 10 == 0:
                    print(f"Scored {i + 1}/{len(cases)} questions.", flush=True)

    assert before == fingerprint(), "Active corpus or index files changed."
    return {
        "question_count": len(cases), "fingerprints": before,
        "cross_encoder": {"model": cross_encoder.MODEL, "revision": cross_encoder.REVISION,
                          "candidate_depths": [12, 24], "max_pair_word_pieces": 320},
        "strategies": {
            name: {
                **metrics([q["observed"][name]["expected_rank"] for q in detail if q["gold"]]),
                "latency": latency([q["observed"][name]["elapsed_ms"] for q in detail]),
            } for name in STRATEGIES
        },
        "questions": detail,
    }


if __name__ == "__main__":
    result = rank_all()
    RAW_RESULTS.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, result in result["strategies"].items():
        print(name, result)
