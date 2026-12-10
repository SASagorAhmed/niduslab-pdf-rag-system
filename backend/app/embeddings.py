"""Generate reproducible local vectors for verified searchable segments."""

import argparse
import hashlib
import json
import os
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from app.chunker import MODEL, MODEL_LIMIT, REVISION, TOKENIZER_HASH
from app.config import ACTIVE_CHUNKED_DIR, BACKEND_DIR, EMBEDDINGS_DIR
from app.model_assets import FILES, MODEL_DIR, prepare_model

OUTPUT_DIR = EMBEDDINGS_DIR
DIMENSIONS = 384
BATCH_SIZE = 16
CPU_THREADS = 2
CONSISTENCY_ATOL = 1e-6
META_FIELDS = ("pdf_page", "printed_page_label", "section", "content_type", "label", "citation_type")


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class LocalEmbedder:
    """Shared document and query encoder. Inference needs only local files."""

    def __init__(self, directory=MODEL_DIR):
        import torch
        from sentence_transformers import SentenceTransformer

        prepare_model(directory)
        if file_sha256(directory / "tokenizer.json") != TOKENIZER_HASH:
            raise ValueError("The model tokenizer differs from the verified chunking tokenizer.")
        threads = max(1, int(os.environ.get("NIDUS_CPU_THREADS", str(CPU_THREADS))))
        torch.set_num_threads(threads)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass
        torch.use_deterministic_algorithms(True)
        self.model = SentenceTransformer(
            str(directory), device="cpu", local_files_only=True, trust_remote_code=False,
            model_kwargs={"use_safetensors": True},
        )
        self.model.eval()
        if self.model.max_seq_length != MODEL_LIMIT:
            raise ValueError("Unexpected MiniLM sequence limit.")
        if self.model.get_sentence_embedding_dimension() != DIMENSIONS:
            raise ValueError("Unexpected MiniLM embedding dimension.")

    def input_lengths(self, texts):
        if not texts or any(not isinstance(text, str) or not text.strip() for text in texts):
            raise ValueError("Provide non-empty text for each embedding.")
        # Sentence Transformers strips whitespace at its tokenizer boundary.
        ids = self.model.tokenizer(
            [text.strip() for text in texts], truncation=False, padding=False,
            add_special_tokens=True, verbose=False,
        )["input_ids"]
        lengths = [len(row) for row in ids]
        for row, length in enumerate(lengths, start=1):
            if length > MODEL_LIMIT:
                raise ValueError(f"Input {row} has {length} word-pieces; limit is {MODEL_LIMIT}.")
        return lengths

    def encode(self, texts):
        self.input_lengths(texts)
        vectors = self.model.encode(
            texts, batch_size=BATCH_SIZE, precision="float32", convert_to_numpy=True,
            normalize_embeddings=True, show_progress_bar=False, device="cpu",
            prompt="",
        )
        validate_vectors(vectors, len(texts))
        return np.ascontiguousarray(vectors)


def validate_vectors(vectors, expected):
    if vectors.shape != (expected, DIMENSIONS) or vectors.dtype != np.float32:
        raise ValueError(f"Expected float32 vectors of shape ({expected}, {DIMENSIONS}).")
    if not np.isfinite(vectors).all():
        raise ValueError("Embeddings contain NaN or infinite values.")
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=CONSISTENCY_ATOL, rtol=0):
        raise ValueError("Embeddings must have unit length.")


def load_inputs(chunked):
    records = read_jsonl(chunked / "records.jsonl")
    segments = read_jsonl(chunked / "segments.jsonl")
    report = json.loads((chunked / "chunking_report.json").read_text(encoding="utf-8"))
    tokenizer = report["tokenizer"]
    if (tokenizer["model"], tokenizer["revision"], tokenizer["sha256"]) != (MODEL, REVISION, TOKENIZER_HASH):
        raise ValueError("Chunking used an unexpected tokenizer.")
    by_id = {record["id"]: record for record in records}
    if len(records) != report["original_records"] or len(by_id) != len(records):
        raise ValueError("Missing or duplicate complete records.")
    if not segments or len(segments) != report["searchable_segments"]:
        raise ValueError("Searchable segment count differs from the chunking report.")
    if len({segment["id"] for segment in segments}) != len(segments):
        raise ValueError("Duplicate searchable segment IDs.")
    for segment in segments:
        record = by_id.get(segment["original_record_id"])
        if record is None or any(segment[key] != record[key] for key in META_FIELDS):
            raise ValueError(f"Missing source or mismatched metadata for {segment['id']}.")
        start, end = segment["start"], segment["end"]
        if not 0 <= start < end <= len(record["text"]) or record["text"][start:end] != segment["text"]:
            raise ValueError(f"Source text mismatch for {segment['id']}.")
    if {row["original_record_id"] for row in segments} != by_id.keys():
        raise ValueError("At least one complete record has no searchable segment.")
    return records, segments


def generate(chunked, output, *, download=False):
    if output.resolve().is_relative_to(chunked.resolve()):
        raise ValueError("Choose an output outside the chunking artifacts.")
    records, segments = load_inputs(chunked)
    texts = [segment["text"] for segment in segments]
    started = perf_counter()
    directory = prepare_model(download=download)
    assets_seconds = perf_counter() - started
    started = perf_counter()
    embedder = LocalEmbedder(directory)
    load_seconds = perf_counter() - started
    lengths = embedder.input_lengths(texts)
    if lengths != [segment["word_pieces"] for segment in segments]:
        raise ValueError("Model token counts differ from the chunking artifact.")
    started = perf_counter()
    vectors = embedder.encode(texts)
    encode_seconds = perf_counter() - started
    sample_rows = sorted({0, len(texts) // 2, len(texts) - 1})
    sample_texts = [texts[row] for row in sample_rows]
    check = embedder.encode(sample_texts)
    repeated = embedder.encode(sample_texts)
    delta = float(np.max(np.abs(vectors[sample_rows] - check)))
    repeated_delta = float(np.max(np.abs(check - repeated)))
    if max(delta, repeated_delta) > CONSISTENCY_ATOL:
        raise ValueError("MiniLM consistency check failed.")

    output.mkdir(parents=True, exist_ok=True)
    vector_file = output / "vectors.npy"
    refs_file = output / "references.jsonl"
    np.save(vector_file, vectors, allow_pickle=False)
    with refs_file.open("w", encoding="utf-8", newline="\n") as stream:
        for row, segment in enumerate(segments):
            reference = {"row": row, "segment_id": segment["id"],
                         "original_record_id": segment["original_record_id"],
                         "word_pieces": lengths[row], **{key: segment[key] for key in META_FIELDS}}
            stream.write(json.dumps(reference, ensure_ascii=False) + "\n")

    artifact_files = (vector_file, refs_file)
    report = {
        "model": MODEL, "model_revision": REVISION, "dimensions": DIMENSIONS,
        "weights_sha256": FILES["model.safetensors"][1],
        "tokenizer_sha256": TOKENIZER_HASH,
        "configuration": {
            "device": "cpu", "dtype": "float32", "normalize_embeddings": True,
            "batch_size": BATCH_SIZE, "cpu_threads": CPU_THREADS,
            "deterministic_algorithms": True, "prompt": "", "max_word_pieces_including_special_tokens": MODEL_LIMIT,
            "libraries": {name: version(name) for name in ("sentence-transformers", "transformers", "torch", "tokenizers", "numpy")},
        },
        "inputs": {name: file_sha256(chunked / name) for name in ("records.jsonl", "segments.jsonl", "chunking_report.json")},
        "records_referenced": len(records),
        "segments_embedded": len(segments),
        "minimum_input_word_pieces": min(lengths), "maximum_input_word_pieces": max(lengths),
        "verification": {
            "missing_vectors": len(segments) - len(vectors), "nan_values": int(np.isnan(vectors).sum()),
            "infinite_values": int(np.isinf(vectors).sum()), "all_unit_length": True,
            "sample_rows": sample_rows, "sample_repeat_max_abs_delta": repeated_delta,
            "different_batch_max_abs_delta": delta, "consistency_tolerance": CONSISTENCY_ATOL,
        },
        "timing_seconds": {
            "prepare_model_files": round(assets_seconds, 4),
            "load_local_model": round(load_seconds, 4),
            "generate_all_embeddings": round(encode_seconds, 4),
        },
        "storage_bytes": {path.name: path.stat().st_size for path in artifact_files},
        "model_files_bytes": sum(size for size, _ in FILES.values()),
        "artifact_sha256": {path.name: file_sha256(path) for path in artifact_files},
    }
    (output / "embedding_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunked", type=Path, default=ACTIVE_CHUNKED_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--download-model", action="store_true")
    args = parser.parse_args()
    print(json.dumps(generate(args.chunked, args.output, download=args.download_model), indent=2))


if __name__ == "__main__":
    main()
