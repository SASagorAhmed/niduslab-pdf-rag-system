"""Download and verify the exact MiniLM files required for offline inference."""

import hashlib
import tempfile
from pathlib import Path
from urllib.request import urlopen

from app.chunker import MODEL, REVISION
from app.config import BACKEND_DIR

MODEL_DIR = BACKEND_DIR / ".models" / "all-MiniLM-L6-v2" / REVISION
FILES = {
    "1_Pooling/config.json": (190, "d1514c3162bbe87b343f565fadc62e6c06f04f03"),
    "config.json": (612, "72b987fd805cfa2b58c4c8c952b274a11bfd5a00"),
    "config_sentence_transformers.json": (116, "fd1b291129c607e5d49799f87cb219b27f98acdf"),
    "model.safetensors": (90868376, "53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db"),
    "modules.json": (349, "952a9b81c0bfd99800fabf352f69c7ccd46c5e43"),
    "sentence_bert_config.json": (53, "59d594003bf59880a884c574bf88ef7555bb0202"),
    "special_tokens_map.json": (112, "e7b0375001f109a6b8873d756ad4f7bbb15fbaa5"),
    "tokenizer.json": (466247, "cb202bfe2e3c98645018a6d12f182a434c9d3e02"),
    "tokenizer_config.json": (350, "c79f2b6a0cea6f4b564fed1938984bace9d30ff0"),
    "vocab.txt": (231508, "fb140275c155a9c7c5a3b3e0e77a9e839594a938"),
}


def valid_file(path, size, digest):
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as stream:
        if len(digest) == 64:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest
        blob = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
        return hashlib.file_digest(stream, lambda: blob).hexdigest() == digest


def prepare_model(directory=MODEL_DIR, *, download=False):
    for name, (size, digest) in FILES.items():
        path = directory / name
        if valid_file(path, size, digest):
            continue
        if not download:
            raise ValueError(f"Missing or invalid MiniLM file {name}. Run with --download-model.")
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}?download=true"
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
        try:
            with temporary.open("wb") as stream, urlopen(url, timeout=60) as response:
                for block in iter(lambda: response.read(1024 * 1024), b""):
                    stream.write(block)
            if not valid_file(temporary, size, digest):
                raise ValueError(f"Downloaded MiniLM file failed integrity verification: {name}")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return directory
