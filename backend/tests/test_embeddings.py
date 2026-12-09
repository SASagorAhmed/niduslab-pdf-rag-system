import json

import numpy as np
import pytest

from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import DIMENSIONS, LocalEmbedder, generate, read_jsonl, validate_vectors
from app.model_assets import MODEL_DIR


def test_vector_validation():
    good = np.zeros((1, DIMENSIONS), dtype=np.float32)
    good[0, 0] = 1
    validate_vectors(good, 1)
    with pytest.raises(ValueError, match="shape"):
        validate_vectors(good[:, :-1], 1)
    with pytest.raises(ValueError, match="shape"):
        validate_vectors(good, 2)
    for invalid in (np.nan, np.inf):
        bad = good.copy()
        bad[0, 0] = invalid
        with pytest.raises(ValueError, match="NaN or infinite"):
            validate_vectors(bad, 1)


@pytest.fixture(scope="module")
def require_local_model():
    if not (MODEL_DIR / "model.safetensors").is_file():
        pytest.skip("Download the pinned model with python -m app.embeddings --download-model.")


def test_model_input_limit_and_consistency(require_local_model):
    embedder = LocalEmbedder()
    boundary = " ".join(["word"] * 254)
    assert embedder.input_lengths([boundary]) == [256]
    with pytest.raises(ValueError, match="257 word-pieces"):
        embedder.encode([boundary + " word"])
    text = "Which two algorithms are slow to scale to large datasets?"
    single = embedder.encode([text])
    duplicate = embedder.encode([text, text])
    assert single.shape == (1, DIMENSIONS)
    np.testing.assert_allclose(duplicate, np.repeat(single, 2, axis=0), atol=1e-6, rtol=0)


def test_full_artifact_preserves_order_and_record_links(require_local_model, tmp_path):
    if not (ACTIVE_CHUNKED_DIR / "segments.jsonl").is_file():
        pytest.skip("Generate Phase 5 chunks first.")
    first, again = tmp_path / "first", tmp_path / "again"
    report = generate(ACTIVE_CHUNKED_DIR, first)
    repeated = generate(ACTIVE_CHUNKED_DIR, again)
    assert report["artifact_sha256"] == repeated["artifact_sha256"]
    assert report["segments_embedded"] == 177
    vectors = np.load(first / "vectors.npy", allow_pickle=False)
    validate_vectors(vectors, 177)
    segments = read_jsonl(ACTIVE_CHUNKED_DIR / "segments.jsonl")
    refs = read_jsonl(first / "references.jsonl")
    assert [ref["row"] for ref in refs] == list(range(177))
    assert [ref["segment_id"] for ref in refs] == [segment["id"] for segment in segments]
    assert [ref["original_record_id"] for ref in refs] == [segment["original_record_id"] for segment in segments]
    assert len({ref["segment_id"] for ref in refs}) == 177
    assert max(ref["word_pieces"] for ref in refs) <= 256
    assert json.loads((first / "embedding_report.json").read_text(encoding="utf-8")) == report
