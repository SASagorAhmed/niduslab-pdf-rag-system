import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pytest

from app.config import ACTIVE_CHUNKED_DIR, CHROMA_DIR
from app.embeddings import read_jsonl
from app.model_assets import MODEL_DIR
from app.retrieval_evaluation import DATASET, fingerprint, metrics, resolve_gold, threshold_stats
from app.retriever import SemanticRetriever, open_retriever
from app.vector_store import ORIGINAL_VECTOR_KEY, metadata


def test_evaluation_dataset_and_gold():
    cases = json.loads(DATASET.read_text(encoding="utf-8"))
    assert len(cases) == 38
    assert len({case["id"] for case in cases}) == 38
    assert sum("mandatory" in case["tags"] for case in cases) == 4
    assert sum(case["gold"] is None for case in cases) == 8
    if not ACTIVE_CHUNKED_DIR.is_dir():
        pytest.skip("Generate transcription-v2 first.")
    records = read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
    assert len([gold for case in cases if (gold := resolve_gold(case, records))]) == 30


def test_metric_definitions():
    assert metrics([1, 2, 6, None]) == {
        "recall_at_1": 0.25, "recall_at_3": 0.5, "recall_at_5": 0.5,
        "mean_reciprocal_rank": 0.416667, "answerable_questions": 4, "correct_sources_at_5": 2,
    }
    assert threshold_stats([[]], [None], 0.6)["out_of_book_rejected"] == 1


def test_child_parent_resolution_and_threshold():
    source = {
        "pdf_page": 1, "printed_page_label": None, "section": "Cover",
        "content_type": "text", "citation_type": "text", "label": "", "word_pieces": 8,
    }
    child = {"id": "child", "original_record_id": "parent", "text": "Child text", **source}
    parent = {"id": "parent", "text": "Child text followed by the rest of the record."}

    class Embedder:
        def encode(self, questions):
            assert questions == ["Question?"]
            return np.ones((1, 384), dtype=np.float32)

    class Collection:
        def query(self, *, query_embeddings, n_results, include, **options):
            assert query_embeddings.shape == (1, 384)
            assert n_results == 1
            assert options == {"where": {"content_type": "text"}}
            return {
                "ids": [["child"]], "documents": [[child["text"]]], "distances": [[0.65]],
                "metadatas": [[{**metadata(child), ORIGINAL_VECTOR_KEY: "internal"}]],
            }

    retriever = SemanticRetriever(Collection(), Embedder(), [parent], [child])
    assert retriever.retrieve("Question?", content_type="text", max_cosine_distance=0.60) == []
    hit, = retriever.retrieve("Question?", content_type="text", top_k=10, max_cosine_distance=0.65)
    assert hit.parent is parent and hit.segment is child
    assert hit.source["printed_page_label"] is None
    assert ORIGINAL_VECTOR_KEY not in hit.source
    with pytest.raises(ValueError, match="non-empty"):
        retriever.retrieve("  ")
    with pytest.raises(ValueError, match="positive"):
        retriever.retrieve("Question?", top_k=0)
    with pytest.raises(ValueError, match="between"):
        retriever.retrieve("Question?", max_cosine_distance=2.1)
    with pytest.raises(ValueError, match="Unknown ranking"):
        retriever.retrieve("Question?", strategy="unknown")


def test_active_index_rankings_and_explicit_type_filter():
    if not (CHROMA_DIR / "chroma.sqlite3").is_file() or not (MODEL_DIR / "model.safetensors").is_file():
        pytest.skip("Build the active v2 index and download the pinned model first.")
    before = fingerprint()
    roc = "In the ROC curves figure, what are the AUCs for k-NN and logistic regression?"
    ridge = "Does ridge regression set weights to exactly zero?"
    # A short temp path keeps Windows HNSW file paths below MAX_PATH.
    with TemporaryDirectory() as temporary:
        db_copy = Path(temporary) / "i"
        shutil.copytree(CHROMA_DIR, db_copy)
        with open_retriever(db_copy) as r:
            baseline = r.retrieve(roc, strategy="cosine", top_k=2)
            selected = r.retrieve(roc, top_k=1)
            assert baseline[0].source["pdf_page"] == 26
            assert baseline[1].source["label"] == selected[0].source["label"] == "Figure 5.3.1"
            assert "AUC = 0.95" in selected[0].parent["text"]
            assert "AUC = 0.86" in selected[0].parent["text"]
            table, = r.retrieve(ridge, top_k=1, content_type="table")
            assert table.source["label"] == "Table 3.5.1"
            assert table.source["pdf_page"] == 18 and table.source["printed_page_label"] == "14"
    assert fingerprint() == before
