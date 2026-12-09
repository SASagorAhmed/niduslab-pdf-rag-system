import json
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import book_visuals
from app.config import ACTIVE_CHUNKED_DIR


@pytest.fixture(scope="module")
def parents():
    with (ACTIVE_CHUNKED_DIR / "records.jsonl").open(encoding="utf-8") as stream:
        return {record["id"]: record for record in map(json.loads, stream)}


def client_for(parents):
    app = FastAPI()
    app.state.generator = SimpleNamespace(retriever=SimpleNamespace(parents=parents))
    book_visuals.attach_book_visuals(app)
    return TestClient(app)


def query(record):
    return dict(kind=record["content_type"], page=record["pdf_page"], label=record["label"], section=record["section"])


def test_all_original_figures_and_tables(parents):
    totals = {"figure": 0, "table": 0}
    with client_for(parents) as client:
        for record in parents.values():
            kind = record["content_type"]
            if kind not in totals:
                continue
            totals[kind] += 1
            source = record["source"]
            response = client.get("/ui/book-visual", params=query(record))
            assert response.status_code == 200
            assert response.json()["caption"] == source["caption"]
            if kind == "table":
                expected = {"headers": source["headers"], "rows": source["rows"]}
                if source.get("axis_labels"):
                    expected["axis_labels"] = source["axis_labels"]
                assert response.json()["table"] == expected
            else:
                response = client.get("/ui/book-visual", params={**query(record), "image": "true"})
                assert response.status_code == 200 and response.headers["content-type"] == "image/png"
                crop = pymupdf.Pixmap(response.content)
                render = pymupdf.Pixmap(str(book_visuals.EXTRACTED_DIR / source["render"]))
                x, y = 60, int(book_visuals.FIGURE_TOPS[source["label"]] * 1.5)
                expected = b"".join(
                    render.samples_mv[(y + row) * render.stride + x * render.n:
                                      (y + row) * render.stride + (x + crop.width) * render.n]
                    for row in range(crop.height)
                )
                assert crop.samples == expected
    assert totals == {"figure": 18, "table": 15}


def test_missing_figure_mismatched_reference_and_table_fallback(parents, monkeypatch, tmp_path):
    figure = next(record for record in parents.values() if record["content_type"] == "figure")
    table = next(record for record in parents.values() if record["content_type"] == "table")
    no_rows = {**table, "source": {**table["source"], "rows": []}}
    monkeypatch.setattr(book_visuals, "EXTRACTED_DIR", tmp_path)
    with client_for({figure["id"]: figure, table["id"]: no_rows}) as client:
        assert client.get("/ui/book-visual", params={**query(figure), "page": 1}).status_code == 404
        assert client.get("/ui/book-visual", params={**query(figure), "section": "Wrong section"}).status_code == 404
        assert client.get("/ui/book-visual", params={**query(figure), "image": "true"}).status_code == 404
        assert client.get("/ui/book-visual", params=query(table)).json()["table"] is None
        response = client.get("/ui/book-visual", params={**query(table), "image": "true"})
        assert response.status_code == 200 and pymupdf.Pixmap(response.content).width > 1
