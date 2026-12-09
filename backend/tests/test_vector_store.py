import chromadb
import pytest

from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import OUTPUT_DIR
from app import vector_store as store
from app.model_assets import MODEL_DIR


@pytest.fixture(scope="module")
def inputs():
    if not (OUTPUT_DIR / "embedding_report.json").is_file():
        pytest.skip("Generate the verified Phase 6 embeddings first.")
    return store.load_index_inputs(ACTIVE_CHUNKED_DIR, OUTPUT_DIR)


def test_persistent_cosine_index_upsert_and_rebuild(inputs, tmp_path):
    records, segments, vectors, report = inputs
    results = [store.index_document(tmp_path, *inputs, rebuild=rebuild) for rebuild in [False, False, True]]
    assert all(result["unique_records"] == 177 for result in results)
    assert all(result["dimensions"] == 384 for result in results)
    for result in results:
        for key in ("exact_original_vector_matches", "exact_document_matches", "exact_metadata_matches",
                    "valid_parent_references"):
            assert result[key] == 177
        assert result["reopen_verified"]
        assert result["cosine_index_max_component_delta"] <= store.INDEX_VECTOR_ATOL
    client = chromadb.PersistentClient(path=str(tmp_path))
    try:
        collection = store.open_collection(client)
        assert store.collection_names(client) == {store.COLLECTION_NAME}
        assert collection.configuration["hnsw"]["space"] == "cosine"
        assert collection.configuration["embedding_function"] is None
        assert store.verify_collection(collection, records, segments, vectors)["unique_records"] == 177
    finally:
        client.close()


def test_failed_staged_rebuild_preserves_published_collection(inputs, tmp_path, monkeypatch):
    store.index_document(tmp_path, *inputs)
    verify = store.verify_collection

    def fail_staged(collection, *args):
        if "_stage_" in collection.name:
            raise ValueError("Staged validation failed.")
        return verify(collection, *args)

    with monkeypatch.context() as patch:
        patch.setattr(store, "verify_collection", fail_staged)
        with pytest.raises(ValueError, match="Staged validation failed"):
            store.index_document(tmp_path, *inputs, rebuild=True)
    client = chromadb.PersistentClient(path=str(tmp_path))
    try:
        assert store.collection_names(client) == {store.COLLECTION_NAME}
        assert verify(store.open_collection(client), *inputs[:3])["unique_records"] == 177
    finally:
        client.close()


def test_five_cosine_queries(inputs, tmp_path):
    if not (MODEL_DIR / "model.safetensors").is_file():
        pytest.skip("Download the pinned MiniLM model first.")
    store.index_document(tmp_path, *inputs)
    samples = store.sample_searches(tmp_path, inputs[1], inputs[2])
    assert len(samples) == 5
    for result in samples:
        assert len(result["hits"]) == 3
        assert [hit["rank"] for hit in result["hits"]] == [1, 2, 3]
        distances = [hit["cosine_distance"] for hit in result["hits"]]
        assert distances == sorted(distances)
        for hit in result["hits"]:
            assert hit["source"]["section"]
            assert hit["source"]["pdf_page"] >= 1
            assert hit["source"]["original_record_id"]
