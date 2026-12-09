"""Local paths for the backend."""

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REFERENCE_PDF = BACKEND_DIR / "data" / "Machine_Learning_Essentials.pdf"
EXTRACTED_DIR = BACKEND_DIR / "extracted"
CHROMA_DIR = BACKEND_DIR / "chroma_db"
ENV_FILE = BACKEND_DIR / ".env"
ACTIVE_CHUNKED_DIR = BACKEND_DIR / "versions" / "transcription-v2" / "chunked"
