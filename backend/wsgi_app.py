"""cPanel Phusion Passenger / LiteSpeed WSGI entrypoint for NidusLab FastAPI.

Set `wsgi_app.py` as cPanel's "Application startup file" (Entry point:
`application`). CloudLinux/cPanel owns `passenger_wsgi.py` and rewrites it to
import `application` from `wsgi_app.py`, so cPanel SAVE/START/RESTART actions
never overwrite this file.
"""

from __future__ import annotations

import asyncio
import atexit
from http import HTTPStatus
import os
from pathlib import Path
import sys
from threading import Lock, Thread

# Cap native thread pools BEFORE importing numpy/torch/tokenizers/chromadb so
# shared CloudLinux/cPanel LVE NPROC thread limits are never exhausted.
for _env_key, _env_val in (
    ("OMP_NUM_THREADS", "1"),
    ("OPENBLAS_NUM_THREADS", "1"),
    ("MKL_NUM_THREADS", "1"),
    ("NUMEXPR_NUM_THREADS", "1"),
    ("BLIS_NUM_THREADS", "1"),
    ("VECLIB_MAXIMUM_THREADS", "1"),
    ("TORCH_NUM_THREADS", "1"),
    ("TORCH_NUM_INTEROP_THREADS", "1"),
    ("NIDUS_CPU_THREADS", "1"),
    ("TOKENIZERS_PARALLELISM", "false"),
    ("RAYON_NUM_THREADS", "1"),
    ("TOKIO_WORKER_THREADS", "1"),
    ("ORT_NUM_THREADS", "1"),
    ("ANONYMIZED_TELEMETRY", "False"),
    ("CHROMA_ANONYMIZED_TELEMETRY", "False"),
):
    os.environ.setdefault(_env_key, _env_val)

if "pytest" not in sys.modules:
    os.environ.setdefault("NIDUS_LAZY_PIPELINE", "1")
    os.environ.setdefault("NIDUS_ANSWER_CACHE", "1")

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Load backend/.env without overriding variables already configured in cPanel.
_env_path = Path(os.environ.get("NIDUS_ENV_FILE") or (BACKEND_DIR / ".env"))
if _env_path.is_file():
    load_dotenv(_env_path, override=False)

from app.security import configure_production_logging  # noqa: E402
from ui_api import app as fastapi_app  # noqa: E402

log = configure_production_logging()

# Pre-load read-only MiniLM + Cross-Encoder weights ONCE in the lswsgi master
# process before fork() so forked child workers share ~500+ MB via Linux
# Copy-on-Write and finish child startup in <0.5 s instead of ~30 s.
if os.environ.get("NIDUS_PRELOAD_MODELS", "1").strip() == "1" and "pytest" not in sys.modules:
    from time import perf_counter as _perf_counter
    from app.cache import preload_shared_models as _preload_shared_models

    _preload_started = _perf_counter()
    try:
        _preload_shared_models(include_cross_encoder=os.environ.get("NIDUS_CROSS_ENCODER", "1") == "1")
        log.info("master_preload_ms=%.2f", (_perf_counter() - _preload_started) * 1000)
    except Exception as _exc:
        log.warning("Master model preload skipped (%s); workers will load on demand.", type(_exc).__name__)

DEFAULT_REQUEST_TIMEOUT = float(os.environ.get("NIDUS_PASSENGER_TIMEOUT", "120"))
DEFAULT_STARTUP_TIMEOUT = float(os.environ.get("NIDUS_STARTUP_TIMEOUT", "120"))


def _read_request_body(environ: dict) -> bytes:
    stream = environ.get("wsgi.input")
    if stream is None:
        return b""
    raw_length = environ.get("CONTENT_LENGTH")
    if raw_length:
        try:
            length = max(0, int(raw_length))
        except ValueError:
            length = 0
        return stream.read(length) if length else b""
    if (environ.get("HTTP_TRANSFER_ENCODING") or "").lower() == "chunked":
        return stream.read()
    return b""


def _build_scope(environ: dict) -> dict:
    headers: list[tuple[bytes, bytes]] = []
    if environ.get("CONTENT_TYPE"):
        headers.append((b"content-type", environ["CONTENT_TYPE"].encode("latin-1")))
    if environ.get("CONTENT_LENGTH"):
        headers.append((b"content-length", str(environ["CONTENT_LENGTH"]).encode("latin-1")))
    for key, value in environ.items():
        if key.startswith("HTTP_") and value is not None:
            name = key[5:].replace("_", "-").lower().encode("latin-1")
            headers.append((name, str(value).encode("latin-1")))

    forwarded_proto = (environ.get("HTTP_X_FORWARDED_PROTO") or "").split(",")[0].strip().lower()
    scheme = forwarded_proto if forwarded_proto in {"http", "https"} else environ.get("wsgi.url_scheme", "http")
    root_path = environ.get("SCRIPT_NAME", "")
    path_info = environ.get("PATH_INFO", "/") or "/"
    raw_path = path_info.encode("latin-1")
    path = raw_path.decode("utf-8", errors="surrogateescape")
    query = (environ.get("QUERY_STRING") or "").encode("latin-1")
    protocol = (environ.get("SERVER_PROTOCOL") or "HTTP/1.1").split("/")[-1]
    server_name = environ.get("SERVER_NAME", "localhost")
    try:
        server_port = int(environ.get("SERVER_PORT") or (443 if scheme == "https" else 80))
    except ValueError:
        server_port = 443 if scheme == "https" else 80
    remote_addr = environ.get("REMOTE_ADDR")
    client = (remote_addr, 0) if remote_addr else None

    return {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": protocol,
        "method": environ.get("REQUEST_METHOD", "GET").upper(),
        "scheme": scheme,
        "path": path,
        "raw_path": raw_path,
        "query_string": query,
        "root_path": root_path,
        "headers": headers,
        "client": client,
        "server": (server_name, server_port),
    }


def _status_line(status_code: int) -> str:
    try:
        phrase = HTTPStatus(status_code).phrase
    except ValueError:
        phrase = "OK"
    return f"{status_code} {phrase}"


class PassengerASGIAdapter:
    """Thread-safe WSGI adapter that manages an ASGI app's event loop and lifespan."""

    def __init__(
        self,
        asgi_app,
        *,
        request_timeout: float = DEFAULT_REQUEST_TIMEOUT,
        startup_timeout: float = DEFAULT_STARTUP_TIMEOUT,
    ):
        self._asgi_app = asgi_app
        self._request_timeout = request_timeout
        self._startup_timeout = startup_timeout
        self._lock = Lock()
        self._started = False
        self._closed = False
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: Thread | None = None
        self._lifespan_in: asyncio.Queue | None = None
        self._lifespan_out: asyncio.Queue | None = None
        self._lifespan_task: asyncio.Future | None = None

    def startup(self) -> None:
        with self._lock:
            if self._started:
                return
            if self._closed:
                raise RuntimeError("PassengerASGIAdapter has already been shut down.")
            loop = asyncio.new_event_loop()
            thread = Thread(target=loop.run_forever, name="nidus-asgi-loop", daemon=True)
            thread.start()
            self._loop = loop
            self._thread = thread
            try:
                future = asyncio.run_coroutine_threadsafe(self._start_lifespan(), loop)
                future.result(timeout=self._startup_timeout)
            except Exception:
                self._stop_loop_locked()
                raise
            self._started = True

    async def _start_lifespan(self) -> None:
        try:
            import anyio.to_thread
            max_workers = max(1, int(os.environ.get("NIDUS_MAX_WORKERS", "4")))
            anyio.to_thread.current_default_thread_limiter().total_tokens = max_workers
        except Exception:
            pass
        self._lifespan_in = asyncio.Queue()
        self._lifespan_out = asyncio.Queue()
        scope = {"type": "lifespan", "asgi": {"version": "3.0", "spec_version": "2.0"}}
        self._lifespan_task = asyncio.create_task(
            self._asgi_app(scope, self._lifespan_in.get, self._lifespan_out.put)
        )
        await self._lifespan_in.put({"type": "lifespan.startup"})
        message = await self._lifespan_out.get()
        if message["type"] == "lifespan.startup.failed":
            detail = message.get("message") or "ASGI lifespan startup failed."
            raise RuntimeError(detail)
        if message["type"] != "lifespan.startup.complete":
            raise RuntimeError(f"Unexpected lifespan message: {message['type']}")

    async def _stop_lifespan(self) -> None:
        if self._lifespan_in is None or self._lifespan_out is None:
            return
        await self._lifespan_in.put({"type": "lifespan.shutdown"})
        try:
            await asyncio.wait_for(self._lifespan_out.get(), timeout=15.0)
        except asyncio.TimeoutError:
            log.warning("ASGI lifespan shutdown timed out.")
        if self._lifespan_task is not None:
            try:
                await asyncio.wait_for(self._lifespan_task, timeout=10.0)
            except Exception:
                self._lifespan_task.cancel()

    def _stop_loop_locked(self) -> None:
        loop = self._loop
        thread = self._thread
        self._loop = None
        self._thread = None
        if loop is not None:
            try:
                loop.call_soon_threadsafe(loop.stop)
            except RuntimeError:
                pass
        if thread is not None and thread.is_alive():
            thread.join(timeout=5.0)
        if loop is not None and not loop.is_closed():
            loop.close()

    def shutdown(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            if self._started and self._loop is not None:
                try:
                    future = asyncio.run_coroutine_threadsafe(self._stop_lifespan(), self._loop)
                    future.result(timeout=25.0)
                except Exception as exc:
                    log.warning("ASGI shutdown encountered an error (%s)", type(exc).__name__)
            self._started = False
            self._stop_loop_locked()

    async def _handle_http(self, scope: dict, body: bytes) -> tuple[int, list[tuple[str, str]], list[bytes]]:
        sent_body = False
        done = asyncio.Event()
        status_code = 500
        response_headers: list[tuple[str, str]] = []
        chunks: list[bytes] = []

        async def receive() -> dict:
            nonlocal sent_body
            if not sent_body:
                sent_body = True
                return {"type": "http.request", "body": body, "more_body": False}
            await done.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict) -> None:
            nonlocal status_code, response_headers
            msg_type = message["type"]
            if msg_type == "http.response.start":
                status_code = int(message["status"])
                response_headers = [
                    (k.decode("latin-1"), v.decode("latin-1"))
                    for k, v in message.get("headers", [])
                ]
            elif msg_type == "http.response.body":
                chunk = message.get("body") or b""
                if chunk:
                    chunks.append(chunk)
                if not message.get("more_body", False):
                    done.set()

        try:
            await self._asgi_app(scope, receive, send)
        finally:
            done.set()
        return status_code, response_headers, chunks

    def __call__(self, environ: dict, start_response):
        try:
            if not self._started:
                self.startup()
            scope = _build_scope(environ)
            body = _read_request_body(environ)
            assert self._loop is not None
            future = asyncio.run_coroutine_threadsafe(self._handle_http(scope, body), self._loop)
            status_code, headers, chunks = future.result(timeout=self._request_timeout)
            start_response(_status_line(status_code), headers)
            return chunks
        except Exception as exc:
            log.error("Passenger WSGI request failed (%s)", type(exc).__name__)
            payload = b'{"detail":"The service is temporarily unavailable."}'
            start_response(
                "503 Service Unavailable",
                [
                    ("content-type", "application/json"),
                    ("content-length", str(len(payload))),
                    ("x-content-type-options", "nosniff"),
                ],
            )
            return [payload]


application = PassengerASGIAdapter(fastapi_app)
atexit.register(application.shutdown)
