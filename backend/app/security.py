"""Production CORS, cookie policy, rate limiting, headers, and safe logging."""

import logging
from logging.handlers import RotatingFileHandler
import os
from collections import deque
from pathlib import Path
from threading import Lock
from time import monotonic

from dotenv import dotenv_values
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import BACKEND_DIR, ENV_FILE

_ENV_LOCK = Lock()
_ENV_CACHE: tuple[int | None, dict] = (None, {})
_ALLOWED_SAMESITE = frozenset({"strict", "lax", "none"})
_ASK_PATHS = ("/ask", "/ui/ask")


def runtime_settings() -> dict[str, str | None]:
    """Read backend/.env (mtime-cached) merged with process environment."""
    try:
        mtime = ENV_FILE.stat().st_mtime_ns
    except OSError:
        mtime = None
    with _ENV_LOCK:
        cached_mtime, cached_values = _ENV_CACHE
        if cached_mtime != mtime:
            cached_values = dotenv_values(ENV_FILE, interpolate=False) if mtime is not None else {}
            globals()["_ENV_CACHE"] = (mtime, cached_values)
    return {**cached_values, **os.environ}


def allowed_cors_origins(settings=None) -> tuple[str, ...]:
    """Return validated explicit CORS origins (never wildcard '*')."""
    values = settings if settings is not None else runtime_settings()
    raw = (values.get("CORS_ALLOWED_ORIGINS") or "").strip()
    if not raw:
        return ()
    origins = []
    for item in raw.split(","):
        origin = item.strip().rstrip("/")
        if not origin or origin == "*":
            continue
        if origin.startswith(("https://", "http://")) and origin not in origins:
            origins.append(origin)
    return tuple(origins)


def cookie_samesite(settings=None) -> str:
    """Return validated SameSite cookie attribute ('strict' default, 'none' for cross-origin HTTPS)."""
    values = settings if settings is not None else runtime_settings()
    raw = (values.get("COOKIE_SAMESITE") or "strict").strip().lower()
    return raw if raw in _ALLOWED_SAMESITE else "strict"


def _int_setting(values, key: str, default: int = 0) -> int:
    raw = (values.get(key) or "").strip()
    if not raw:
        return default
    try:
        parsed = int(raw)
    except ValueError:
        return default
    return max(0, parsed)


def rate_limits(settings=None) -> tuple[int, int]:
    """Return (general_per_minute, ask_per_minute). Zero disables that bucket."""
    values = settings if settings is not None else runtime_settings()
    return (
        _int_setting(values, "NIDUS_RATE_LIMIT_PER_MINUTE", 0),
        _int_setting(values, "NIDUS_ASK_RATE_LIMIT_PER_MINUTE", 0),
    )


def trust_proxy(settings=None) -> bool:
    values = settings if settings is not None else runtime_settings()
    return (values.get("NIDUS_TRUST_PROXY") or "").strip().lower() in {"1", "true", "yes"}


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP 60-second sliding-window rate limiter."""

    def __init__(self, window_seconds: float = 60.0, max_clients: int = 4096):
        self.window = window_seconds
        self.max_clients = max_clients
        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = {}

    def allow(self, key: str, limit: int) -> tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = monotonic()
        cutoff = now - self.window
        with self._lock:
            if len(self._buckets) >= self.max_clients and key not in self._buckets:
                stale = [k for k, q in self._buckets.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    del self._buckets[k]
                if len(self._buckets) >= self.max_clients:
                    self._buckets.pop(next(iter(self._buckets)))
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(self.window - (now - bucket[0])) + 1)
                return False, retry_after
            bucket.append(now)
            return True, 0


def client_ip(request, *, trusted_proxy: bool) -> str:
    if trusted_proxy:
        forwarded = (request.headers.get("x-forwarded-for") or "").strip()
        if forwarded:
            first = forwarded.split(",")[0].strip()
            if first:
                return first
    return request.client.host if request.client and request.client.host else "unknown"


def _is_ask_request(method: str, path: str) -> bool:
    if method == "POST" and path in _ASK_PATHS:
        return True
    return method == "PUT" and path.startswith("/ui/history/") and "/turns/" in path


def attach_production_security(application) -> None:
    """Attach security headers, optional per-IP rate limiting, and explicit CORS outermost."""
    if getattr(application.state, "_security_attached", False):
        return
    application.state._security_attached = True

    settings = runtime_settings()
    origins = allowed_cors_origins(settings)
    general_limit, ask_limit = rate_limits(settings)
    use_proxy_ip = trust_proxy(settings)
    limiter = SlidingWindowRateLimiter()

    @application.middleware("http")
    async def security_and_rate_limit(request, call_next):
        method = request.method
        path = request.url.path
        if method != "OPTIONS" and path != "/health":
            ip = client_ip(request, trusted_proxy=use_proxy_ip)
            if general_limit > 0:
                ok, retry = limiter.allow(f"gen:{ip}", general_limit)
                if not ok:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Too many requests. Please wait a moment and try again."},
                        headers={"Retry-After": str(retry), "X-Content-Type-Options": "nosniff"},
                    )
            if ask_limit > 0 and _is_ask_request(method, path):
                ok, retry = limiter.allow(f"ask:{ip}", ask_limit)
                if not ok:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Too many question requests. Please wait a moment and try again."},
                        headers={"Retry-After": str(retry), "X-Content-Type-Options": "nosniff"},
                    )
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if not path.startswith("/reference/"):
            response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    if origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=list(origins),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
            allow_headers=["Content-Type", "Accept", "X-Nidus-Device"],
            expose_headers=["Content-Disposition", "X-Nidus-Device"],
            max_age=600,
        )


def configure_production_logging(settings=None) -> logging.Logger:
    """Configure sanitized production logging without exposing credentials or payloads."""
    values = settings if settings is not None else runtime_settings()
    level_name = (values.get("NIDUS_LOG_LEVEL") or "INFO").strip().upper()
    level = getattr(logging, level_name, logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")

    logger = logging.getLogger("uvicorn.error")
    logger.setLevel(level)
    if not logger.handlers:
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)

    log_file = (values.get("NIDUS_LOG_FILE") or "").strip()
    if log_file:
        target = Path(log_file).expanduser()
        if not target.is_absolute():
            target = (BACKEND_DIR / target).resolve()
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            resolved = str(target)
            if not any(isinstance(h, RotatingFileHandler) and h.baseFilename == resolved for h in logger.handlers):
                file_handler = RotatingFileHandler(resolved, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
                file_handler.setFormatter(formatter)
                logger.addHandler(file_handler)
        except OSError:
            logger.warning("Could not initialize file logging; continuing with stderr logging.")
    return logger
