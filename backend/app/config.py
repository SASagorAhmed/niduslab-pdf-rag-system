"""Local and persistent production storage paths for the backend."""

import os
from pathlib import Path

from dotenv import dotenv_values

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _resolve_path(raw: str | None, default: Path, base: Path = BACKEND_DIR) -> Path:
    value = (raw or "").strip()
    if not value:
        return default
    candidate = Path(value).expanduser()
    return candidate if candidate.is_absolute() else (base / candidate).resolve()


ENV_FILE = _resolve_path(os.environ.get("NIDUS_ENV_FILE"), BACKEND_DIR / ".env")
_FILE_ENV = dotenv_values(ENV_FILE, interpolate=False) if ENV_FILE.is_file() else {}


def _setting(name: str) -> str:
    return (os.environ.get(name) or _FILE_ENV.get(name) or "").strip()


DATA_ROOT = _resolve_path(_setting("NIDUS_DATA_ROOT"), BACKEND_DIR)
REFERENCE_PDF = _resolve_path(_setting("NIDUS_REFERENCE_PDF"), DATA_ROOT / "data" / "Machine_Learning_Essentials.pdf", DATA_ROOT)
EXTRACTED_DIR = _resolve_path(_setting("NIDUS_EXTRACTED_DIR"), DATA_ROOT / "extracted", DATA_ROOT)
CHROMA_DIR = _resolve_path(_setting("NIDUS_CHROMA_DIR"), DATA_ROOT / "chroma_db", DATA_ROOT)
ACTIVE_CHUNKED_DIR = _resolve_path(_setting("NIDUS_CHUNKED_DIR"), DATA_ROOT / "versions" / "transcription-v2" / "chunked", DATA_ROOT)
EMBEDDINGS_DIR = _resolve_path(_setting("NIDUS_EMBEDDINGS_DIR"), DATA_ROOT / "embeddings", DATA_ROOT)
MODELS_DIR = _resolve_path(_setting("NIDUS_MODELS_DIR"), DATA_ROOT / ".models", DATA_ROOT)
_RAW_TEMP_DIR = _setting("NIDUS_TEMP_DIR")
TEMP_DIR: Path | None = _resolve_path(_RAW_TEMP_DIR, BACKEND_DIR / "tmp", DATA_ROOT) if _RAW_TEMP_DIR else None
