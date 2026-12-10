"""Index verified local embeddings in a persistent ChromaDB cosine collection."""

import argparse
import base64
import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from filelock import FileLock

from app.chunker import MODEL, REVISION
from app.config import ACTIVE_CHUNKED_DIR, CHROMA_DIR
from app.embeddings import (
    DIMENSIONS, META_FIELDS, OUTPUT_DIR, LocalEmbedder, file_sha256,
    load_inputs, read_jsonl, validate_vectors,
)

COLLECTION_NAME = "machine_learning_essentials"
BACKUP_NAME = COLLECTION_NAME + "_rebuild_backup"
BATCH_SIZE = 64
INDEX_VECTOR_ATOL = 1e-7
ORIGINAL_VECTOR_KEY = "original_vector_f32le"
SAMPLE_QUERIES = (
    ("Which algorithms are slow to scale to big data?", 47, "table", "Table A.1.1"),
    ("Does ridge regression set weights exactly to zero, or is that lasso?", 18, "table", "Table 3.5.1"),
    ("Loan decision tree: income above 40k and debt ratio 0.5. Approve or reject?", 33, "figure", "Figure 7.1.1"),
    ("Using the house-price fitted model, what is the price of a 70 m² house aged 5 years?", 16, "worked_example", ""),
    ("In the ROC curves figure, what are the AUCs for k-NN and logistic regression?", 27, "figure", "Figure 5.3.1"),
)


def load_index_inputs(chunked, embeddings):
    report = json.loads((embeddings / "embedding_report.json").read_text(encoding="utf-8"))
    if (report["model"], report["model_revision"], report["dimensions"]) != (MODEL, REVISION, DIMENSIONS):
        raise ValueError("Embedding artifact uses an unexpected model, revision or dimension.")
    for directory, fingerprints in ((chunked, report["inputs"]), (embeddings, report["artifact_sha256"])):
        for name, digest in fingerprints.items():
            if file_sha256(directory / name) != digest:
                raise ValueError(f"Verification hash mismatch for {name}.")
    records, segments = load_inputs(chunked)
    references = read_jsonl(embeddings / "references.jsonl")
    vectors = np.load(embeddings / "vectors.npy", allow_pickle=False)
    validate_vectors(vectors, len(segments))
    if len(references) != len(segments) or len(segments) != report["segments_embedded"]:
        raise ValueError("Segment, reference and embedding counts disagree.")
    for row, (segment, reference) in enumerate(zip(segments, references, strict=True)):
        if (
            reference["row"] != row or reference["segment_id"] != segment["id"]
            or reference["original_record_id"] != segment["original_record_id"]
            or reference["word_pieces"] != segment["word_pieces"]
            or any(reference[key] != segment[key] for key in META_FIELDS)
        ):
            raise ValueError(f"Embedding reference does not match segment at row {row}.")
    return records, segments, vectors, report


def metadata(segment):
    # Chroma accepts scalar values but not null. An empty printed label denotes
    # the unnumbered cover. The original JSON keeps the original null.
    return {
        **{key: segment[key] if segment[key] is not None else "" for key in META_FIELDS},
        "original_record_id": segment["original_record_id"],
        "word_pieces": segment["word_pieces"],
    }


def stored_metadata(segment, vector):
    return {
        **metadata(segment),
        ORIGINAL_VECTOR_KEY: base64.b64encode(vector.astype("<f4", copy=False).tobytes()).decode("ascii"),
    }


def cosine_collection(client, name, embedding_report):
    return client.create_collection(
        name=name, embedding_function=None,
        configuration={"hnsw": {"space": "cosine", "sync_threshold": 100}},
        metadata={"title": "Machine Learning Essentials", "model": MODEL, "model_revision": REVISION,
                  "dimensions": DIMENSIONS, "vectors_sha256": embedding_report["artifact_sha256"]["vectors.npy"]},
    )


def collection_names(client):
    return {collection.name for collection in client.list_collections()}


def open_collection(client, name=COLLECTION_NAME):
    return client.get_collection(name=name, embedding_function=None)


def upsert_rows(collection, segments, vectors):
    if collection.configuration["hnsw"]["space"] != "cosine":
        raise ValueError("Collection does not use cosine distance.")
    for start in range(0, len(segments), BATCH_SIZE):
        end = start + BATCH_SIZE
        batch = segments[start:end]
        collection.upsert(
            ids=[segment["id"] for segment in batch], embeddings=vectors[start:end],
            documents=[segment["text"] for segment in batch],
            metadatas=[
                stored_metadata(segment, vector)
                for segment, vector in zip(batch, vectors[start:end], strict=True)
            ],
        )


def verify_collection(collection, records, segments, vectors):
    if collection.configuration["hnsw"]["space"] != "cosine":
        raise ValueError("Collection distance metric is not cosine.")
    complete_ids = {record["id"] for record in records}
    stored = collection.get(include=["embeddings", "documents", "metadatas"])
    row_by_id = {identifier: i for i, identifier in enumerate(stored["ids"])}
    if collection.count() != len(segments) or len(row_by_id) != len(segments):
        raise ValueError("Collection count differs from the number of unique source segments.")
    if row_by_id.keys() != {segment["id"] for segment in segments}:
        raise ValueError("Missing or unexpected segment IDs in ChromaDB.")
    actual = np.asarray(stored["embeddings"], dtype=np.float32)
    validate_vectors(actual, len(segments))
    exact_search_vectors = 0
    max_delta = 0.0
    for row, segment in enumerate(segments):
        stored_row = row_by_id[segment["id"]]
        search_vector = actual[stored_row]
        original = vectors[row]
        exact_search_vectors += search_vector.tobytes() == original.tobytes()
        delta = float(np.max(np.abs(search_vector - original)))
        max_delta = max(max_delta, delta)
        if delta > INDEX_VECTOR_ATOL:
            raise ValueError(f"Cosine index vector drift is above tolerance for {segment['id']}.")
        if stored["documents"][stored_row] != segment["text"]:
            raise ValueError(f"Document mismatch for {segment['id']}.")
        stored_meta = dict(stored["metadatas"][stored_row])
        raw_vector = base64.b64decode(stored_meta.pop(ORIGINAL_VECTOR_KEY, ""), validate=True)
        if raw_vector != original.astype("<f4", copy=False).tobytes():
            raise ValueError(f"Exact original vector mismatch for {segment['id']}.")
        if stored_meta != metadata(segment) or stored_meta["original_record_id"] not in complete_ids:
            raise ValueError(f"Invalid source metadata for {segment['id']}.")
    return {"unique_records": len(row_by_id), "dimensions": DIMENSIONS,
            "exact_original_vector_matches": len(segments), "exact_document_matches": len(segments),
            "bitwise_equal_search_vectors": exact_search_vectors,
            "cosine_index_max_component_delta": max_delta,
            "cosine_index_component_tolerance": INDEX_VECTOR_ATOL,
            "exact_metadata_matches": len(segments), "valid_parent_references": len(segments)}


def restore_backup(client):
    failed_name = f"{COLLECTION_NAME}_failed_{uuid4().hex}"
    has_candidate = COLLECTION_NAME in collection_names(client)
    if has_candidate:
        open_collection(client).modify(name=failed_name)
    try:
        open_collection(client, BACKUP_NAME).modify(name=COLLECTION_NAME)
    except Exception:
        if has_candidate:
            open_collection(client, failed_name).modify(name=COLLECTION_NAME)
        raise
    if has_candidate:
        client.delete_collection(failed_name)


def recover_interrupted_rebuild(client, records, segments, vectors):
    names = collection_names(client)
    if BACKUP_NAME not in names:
        return
    if COLLECTION_NAME in names:
        try:
            verify_collection(open_collection(client), records, segments, vectors)
        except ValueError:
            restore_backup(client)
        else:
            client.delete_collection(BACKUP_NAME)
    else:
        restore_backup(client)


def rebuild_collection(client, records, segments, vectors, embedding_report):
    staging_name = f"{COLLECTION_NAME}_stage_{uuid4().hex}"
    staged = cosine_collection(client, staging_name, embedding_report)
    try:
        upsert_rows(staged, segments, vectors)
        verify_collection(staged, records, segments, vectors)
        if COLLECTION_NAME in collection_names(client):
            open_collection(client).modify(name=BACKUP_NAME)
        try:
            staged.modify(name=COLLECTION_NAME)
        except Exception:
            if BACKUP_NAME in collection_names(client):
                open_collection(client, BACKUP_NAME).modify(name=COLLECTION_NAME)
            raise
    finally:
        if staging_name in collection_names(client):
            client.delete_collection(staging_name)


def _persistent_client(db):
    import chromadb

    return chromadb.PersistentClient(
        path=str(db),
        settings=chromadb.config.Settings(anonymized_telemetry=False),
    )


def index_document(db, records, segments, vectors, embedding_report, rebuild=False):
    db.mkdir(parents=True, exist_ok=True)
    with FileLock(str(db / ".index.lock"), timeout=30):
        client = _persistent_client(db)
        try:
            recover_interrupted_rebuild(client, records, segments, vectors)
            names = collection_names(client)
            if rebuild or COLLECTION_NAME not in names:
                # Creation and rebuild use the same staged, verified publication.
                rebuild_collection(client, records, segments, vectors, embedding_report)
            else:
                collection = open_collection(client)
                expected_ids = {segment["id"] for segment in segments}
                if not set(collection.get(include=[])["ids"]).issubset(expected_ids):
                    raise ValueError("Index contains stale IDs; rerun with --rebuild.")
                if collection.metadata.get("vectors_sha256") != embedding_report["artifact_sha256"]["vectors.npy"]:
                    raise ValueError("Index uses a different vector artifact; rerun with --rebuild.")
                upsert_rows(collection, segments, vectors)
        finally:
            client.close()

        client = _persistent_client(db)
        try:
            stats = verify_collection(open_collection(client), records, segments, vectors)
            if BACKUP_NAME in collection_names(client):
                client.delete_collection(BACKUP_NAME)
        except Exception:
            if BACKUP_NAME in collection_names(client):
                restore_backup(client)
            raise
        finally:
            client.close()
    return {**stats, "reopen_verified": True}


def sample_searches(db, segments, vectors):
    embedder = LocalEmbedder()
    query_vectors = embedder.encode([question for question, *_ in SAMPLE_QUERIES])
    client = _persistent_client(db)
    try:
        collection = open_collection(client)
        result = collection.query(query_embeddings=query_vectors, n_results=3,
                                  include=["documents", "metadatas", "distances"])
    finally:
        client.close()
    rows = {segment["id"]: i for i, segment in enumerate(segments)}
    samples = []
    for i, (question, page, kind, label) in enumerate(SAMPLE_QUERIES):
        hits = []
        expected_rank = None
        query = query_vectors[i]
        oracle = 1 - (vectors @ query) / (np.linalg.norm(vectors, axis=1) * np.linalg.norm(query))
        for rank, (identifier, source, distance) in enumerate(zip(
            result["ids"][i], result["metadatas"][i], result["distances"][i], strict=True
        ), 1):
            if not np.isclose(distance, oracle[rows[identifier]], atol=3e-6, rtol=0):
                raise ValueError("Chroma distance disagrees with direct cosine calculation.")
            if (source["pdf_page"], source["content_type"], source["label"]) == (page, kind, label):
                expected_rank = expected_rank or rank
            hits.append({"rank": rank, "segment_id": identifier, "cosine_distance": round(distance, 6),
                         "source": {key: value for key, value in source.items() if key != ORIGINAL_VECTOR_KEY}})
        samples.append({"question": question, "expected": {"pdf_page": page, "type": kind, "label": label},
                        "expected_rank": expected_rank, "hits": hits})
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunked", type=Path, default=ACTIVE_CHUNKED_DIR)
    parser.add_argument("--embeddings", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--db", type=Path, default=CHROMA_DIR)
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--sample-searches", action="store_true")
    args = parser.parse_args()
    if any(args.db.resolve().is_relative_to(path.resolve()) for path in (args.chunked, args.embeddings)):
        parser.error("Place the database outside the input artifact directories.")
    records, segments, vectors, embedding_report = load_index_inputs(args.chunked, args.embeddings)
    stats = index_document(args.db, records, segments, vectors, embedding_report, args.rebuild)
    report = {
        "collection": COLLECTION_NAME, "metric": "cosine",
        "model": MODEL, "model_revision": REVISION,
        "mode": "rebuild" if args.rebuild else "upsert",
        "vector_artifact_sha256": embedding_report["artifact_sha256"]["vectors.npy"], **stats,
    }
    if args.sample_searches:
        report["sample_searches"] = sample_searches(args.db, segments, vectors)
    report_path = args.db / "index_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
