from pathlib import Path
from tempfile import TemporaryDirectory
import shutil

import pytest

from app.config import CHROMA_DIR
from app.cross_encoder import DIRECTORY, load
from app.evidence_evaluation import SourceSignal, decide, missing_fields, scored
from app.model_assets import MODEL_DIR
from app.retrieval_experiment import LexicalIndex, expand, retrieve_cross_reranked
from app.retriever import open_retriever


def test_expansion_is_targeted():
    assert expand("What changes when a model memorises accidental quirks of its training sample?").endswith(
        "training noise, generalisation and new data."
    )
    unchanged = "What is the sigmoid formula?"
    assert expand(unchanged) == unchanged


def test_exact_requests_need_the_requested_field():
    parents = {
        "bank": {"text": "Scaled income and credit history were used for five neighbours."},
        "fig": {"text": "The early-stop line is near 76.",
                "source": {"manual_review": ["The exact early-stop epoch is not printed."]}},
        "fit": {"text": "The house is priced at 220 thousand dollars."},
    }
    hits = [{"source": {"original_record_id": pid}} for pid in parents]
    assert missing_fields("Give the exact annual salaries.", hits, parents) == ["individual earnings"]
    assert "early-stop epoch (source flags precision as unverified)" in missing_fields(
        "What exact epoch is the early stop?", hits, parents
    )
    assert missing_fields("What is the price of a 70 m² house aged 5 years?", hits, parents) == []


def test_relevance_and_supported_evidence_are_separate():
    positive = {
        "id": "in", "gold": True, "gold_id": "definition", "rank": 1,
        "signals": ([SourceSignal(.84, .25, ("definition",), 7.0),
                     SourceSignal(.51, .30, ("background",), 2.0)], [], []),
    }
    negative = {
        "id": "out", "gold": None, "gold_id": None, "rank": None,
        "signals": ([SourceSignal(.45, .48, ("nearby",), 6.0)], [], ["exact coordinates"]),
    }
    raw = scored([positive, negative], "cosine_only", .6, 0)
    assert raw["accepted_with_gold_in_top_5"] == 1
    assert raw["gold_parents_passing_evidence_screen"] == 0
    assert decide(negative, "cross_relevance", 2, 5)
    assert not decide(negative, "cross_field_guard", 2, 5)
    improved = scored([positive, negative], "cross_field_guard", 2, 5)
    assert improved["gold_parents_passing_evidence_screen"] == 1
    assert improved["out_of_book_rejected"] == 1


def test_cross_encoder_recovers_overfitting_source():
    if not all(path.is_file() for path in (
        DIRECTORY / "model.safetensors", MODEL_DIR / "model.safetensors", CHROMA_DIR / "chroma.sqlite3"
    )):
        pytest.skip("Prepare both pinned local models and the active v2 index.")
    question = "What changes when a model memorises accidental quirks of its training sample?"
    with TemporaryDirectory() as temp:
        copy = Path(temp) / "i"
        shutil.copytree(CHROMA_DIR, copy)
        with open_retriever(copy) as retriever:
            hits = retrieve_cross_reranked(
                retriever, load(), LexicalIndex(retriever.segments.values()), question
            )
    assert hits[0].source["pdf_page"] == 16
    assert "Definition 3.3.1 (Overfitting)" in hits[0].parent["text"]
    assert hits[0].cosine_distance > .8  # distance for the original question, before expansion
