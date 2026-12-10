"""FastAPI adapter for the verified NidusLab answer pipeline."""

import logging
import os
import shutil
from contextlib import ExitStack, asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from app.answer_generator import (
    GroundedAnswerGenerator, ProviderError, UNKNOWN, build_ranker, normalize,
    open_gemini, source_citation,
)
from app.cache import BoundedLRU, answer_cache_enabled, cache_key
from app.config import CHROMA_DIR, TEMP_DIR
from app.retriever import open_retriever
from app.security import attach_production_security
from app.timing import timings

log = logging.getLogger("uvicorn.error")
DEPLOY_BUILD = 2


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AskRequest(StrictModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]


class AskSource(StrictModel):
    section: str = Field(min_length=1)
    page: int = Field(ge=1, le=48)
    type: Literal["text", "table", "figure", "formula"]
    label: str


class Reference(AskSource):
    source_id: str
    printed_page_label: str | None
    book_title: Literal["Machine Learning Essentials"] = "Machine Learning Essentials"
    supporting_quotes: tuple[str, ...]


class AskResponse(StrictModel):
    answer: str = Field(min_length=1)
    sources: list[AskSource]


class CitationError(ValueError):
    pass


class DeferredGemini:
    """Open a single verified SDK client on the first request that needs it."""

    def __init__(self, resources, factory):
        self.resources = resources
        self.factory = factory
        self.lock = Lock()
        self.client = None

    def _get_client(self):
        with self.lock:
            if self.client is None:
                try:
                    self.client = self.resources.enter_context(self.factory())
                except (ValueError, ProviderError, OSError) as exc:
                    raise ProviderError(getattr(exc, "status", None), daily_quota=getattr(exc, "daily_quota", False)) from None
        return self.client

    def generate(self, question, evidence, **options):
        return self._get_client().generate(question, evidence, **options)

    def decide_intent(self, question, history, **options):
        return self._get_client().decide_intent(question, history, **options)

    def choose_query(self, question, candidates):
        try:
            return self._get_client().choose_query(question, candidates)
        except ProviderError:
            return None


def verified_references(result, parents):
    try:
        references = {}
        quotes = {}
        for item in result.verified_quotes:
            identifier = item["source_id"]
            quote = normalize(item["quote"])
            if not quote or quote not in normalize(parents[identifier]["text"]):
                raise CitationError()
            quotes.setdefault(identifier, []).append(quote)
        for source in result.sources:
            identifier = source["source_id"]
            expected = source_citation(identifier, parents[identifier])
            if source != expected or identifier not in quotes:
                raise CitationError()
            reference = Reference(**expected, supporting_quotes=tuple(dict.fromkeys(quotes[identifier])))
            if reference.type in {"table", "figure"}:
                if not reference.label.startswith(reference.type.title() + " ") or not reference.label.split(" ", 1)[1].strip():
                    raise CitationError()
            elif reference.label:
                raise CitationError()
            references.setdefault(identifier, reference)
        if not references or references.keys() != quotes.keys():
            raise CitationError()
        return tuple(references.values())
    except (KeyError, TypeError, ValidationError) as exc:
        raise CitationError() from exc


def project_answer(result, parents):
    if result.status == "gemini_api_error":
        if result.daily_quota:
            raise HTTPException(502, "Today's Gemini daily quota has been reached. Please try again after the quota resets.")
        raise HTTPException(502, "The answer provider is temporarily unavailable.")
    if result.status in {"invalid_model_response", "unverified_citation", "calculation_source_unverified"}:
        raise CitationError()
    if result.status in {"calculation_missing_input", "calculation_invalid_input"}:
        return AskResponse(answer=result.answer, sources=[])
    if result.status != "answered":
        return AskResponse(answer=UNKNOWN, sources=[])
    references = verified_references(result, parents)
    fields = set(AskSource.model_fields)
    unique = {}
    for reference in references:
        source = AskSource(**reference.model_dump(include=fields))
        unique.setdefault((source.section, source.page, source.type, source.label), source)
    return AskResponse(answer=result.answer, sources=list(unique.values()))


class PipelineRuntime:
    """Thread-safe RAG pipeline lifecycle supporting synchronous or background warm-up."""

    def __init__(self, *, db, gemini_factory, use_reranker):
        self.db = db
        self.gemini_factory = gemini_factory
        self.use_reranker = use_reranker
        self._lock = Lock()
        self._ready = Event()
        self._resources = None
        self._generator = None
        self._error = None
        self._closing = False
        self._thread = None

    def _build(self):
        started = perf_counter()
        resources = ExitStack()
        try:
            temp_parent = None
            if TEMP_DIR is not None:
                TEMP_DIR.mkdir(parents=True, exist_ok=True)
                temp_parent = str(TEMP_DIR)
            temporary = Path(
                resources.enter_context(TemporaryDirectory(prefix="nidus-api-", dir=temp_parent, ignore_cleanup_errors=True))
            )
            index = shutil.copytree(self.db, temporary / "index")
            retriever = resources.enter_context(open_retriever(index))
            ranker = build_ranker(retriever) if self.use_reranker else None
            generator = GroundedAnswerGenerator(retriever, DeferredGemini(resources, self.gemini_factory), ranker)
        except Exception as exc:
            resources.close()
            log.error("Pipeline startup failed (%s)", type(exc).__name__)
            with self._lock:
                self._error = RuntimeError("The local answer pipeline could not start.")
            self._ready.set()
            return
        with self._lock:
            if self._closing:
                resources.close()
            else:
                self._resources = resources
                self._generator = generator
                log.info("pipeline_startup_ms=%.2f cross_encoder=%s", (perf_counter() - started) * 1000, self.use_reranker)
        self._ready.set()

    def start(self, *, background=False):
        if background:
            thread = Thread(target=self._build, name="nidus-pipeline-warmup", daemon=True)
            self._thread = thread
            thread.start()
        else:
            self._build()
            if self._error is not None:
                raise self._error

    @property
    def status(self) -> str:
        if not self._ready.is_set():
            return "warming"
        return "ready" if self._generator is not None else "failed"

    def get(self):
        if not self._ready.is_set():
            self._ready.wait()
        if self._error is not None:
            raise self._error
        if self._generator is None:
            raise RuntimeError("The local answer pipeline is not available.")
        return self._generator

    def close(self):
        with self._lock:
            self._closing = True
            resources = self._resources
            self._resources = None
            self._generator = None
        if resources is not None:
            resources.close()
        try:
            from app.history_db import reset_pool
            reset_pool()
        except Exception:
            pass


def resolve_generator(application):
    direct = getattr(application.state, "generator", None)
    if direct is not None:
        return direct
    pipeline = getattr(application.state, "pipeline", None)
    if pipeline is None:
        raise RuntimeError("The local answer pipeline is not initialized.")
    generator = pipeline.get()
    application.state.generator = generator
    return generator


def create_app(*, db=CHROMA_DIR, gemini_factory=open_gemini, rerank=None, attach_security=True, lazy_pipeline=None):
    @asynccontextmanager
    async def lifespan(application):
        use_reranker = rerank if rerank is not None else os.getenv("NIDUS_CROSS_ENCODER", "1") == "1"
        use_lazy = lazy_pipeline if lazy_pipeline is not None else os.getenv("NIDUS_LAZY_PIPELINE", "0") == "1"
        pipeline = PipelineRuntime(db=db, gemini_factory=gemini_factory, use_reranker=use_reranker)
        application.state.pipeline = pipeline
        application.state.generator = None
        pipeline.start(background=use_lazy)
        if not use_lazy:
            application.state.generator = pipeline.get()
        try:
            yield
        finally:
            application.state.generator = None
            application.state.pipeline = None
            pipeline.close()

    application = FastAPI(title="NidusLab PDF Chatbot", lifespan=lifespan)
    ask_cache = BoundedLRU(128)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse(status_code=422, content={"detail": "Provide a valid JSON object with a non-empty question."})

    @application.get("/")
    def root() -> dict[str, str | int]:
        return {"service": "NidusLab API", "status": "ok", "build": DEPLOY_BUILD}

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/health/ready")
    def health_ready(request: Request):
        pipeline = getattr(request.app.state, "pipeline", None)
        if pipeline is None:
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        state = pipeline.status
        if state == "failed":
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        return {"status": state}

    @application.post("/ask", response_model=AskResponse, responses={
        422: {"description": "Invalid request or question too long"},
        500: {"description": "Unexpected internal error"},
        502: {"description": "Provider failure or unverified answer"},
        503: {"description": "Local retrieval unavailable"},
    })
    def ask(body: AskRequest, request: Request) -> AskResponse:
        use_cache = answer_cache_enabled()
        key = cache_key(body.question) if use_cache else None
        if key is not None:
            cached = ask_cache.get(key)
            if cached is not None:
                log.info("ask_cache=hit")
                return cached
        generator = resolve_generator(request.app)
        values = {}
        token = timings.set(values)
        started = perf_counter()
        try:
            try:
                generator.retriever.embedder.input_lengths([body.question])
            except ValueError:
                raise HTTPException(422, "The question exceeds the 256-word-piece limit.") from None
            result = generator.answer(body.question)
            response = project_answer(result, generator.retriever.parents)
            if key is not None and result.status in {"answered", "calculation_missing_input", "calculation_invalid_input", "no_qualifying_parent", "insufficient_evidence", "requested_detail_unsupported"}:
                ask_cache.set(key, response)
            log.info("answer_status=%s", result.status)
            return response
        except CitationError:
            log.warning("Answer rejected by citation or response validation")
            raise HTTPException(502, "The answer could not be verified.") from None
        except HTTPException as exc:
            log.info("ask_http_error=%s", exc.status_code)
            raise
        except Exception as exc:
            if "retrieval_ms" in values and "evidence_ms" not in values:
                log.error("Retrieval failed (%s)", type(exc).__name__)
                raise HTTPException(503, "The local retrieval service is temporarily unavailable.") from None
            log.error("Answer pipeline failed (%s)", type(exc).__name__)
            raise HTTPException(500, "The question could not be processed.") from None
        finally:
            values["request_ms"] = (perf_counter() - started) * 1000
            log.info("ask_timings %s", " ".join(f"{name}={value:.2f}" for name, value in sorted(values.items())))
            timings.reset(token)

    if attach_security:
        attach_production_security(application)

    return application


app = create_app()
