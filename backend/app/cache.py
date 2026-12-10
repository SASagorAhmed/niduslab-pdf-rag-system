"""Bounded thread-safe LRU caching and fork-safe read-only model preloading."""

from collections import OrderedDict
import os
import re
from threading import Lock

_SPACE = re.compile(r"\s+")
_MODEL_LOCK = Lock()
_PRELOADED_EMBEDDER = None
_PRELOADED_CROSS_ENCODER = None


def cache_key(text: str) -> str:
    return _SPACE.sub(" ", text.strip()).casefold()


class BoundedLRU:
    """Thread-safe bounded LRU cache."""

    def __init__(self, maxsize: int = 128):
        self.maxsize = max(1, maxsize)
        self._lock = Lock()
        self._store: OrderedDict = OrderedDict()

    def get(self, key):
        with self._lock:
            if key not in self._store:
                return None
            self._store.move_to_end(key)
            return self._store[key]

    def set(self, key, value) -> None:
        with self._lock:
            self._store[key] = value
            self._store.move_to_end(key)
            while len(self._store) > self.maxsize:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


def answer_cache_enabled() -> bool:
    return os.environ.get("NIDUS_ANSWER_CACHE", "0").strip().lower() in {"1", "true", "yes"}


def preload_shared_models(*, include_cross_encoder: bool = True) -> tuple[object, object | None]:
    """Load read-only MiniLM + Cross-Encoder weights once before lswsgi fork().

    Does NOT open SQLite/ChromaDB file descriptors, MySQL sockets, or background
    threads, keeping the master process POSIX fork-safe while allowing forked
    children to share ~500+ MB of PyTorch/model weights via Linux Copy-on-Write.
    """
    global _PRELOADED_EMBEDDER, _PRELOADED_CROSS_ENCODER
    with _MODEL_LOCK:
        # Pre-import chromadb Python package (no PersistentClient opened before fork).
        import chromadb  # noqa: F401
        if _PRELOADED_EMBEDDER is None:
            from app.embeddings import LocalEmbedder
            _PRELOADED_EMBEDDER = LocalEmbedder()
        if include_cross_encoder and _PRELOADED_CROSS_ENCODER is None:
            from app.cross_encoder import load
            _PRELOADED_CROSS_ENCODER = load()
        return _PRELOADED_EMBEDDER, _PRELOADED_CROSS_ENCODER


def get_preloaded_embedder():
    return _PRELOADED_EMBEDDER


def get_preloaded_cross_encoder():
    return _PRELOADED_CROSS_ENCODER
