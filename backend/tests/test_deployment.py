"""Production deployment verification: Passenger WSGI, CORS, cookies, rate limiting, and PDF serving."""

import hashlib
import io
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.book_visuals import attach_book_visuals
from app.history_api import attach_history
from app.pdf_processor import SOURCE_SHA256
from app.security import (
    SlidingWindowRateLimiter,
    allowed_cors_origins,
    attach_production_security,
    cookie_samesite,
)
from passenger_wsgi import PassengerASGIAdapter
from ui_api import create_ui_app


def _wsgi_request(
    wsgi_app,
    method="GET",
    path="/health",
    *,
    query="",
    body=b"",
    headers=None,
    scheme="https",
):
    captured = {}

    def start_response(status, response_headers, exc_info=None):
        captured["status"] = status
        captured["headers"] = response_headers

    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": path,
        "QUERY_STRING": query,
        "SCRIPT_NAME": "",
        "SERVER_NAME": "api.niduslab.example",
        "SERVER_PORT": "443" if scheme == "https" else "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.url_scheme": scheme,
        "wsgi.input": io.BytesIO(body),
        "CONTENT_LENGTH": str(len(body)) if body else "",
        "REMOTE_ADDR": "203.0.113.10",
    }
    for key, value in (headers or {}).items():
        upper = key.upper().replace("-", "_")
        if upper in {"CONTENT_TYPE", "CONTENT_LENGTH"}:
            environ[upper] = value
        else:
            environ[f"HTTP_{upper}"] = value

    chunks = list(wsgi_app(environ, start_response))
    return captured["status"], captured["headers"], b"".join(chunks)


def test_allowed_cors_origins_rejects_wildcard_and_normalizes():
    origins = allowed_cors_origins({
        "CORS_ALLOWED_ORIGINS": "https://niduslab.vercel.app/, *, http://localhost:5173 , invalid-origin",
    })
    assert origins == ("https://niduslab.vercel.app", "http://localhost:5173")
    assert allowed_cors_origins({"CORS_ALLOWED_ORIGINS": "*"}) == ()


def test_cookie_samesite_policy():
    assert cookie_samesite({}) == "strict"
    assert cookie_samesite({"COOKIE_SAMESITE": "none"}) == "none"
    assert cookie_samesite({"COOKIE_SAMESITE": "Lax"}) == "lax"
    assert cookie_samesite({"COOKIE_SAMESITE": "invalid"}) == "strict"


def test_cors_and_cross_origin_history_csrf_rules(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://niduslab.vercel.app")
    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"ok": True}

    attach_history(app, lambda body, request, history: None)
    attach_production_security(app)

    with TestClient(app, base_url="https://api.example.com") as client:
        preflight = client.options(
            "/ui/history",
            headers={
                "Origin": "https://niduslab.vercel.app",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == "https://niduslab.vercel.app"
        assert preflight.headers["access-control-allow-credentials"] == "true"

        evil_preflight = client.options(
            "/ui/history",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" not in evil_preflight.headers

        evil_csrf = client.delete(
            "/ui/history",
            headers={"Origin": "https://evil.example.com", "Sec-Fetch-Site": "cross-site"},
        )
        assert evil_csrf.status_code == 403

        no_origin_csrf = client.delete("/ui/history", headers={"Sec-Fetch-Site": "cross-site"})
        assert no_origin_csrf.status_code == 403

        ok = client.get("/ping", headers={"Origin": "https://niduslab.vercel.app"})
        assert ok.status_code == 200
        assert ok.headers["x-content-type-options"] == "nosniff"
        assert ok.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert ok.headers["x-frame-options"] == "DENY"


def test_rate_limiter_enforces_limits_and_skips_health(monkeypatch):
    monkeypatch.setenv("NIDUS_RATE_LIMIT_PER_MINUTE", "2")
    monkeypatch.setenv("NIDUS_ASK_RATE_LIMIT_PER_MINUTE", "1")
    monkeypatch.setenv("NIDUS_TRUST_PROXY", "1")

    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/ask")
    def ask():
        return {"answer": "ok", "sources": []}

    attach_production_security(app)

    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/health", headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 200

        first = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.1"})
        assert first.status_code == 200
        second = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.1"})
        assert second.status_code == 429
        assert "retry-after" in second.headers

        other_ip = client.post("/ask", headers={"X-Forwarded-For": "198.51.100.2"})
        assert other_ip.status_code == 200


def test_sliding_window_limiter_unit():
    limiter = SlidingWindowRateLimiter(window_seconds=60.0)
    assert limiter.allow("ip1", 2)[0] is True
    assert limiter.allow("ip1", 2)[0] is True
    allowed, retry = limiter.allow("ip1", 2)
    assert allowed is False and retry >= 1


def test_reference_pdf_endpoint_serves_verified_pdf():
    app = FastAPI()
    attach_book_visuals(app)
    with TestClient(app) as client:
        head = client.head("/reference/Machine_Learning_Essentials.pdf")
        assert head.status_code == 200
        assert head.headers["content-type"] == "application/pdf"
        assert head.headers["x-content-type-options"] == "nosniff"

        res = client.get("/reference/Machine_Learning_Essentials.pdf")
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"
        assert hashlib.sha256(res.content).hexdigest() == SOURCE_SHA256


def test_passenger_wsgi_adapter_runs_lifespan_and_serves_full_ui_app(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://niduslab.vercel.app")
    app = create_ui_app(rerank=False)
    wsgi = PassengerASGIAdapter(app)
    try:
        status, headers, body = _wsgi_request(wsgi, "GET", "/health")
        assert status == "200 OK"
        assert json.loads(body) == {"status": "ok"}

        status, _, root_body = _wsgi_request(wsgi, "GET", "/")
        assert status == "200 OK"
        root_json = json.loads(root_body)
        assert root_json["service"] == "NidusLab API"
        assert root_json["status"] == "ok"
        assert isinstance(root_json["build"], int) and root_json["build"] >= 1

        # Deterministic Python calculation through Passenger WSGI + ChromaDB + MiniLM
        payload = json.dumps({"question": "House-price model: 70 m², 5 years old. Price?"}).encode("utf-8")
        status, headers, body = _wsgi_request(
            wsgi,
            "POST",
            "/ask",
            body=payload,
            headers={
                "Content-Type": "application/json",
                "Origin": "https://niduslab.vercel.app",
            },
        )
        assert status == "200 OK"
        data = json.loads(body)
        assert set(data) == {"answer", "sources"}
        assert "$179,500" in data["answer"]
        assert len(data["sources"]) >= 1
        header_map = {k.lower(): v for k, v in headers}
        assert header_map.get("access-control-allow-origin") == "https://niduslab.vercel.app"

        # Original verified PDF via Passenger WSGI
        status, headers, body = _wsgi_request(wsgi, "GET", "/reference/Machine_Learning_Essentials.pdf")
        assert status == "200 OK"
        assert hashlib.sha256(body).hexdigest() == SOURCE_SHA256

        # Original Figure 8.2.1 crop PNG via Passenger WSGI
        status, headers, body = _wsgi_request(
            wsgi,
            "GET",
            "/ui/book-visual",
            query="kind=figure&page=39&label=Figure+8.2.1&section=8.2+Activation+Functions&image=true",
        )
        assert status == "200 OK"
        assert body[:8] == b"\x89PNG\r\n\x1a\n"
    finally:
        wsgi.shutdown()


def test_passenger_wsgi_adapter_lifespan_shutdown_hook():
    events = []

    @asynccontextmanager
    async def lifespan(_app):
        events.append("startup")
        yield
        events.append("shutdown")

    app = FastAPI(lifespan=lifespan)

    @app.get("/check")
    def check():
        return {"events": list(events)}

    wsgi = PassengerASGIAdapter(app)
    status, _, body = _wsgi_request(wsgi, "GET", "/check")
    assert status == "200 OK"
    assert json.loads(body) == {"events": ["startup"]}
    wsgi.shutdown()
    assert events == ["startup", "shutdown"]


def test_lazy_pipeline_instant_boot_and_background_warmup():
    from time import perf_counter

    app = create_ui_app(rerank=False, lazy_pipeline=True)
    wsgi = PassengerASGIAdapter(app)
    try:
        started = perf_counter()
        status, _, body = _wsgi_request(wsgi, "GET", "/health")
        boot_ms = (perf_counter() - started) * 1000
        assert status == "200 OK"
        assert json.loads(body) == {"status": "ok"}
        # Non-blocking lifespan must answer /health far faster than ML model loading
        assert boot_ms < 2000

        status, _, ready_body = _wsgi_request(wsgi, "GET", "/health/ready")
        assert status == "200 OK"
        assert json.loads(ready_body)["status"] in {"warming", "ready"}

        # PDF serving works immediately without blocking on ML warm-up
        status, _, pdf_body = _wsgi_request(wsgi, "GET", "/reference/Machine_Learning_Essentials.pdf")
        assert status == "200 OK"
        assert hashlib.sha256(pdf_body).hexdigest() == SOURCE_SHA256

        # /ask seamlessly joins the background warm-up thread and answers accurately
        payload = json.dumps({"question": "House-price model: 70 m², 5 years old. Price?"}).encode("utf-8")
        status, _, ask_body = _wsgi_request(
            wsgi,
            "POST",
            "/ask",
            body=payload,
            headers={"Content-Type": "application/json"},
        )
        assert status == "200 OK"
        assert "$179,500" in json.loads(ask_body)["answer"]

        status, _, ready_after = _wsgi_request(wsgi, "GET", "/health/ready")
        assert status == "200 OK"
        assert json.loads(ready_after) == {"status": "ready"}
    finally:
        wsgi.shutdown()


def test_bounded_lru_eviction_and_key_normalization():
    from app.cache import BoundedLRU, cache_key

    assert cache_key("  What   is   Overfitting? ") == "what is overfitting?"
    cache = BoundedLRU(2)
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1  # promotes 'a'
    cache.set("c", 3)  # evicts 'b'
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3


def test_preloaded_cow_models_and_verified_answer_cache(monkeypatch):
    from time import perf_counter
    from app.cache import preload_shared_models

    monkeypatch.setenv("NIDUS_ANSWER_CACHE", "1")
    embedder, cross = preload_shared_models(include_cross_encoder=True)
    assert embedder is not None and cross is not None

    # Second worker startup reuses preloaded read-only models in sub-second time
    t0 = perf_counter()
    app = create_ui_app(rerank=True, lazy_pipeline=False)
    wsgi = PassengerASGIAdapter(app)
    try:
        st, _, _ = _wsgi_request(wsgi, "GET", "/health")
        assert st == "200 OK"
        assert app.state.generator.retriever.embedder is embedder
        child_startup_ms = (perf_counter() - t0) * 1000
        assert child_startup_ms < 5000

        payload = json.dumps({"question": "House-price model: 70 m², 5 years old. Price?"}).encode("utf-8")
        st1, _, b1 = _wsgi_request(wsgi, "POST", "/ask", body=payload, headers={"Content-Type": "application/json"})
        assert st1 == "200 OK" and "$179,500" in json.loads(b1)["answer"]

        # Second identical standalone call hits verified LRU cache instantaneously
        t_hit = perf_counter()
        st2, _, b2 = _wsgi_request(wsgi, "POST", "/ask", body=payload, headers={"Content-Type": "application/json"})
        hit_ms = (perf_counter() - t_hit) * 1000
        assert st2 == "200 OK"
        assert json.loads(b2) == json.loads(b1)
        assert hit_ms < 100
    finally:
        wsgi.shutdown()


def test_ui_ask_returns_real_measured_pipeline_trace_and_cached_trace(monkeypatch):
    monkeypatch.setenv("NIDUS_ANSWER_CACHE", "1")
    app = create_ui_app(rerank=False, lazy_pipeline=False)
    with TestClient(app) as client:
        first = client.post("/ui/ask", json={"question": "House-price model: 70 m², 5 years old. Price?"})
        assert first.status_code == 200
        body1 = first.json()
        trace1 = body1.get("pipeline_trace")
        assert trace1 is not None
        assert trace1["cached"] is False
        assert trace1["total_ms"] >= 0
        stages = [step["stage"] for step in trace1["steps"]]
        assert "calculator" in stages
        assert "verification" in stages
        assert "gemini" not in stages

        second = client.post("/ui/ask", json={"question": "House-price model: 70 m², 5 years old. Price?"})
        assert second.status_code == 200
        trace2 = second.json().get("pipeline_trace")
        assert trace2 is not None
        assert trace2["cached"] is True
        assert [step["stage"] for step in trace2["steps"]] == ["cache"]
        assert trace2["total_ms"] < 100


def test_device_id_resolves_cookie_first_then_header_and_rejects_invalid_uuid():
    from types import SimpleNamespace
    from uuid import uuid4
    from app.history_api import COOKIE, DEVICE_HEADER, device_id

    cookie_uuid = str(uuid4())
    header_uuid = str(uuid4())

    req_both = SimpleNamespace(cookies={COOKIE: cookie_uuid}, headers={DEVICE_HEADER: header_uuid})
    assert device_id(req_both) == cookie_uuid

    req_header = SimpleNamespace(cookies={}, headers={DEVICE_HEADER: header_uuid})
    assert device_id(req_header) == header_uuid

    req_invalid = SimpleNamespace(cookies={}, headers={DEVICE_HEADER: "not-a-valid-uuid"})
    assert device_id(req_invalid) is None

    req_empty = SimpleNamespace(cookies={}, headers={})
    assert device_id(req_empty) is None


def test_cors_allows_and_exposes_device_header(monkeypatch):
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://niduslabai.vercel.app")
    app = create_ui_app(rerank=False, lazy_pipeline=True)
    with TestClient(app) as client:
        preflight = client.options(
            "/ui/history",
            headers={
                "Origin": "https://niduslabai.vercel.app",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "X-Nidus-Device, Content-Type",
            },
        )
        assert preflight.status_code == 200
        allowed = preflight.headers.get("access-control-allow-headers", "").lower()
        assert "x-nidus-device" in allowed


def test_transient_socket_and_5xx_errors_retry_while_daily_quota_and_400_do_not():
    import httpx
    from app.answer_generator import is_retryable_provider_error

    assert is_retryable_provider_error(httpx.RemoteProtocolError("Server disconnected"), None, False) is True
    assert is_retryable_provider_error(TimeoutError("read timed out"), None, False) is True
    assert is_retryable_provider_error(RuntimeError("upstream 500"), 500, False) is True
    assert is_retryable_provider_error(RuntimeError("rate limit"), 429, False) is True
    assert is_retryable_provider_error(RuntimeError("daily limit"), 429, True) is False
    assert is_retryable_provider_error(RuntimeError("bad request"), 400, False) is False
    assert is_retryable_provider_error(RuntimeError("unauthorized"), 401, False) is False
