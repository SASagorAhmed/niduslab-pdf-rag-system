"""Pinned local reranker used only in retrieval experiments."""

import tempfile
from pathlib import Path
from urllib.request import urlopen

from app.config import BACKEND_DIR
from app.model_assets import valid_file

MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
DIRECTORY = BACKEND_DIR / ".models" / "ms-marco-MiniLM-L6-v2" / REVISION
ASSETS = {
    "config.json": (794, "88bc4f74b33a2073abc9a66cb532b889448ac3ed"),
    "model.safetensors": (90870598, "821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae"),
    "special_tokens_map.json": (132, "7520992f25914d962f0e2fd0e0566fc33d19ec59"),
    "tokenizer.json": (711396, "688882a79f44442ddc1f60d70334a7ff5df0fb47"),
    "tokenizer_config.json": (1330, "a2435fedfac32b9ad70f052d4f84007730cd3109"),
    "vocab.txt": (231508, "fb140275c155a9c7c5a3b3e0e77a9e839594a938"),
}


def prepare(download=False):
    for name, (size, digest) in ASSETS.items():
        path = DIRECTORY / name
        if valid_file(path, size, digest):
            continue
        if not download:
            raise ValueError(f"Cross-encoder file unavailable or invalid: {name}. Run with --download-model.")
        DIRECTORY.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=DIRECTORY, delete=False) as stream:
            partial = Path(stream.name)
        try:
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}?download=true"
            with urlopen(url, timeout=60) as response, partial.open("wb") as stream:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    stream.write(chunk)
            if not valid_file(partial, size, digest):
                raise ValueError(f"Invalid cross-encoder asset: {name}")
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)
    return DIRECTORY


def load():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        str(prepare()), device="cpu", max_length=320, trust_remote_code=False,
        local_files_only=True, model_kwargs={"use_safetensors": True},
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-model", action="store_true")
    print(prepare(parser.parse_args().download_model))
