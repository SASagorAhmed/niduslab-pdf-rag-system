"""Independently re-encode the audited segments and inspect a private Chroma copy."""

import argparse
import base64
import hashlib
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

BACKEND = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot():
    folders = ("chunked", "extracted", "embeddings", "chroma_db", "data", "versions")
    return {
        p.relative_to(BACKEND).as_posix(): digest(p)
        for folder in folders for p in (BACKEND / folder).rglob("*") if p.is_file()
    }


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def run(version="v1"):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", ANONYMIZED_TELEMETRY="False")
    import chromadb
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer

    before = snapshot()
    archive = BACKEND / "versions" / "transcription-v1"
    corrected = BACKEND / "versions" / "transcription-v2" / "chunked"
    chunk_dir = corrected if version == "v2" else BACKEND / "chunked"
    index_root = archive if version == "v1" and archive.is_dir() else BACKEND
    embedding_dir = index_root / "embeddings"
    segments = rows(chunk_dir / "segments.jsonl")
    records = {row["id"]: row for row in rows(chunk_dir / "records.jsonl")}
    refs = rows(embedding_dir / "references.jsonl")
    vectors = np.load(embedding_dir / "vectors.npy", allow_pickle=False)
    report = json.loads((embedding_dir / "embedding_report.json").read_text(encoding="utf-8"))
    stale = set()
    if version == "v2":
        log = json.loads((corrected / "correction_log.json").read_text(encoding="utf-8"))
        stale = {item["old_segment_id"] for item in log["changes"]}
        assert len(stale) == 3 and stale.isdisjoint(r["segment_id"] for r in refs)
    assert report["model"] == "sentence-transformers/all-MiniLM-L6-v2" and report["model_revision"] == REVISION
    for files, folder in ((report["inputs"], chunk_dir), (report["artifact_sha256"], embedding_dir)):
        assert all(before[(folder / name).relative_to(BACKEND).as_posix()] == expected
                   for name, expected in files.items())
    assert vectors.dtype == np.float32 and vectors.shape == (177, 384)
    assert np.all(np.isfinite(vectors)) and len(segments) == len(refs) == len(vectors)

    model_directory = BACKEND / ".models" / "all-MiniLM-L6-v2" / REVISION
    assert digest(model_directory / "model.safetensors") == report["weights_sha256"]
    assert digest(model_directory / "tokenizer.json") == report["tokenizer_sha256"]
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    model = SentenceTransformer(str(model_directory), device="cpu", local_files_only=True,
                                trust_remote_code=False, model_kwargs={"use_safetensors": True})
    model.eval()
    assert model.max_seq_length == 256
    texts = [s["text"] for s in segments]
    lengths = [len(x) for x in model.tokenizer([t.strip() for t in texts],
               truncation=False, padding=False, verbose=False)["input_ids"]]
    assert lengths == [s["word_pieces"] for s in segments] and max(lengths) == 255
    independent = model.encode(texts, batch_size=16, precision="float32", normalize_embeddings=True,
                               prompt="", show_progress_bar=False, device="cpu", convert_to_numpy=True)
    matching_rows = int(np.all(vectors.view(np.uint32) == independent.view(np.uint32), axis=1).sum())
    independent_delta = float(np.max(np.abs(vectors - independent)))
    assert independent.shape == vectors.shape and independent_delta <= 1e-6

    with TemporaryDirectory() as scratch:
        copy = Path(scratch) / "database"
        shutil.copytree(index_root / "chroma_db", copy)
        client = chromadb.PersistentClient(path=str(copy))
        try:
            assert {c.name for c in client.list_collections()} == {"machine_learning_essentials"}
            collection = client.get_collection("machine_learning_essentials", embedding_function=None)
            assert collection.configuration["hnsw"]["space"] == "cosine"
            assert collection.count() == 177
            data = collection.get(include=["documents", "embeddings", "metadatas"])
            by_id = {identifier: row for row, identifier in enumerate(data["ids"])}
            assert len(by_id) == 177 and set(by_id) == {s["id"] for s in segments}
            assert stale.isdisjoint(by_id)
            search_vectors = np.asarray(data["embeddings"], dtype=np.float32)
            assert search_vectors.shape == (177, 384) and np.all(np.isfinite(search_vectors))
            lookup = [by_id[s["id"]] for s in segments]
            indexed_delta = float(np.max(np.abs(search_vectors[lookup] - vectors)))
            assert indexed_delta <= 1e-7
            keys = ("original_record_id", "content_type", "citation_type", "section", "label", "pdf_page",
                    "printed_page_label", "word_pieces")
            for row, (seg, ref, index) in enumerate(zip(segments, refs, lookup, strict=True)):
                meta = data["metadatas"][index]
                assert ref["row"] == row and ref["segment_id"] == seg["id"]
                assert ref["original_record_id"] in records and data["documents"][index] == seg["text"]
                for key in keys:
                    assert ref[key] == seg[key]
                    assert meta[key] == ("" if seg[key] is None else seg[key])
                original = base64.b64decode(meta["original_vector_f32le"], validate=True)
                assert original == vectors[row].astype("<f4", copy=False).tobytes()
        finally:
            client.close()

    assert before == snapshot(), "An existing source artifact changed."
    return {
        "status": "PASS", "version": version, "old_segment_ids_confirmed_absent": len(stale),
        "embeddings_and_chroma_records": 177, "dimensions": 384,
        "independently_regenerated_bitwise_equal_rows": matching_rows,
        "max_independent_regeneration_delta": independent_delta,
        "max_chroma_search_vector_delta": indexed_delta,
        "chroma_exact_original_vector_bytes": 177,
        "exact_documents_metadata_and_resolved_parent_links": 177,
        "nonfinite_values": 0, "model_input_word_pieces": [min(lengths), max(lengths)],
        "existing_files_sha256_unchanged": len(before),
        "chroma_opened_from": "temporary copy of persistent files", "generation": "offline CPU",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--version", choices=("v1", "v2"), default="v1")
    args = parser.parse_args()
    results = run(args.version)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(results, output, indent=2)
    print(json.dumps(results, indent=2))
