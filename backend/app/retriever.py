"""Local child-segment retrieval and complete parent resolution."""

import re
from contextlib import contextmanager
from dataclasses import dataclass
from math import isfinite

from app.cache import BoundedLRU, cache_key, get_preloaded_embedder
from app.config import ACTIVE_CHUNKED_DIR, CHROMA_DIR
from app.embeddings import LocalEmbedder, OUTPUT_DIR
from app.timing import measure
from app.vector_store import load_index_inputs, metadata, open_collection, ORIGINAL_VECTOR_KEY

DEFAULT_STRATEGY = "hybrid"
STRATEGIES = ("cosine", "metadata", "hybrid")
CANDIDATE_POOL = 12
TYPE_BONUS = 0.12
LEXICAL_BONUS = 0.12
STOP_WORDS = frozenset(
    "a an the are as at be by can did do does for from had has have how i in is it of on or "
    "that there this to was were what when where which who why will with would you your "
    "according book figure formula table example shows show".split()
)
CUES = {
    "figure": r"\b(?:figure|plot|chart|diagram|curves)\b",
    "table": r"\b(?:table|confusion matrix cells|side by side|versus|vs)\b",
    "formula": r"\b(?:formula|equation|expression)\b",
    "worked_example": r"\b(?:worked example|worked calculation)\b",
}


@dataclass(frozen=True)
class RetrievalHit:
    segment: dict
    parent: dict
    source: dict
    cosine_distance: float
    rank_score: float


def terms(text):
    words = set(re.findall(r"[^\W_]+", text.casefold()))
    return {word for word in words if len(word) > 1 and word not in STOP_WORDS}


def rank_hits(question, hits, strategy):
    if strategy == "cosine":
        return hits
    cues = {kind for kind, pattern in CUES.items() if re.search(pattern, question, re.I)}
    query_terms = terms(question)
    ranked = []
    for hit in hits[:CANDIDATE_POOL]:
        score = hit.cosine_distance
        if hit.source["content_type"] in cues:
            score -= TYPE_BONUS
        if strategy == "hybrid" and query_terms:
            overlap = len(query_terms & terms(hit.segment["text"])) / len(query_terms)
            score -= LEXICAL_BONUS * overlap
        ranked.append(RetrievalHit(hit.segment, hit.parent, hit.source, hit.cosine_distance, score))
    return sorted(ranked, key=lambda hit: hit.rank_score) + hits[CANDIDATE_POOL:]


class SemanticRetriever:
    def __init__(self, collection, embedder, records, segments):
        self.collection = collection
        self.embedder = embedder
        self.parents = {record["id"]: record for record in records}
        self.segments = {segment["id"]: segment for segment in segments}
        self._query_cache = BoundedLRU(256)

    def retrieve(self, question, **options):
        key = (
            cache_key(question) if isinstance(question, str) else None,
            options.get("top_k", 5),
            options.get("strategy", DEFAULT_STRATEGY),
            options.get("max_cosine_distance"),
            options.get("content_type"),
        )
        if key[0] is not None:
            cached = self._query_cache.get(key)
            if cached is not None:
                return list(cached)
        hits = self.retrieve_many([question], **options)[0]
        if key[0] is not None:
            self._query_cache.set(key, tuple(hits))
        return hits

    def retrieve_many(
        self, questions, *, top_k=5, strategy=DEFAULT_STRATEGY, max_cosine_distance=None, content_type=None,
    ):
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k must be a positive integer.")
        if strategy not in STRATEGIES:
            raise ValueError(f"Unknown ranking strategy: {strategy}")
        if max_cosine_distance is not None and (
            not isfinite(max_cosine_distance) or not 0 <= max_cosine_distance <= 2
        ):
            raise ValueError("max_cosine_distance must be between 0 and 2.")
        if content_type is not None and content_type not in {s["content_type"] for s in self.segments.values()}:
            raise ValueError(f"Unknown content type: {content_type}")
        if isinstance(questions, str):
            raise ValueError("Pass a sequence of questions to retrieve_many.")
        if not questions:
            return []
        if any(not isinstance(q, str) or not q.strip() for q in questions):
            raise ValueError("Questions must be non-empty strings.")

        with measure("embedding_ms"):
            query_vectors = self.embedder.encode(questions)
        depth = top_k if strategy == "cosine" else max(top_k, CANDIDATE_POOL)
        options = {"where": {"content_type": content_type}} if content_type else {}
        data = self.collection.query(
            query_embeddings=query_vectors, n_results=min(depth, len(self.segments)),
            include=["documents", "metadatas", "distances"], **options,
        )
        results = []
        for question, ids, documents, metadatas, distances in zip(
            questions, data["ids"], data["documents"], data["metadatas"], data["distances"], strict=True
        ):
            hits = []
            for identifier, document, indexed_source, distance in zip(
                ids, documents, metadatas, distances, strict=True
            ):
                child = self.segments.get(identifier)
                if child is None:
                    raise ValueError(f"Index contains a segment outside the active corpus: {identifier}")
                parent = self.parents.get(child["original_record_id"])
                stored_source = {k: v for k, v in indexed_source.items() if k != ORIGINAL_VECTOR_KEY}
                if parent is None or document != child["text"] or stored_source != metadata(child):
                    raise ValueError(f"Segment or parent does not match the active corpus: {identifier}")
                # Use the original metadata so the unnumbered cover keeps null.
                source = {key: child[key] for key in stored_source}
                distance = float(distance)
                hits.append(RetrievalHit(child, parent, source, distance, distance))
            ranked = rank_hits(question, hits, strategy)
            if max_cosine_distance is not None:
                ranked = [hit for hit in ranked if hit.cosine_distance <= max_cosine_distance]
            results.append(ranked[:top_k])
        return results


@contextmanager
def open_retriever(db=CHROMA_DIR, *, embedder=None):
    import chromadb

    records, segments, _, report = load_index_inputs(ACTIVE_CHUNKED_DIR, OUTPUT_DIR)
    client = chromadb.PersistentClient(
        path=str(db),
        settings=chromadb.config.Settings(anonymized_telemetry=False),
    )
    try:
        collection = open_collection(client)
        if (collection.count() != len(segments)
                or collection.configuration["hnsw"]["space"] != "cosine"
                or collection.metadata.get("model_revision") != report["model_revision"]
                or collection.metadata.get("vectors_sha256") != report["artifact_sha256"]["vectors.npy"]):
            raise ValueError("Collection is not synchronized with the active transcription-v2 artifacts.")
        active_embedder = embedder if embedder is not None else (get_preloaded_embedder() or LocalEmbedder())
        yield SemanticRetriever(collection, active_embedder, records, segments)
    finally:
        client.close()
