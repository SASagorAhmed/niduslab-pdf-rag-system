"""Phase 11 HTTP contract and integration with the active local corpus."""

import json
import logging
import os
import shutil
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.answer_generator import ProviderError, UNKNOWN
from app.config import BACKEND_DIR, CHROMA_DIR
from app.evidence_audit_8_2 import load_cases
from app.main import CitationError, create_app, verified_references


@pytest.fixture(scope="module")
def index_copy(tmp_path_factory):
    return Path(shutil.copytree(CHROMA_DIR, tmp_path_factory.mktemp("api") / "index"))


@pytest.fixture(scope="module")
def cases():
    return {row["id"]: row["question"] for row in load_cases()}


class RecordedGemini:
    def __init__(self):
        self.calls = 0
        self.mode = "recorded"
        self.opens = 0
        self.closes = 0
        self.rows = {}
        for name in ("gemini_final_regression_78.json", "gemini_final_regression_retries.json"):
            report = json.loads((BACKEND_DIR / "evaluation" / name).read_text(encoding="utf-8"))
            self.rows.update({r["question"]: r for r in report["rows"] if r["status"] == "answered"})

    @contextmanager
    def open(self):
        self.opens += 1
        try:
            yield self
        finally:
            self.closes += 1

    def generate(self, question, evidence):
        self.calls += 1
        if self.mode == "failure":
            raise ProviderError(503)
        row = self.rows[question]
        quotes = row["verified_quotes"]
        if self.mode == "invalid":
            quotes = [{**quotes[0], "source_id": "unknown"}]
        elif self.mode == "duplicate":
            quotes = [quotes[0], quotes[0]]
        return json.dumps({"status": "answered", "claims": [{"text": row["answer"], "evidence": quotes}]})


@pytest.fixture(scope="module")
def local_api(index_copy):
    gemini = RecordedGemini()
    with TestClient(create_app(db=index_copy, gemini_factory=gemini.open, rerank=True)) as client:
        assert gemini.opens == 0
        yield client, gemini
    assert gemini.opens == gemini.closes == 1


def assert_contract(payload):
    assert set(payload) == {"answer", "sources"}
    assert isinstance(payload["answer"], str)
    assert isinstance(payload["sources"], list)
    for source in payload["sources"]:
        assert set(source) == {"section", "page", "type", "label"}
        assert type(source["page"]) is int and 1 <= source["page"] <= 48
        assert source["type"] in {"text", "table", "figure", "formula"}


@pytest.mark.parametrize(("case", "needle", "page", "kind", "label"), [
    ("P02", "overfitting", 16, "text", ""),
    ("TB01", "kernel svm", 47, "table", "Table A.1.1"),
    ("F01", "reject", 33, "figure", "Figure 7.1.1"),
    ("M02", "gradient", 13, "formula", ""),
    ("TB02", "rarely", 18, "table", "Table 3.5.1"),
    ("W01", "$179,500", 16, "formula", ""),
    ("P09", "0.09", 27, "figure", "Figure 5.3.1"),
])
def test_local_answers(local_api, cases, case, needle, page, kind, label):
    client, gemini = local_api
    before = gemini.calls
    response = client.post("/ask", json={"question": cases[case]})
    assert response.status_code == 200, response.text
    payload = response.json()
    assert_contract(payload)
    assert needle in payload["answer"].lower()
    assert (page, kind, label) in {(s["page"], s["type"], s["label"]) for s in payload["sources"]}
    if case == "TB02":
        assert {(17, "text"), (18, "table")} <= {(s["page"], s["type"]) for s in payload["sources"]}
    if case in {"W01", "P09"}:
        assert "Substitute:" in payload["answer"] and "Result:" in payload["answer"]
        assert gemini.calls == before
    print(case, json.dumps(payload, ensure_ascii=True))


@pytest.mark.parametrize("case", ["O05", "O08", "H01", "J02"])
def test_unsupported(local_api, cases, case):
    client, gemini = local_api
    before = gemini.calls
    response = client.post("/ask", json={"question": cases[case]})
    assert response.status_code == 200
    assert response.json() == {"answer": UNKNOWN, "sources": []}
    assert gemini.calls == before


@pytest.mark.parametrize(("question", "needle"), [
    ("Use the house-price model to predict the price for 70 m².", "age in years"),
    ("Use the house-price model to predict the price for 70 ft² and 5 years.", "area in m²"),
    ("Compute the square root of 37.", UNKNOWN),
])
def test_calculator_failure(local_api, question, needle):
    client, gemini = local_api
    before = gemini.calls
    response = client.post("/ask", json={"question": question})
    assert response.status_code == 200
    assert needle in response.json()["answer"]
    assert response.json()["sources"] == []
    assert gemini.calls == before


@pytest.mark.parametrize("data", [{}, {"question": ""}, {"question": "  "}, {"question": 42},
                                {"question": None}, {"question": "x", "extra": 1},
                                {"question": "word " * 256}])
def test_invalid_input(local_api, data):
    response = local_api[0].post("/ask", json=data)
    assert response.status_code == 422
    assert "input" not in response.json()


def test_invalid_json_and_swagger(local_api):
    client, _ = local_api
    bad = client.post("/ask", content='{"question": secret', headers={"Content-Type": "application/json"})
    assert bad.status_code == 422 and "secret" not in bad.text
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/ask"] and "get" in paths["/health"]


@pytest.mark.parametrize(("mode", "message"), [
    ("failure", "The answer provider is temporarily unavailable."),
    ("invalid", "The answer could not be verified."),
    ("duplicate", None),
])
def test_provider_failures_and_duplicate(local_api, cases, mode, message):
    client, gemini = local_api
    gemini.mode = mode
    try:
        response = client.post("/ask", json={"question": cases["TB01"]})
    finally:
        gemini.mode = "recorded"
    if message:
        assert response.status_code == 502 and response.json() == {"detail": message}
    else:
        assert response.status_code == 200 and len(response.json()["sources"]) == 1


def test_internal_reference_and_bad_metadata(local_api, cases):
    client, _ = local_api
    generator = client.app.state.generator
    result = generator.answer(cases["W01"])
    ref, = verified_references(result, generator.retriever.parents)
    assert (ref.page, ref.printed_page_label, ref.book_title) == (16, "12", "Machine Learning Essentials")
    assert ref.supporting_quotes
    with pytest.raises(CitationError):
        verified_references(replace(result, sources=[{**result.sources[0], "page": 12}]),
                            generator.retriever.parents)


def test_sanitized_internal_and_retrieval_errors(local_api, cases, monkeypatch):
    client, _ = local_api
    generator = client.app.state.generator

    def fail(*args, **kwargs):
        raise RuntimeError("private path or credential")

    with monkeypatch.context() as patch:
        patch.setattr(generator, "ranker", fail)
        failure = client.post("/ask", json={"question": cases["W01"]})
        assert failure.status_code == 503 and "credential" not in failure.text
    monkeypatch.setattr(generator, "answer", fail)
    failure = client.post("/ask", json={"question": cases["W01"]})
    assert failure.status_code == 500 and "credential" not in failure.text


def test_hybrid_timings_and_mandatory_cases(index_copy, cases, caplog):
    gemini = RecordedGemini()
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with TestClient(create_app(db=index_copy, gemini_factory=gemini.open, rerank=False)) as client:
            for case in ("W01", "P09", "TB01", "F01"):
                response = client.post("/ask", json={"question": cases[case]})
                assert response.status_code == 200 and response.json()["sources"], (case, response.text)
            # The hybrid-only candidates omit Table 3.5.1. A draft citing it must be rejected.
            refused = client.post("/ask", json={"question": cases["TB02"]})
            assert refused.status_code == 502
    messages = [record.getMessage() for record in caplog.records
                if record.name == "uvicorn.error" and record.getMessage().startswith(("ask_timings", "pipeline_startup"))]
    for name in ("pipeline_startup", "embedding_ms=", "retrieval_ms=", "calculator_ms=", "request_ms="):
        assert any(name in msg for msg in messages)
    assert sum("gemini_ms=" in msg for msg in messages) == gemini.calls == 3
    print("\n".join(messages))


@pytest.mark.skipif(os.environ.get("RUN_GEMINI_LIVE") != "1", reason="explicit opt-in to call Gemini")
@pytest.mark.parametrize(("case", "page", "label", "needle"), [
    ("TB01", 47, "Table A.1.1", "kernel svm"),
    ("F01", 33, "Figure 7.1.1", "reject"),
    ("TB02", 18, "Table 3.5.1", "zero"),
])
def test_live_ask_api(index_copy, cases, caplog, case, page, label, needle):
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        with TestClient(create_app(db=index_copy)) as client:
            question = cases[case] if case != "TB02" else "According to Table 3.5.1, does ridge regression set weights to exactly zero?"
            response = client.post("/ask", json={"question": question})
            assert response.status_code == 200, response.text
            payload = response.json()
            print("LIVE", case, json.dumps(payload, ensure_ascii=True))
            assert_contract(payload)
            assert needle in payload["answer"].lower()
            assert any(s["page"] == page and s["label"] == label for s in payload["sources"])
    for record in caplog.records:
        if record.name == "uvicorn.error":
            print(record.getMessage())
