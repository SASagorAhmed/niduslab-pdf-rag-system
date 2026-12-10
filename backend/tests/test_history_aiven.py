"""Opt-in integration with Aiven using synthetic answers and isolated test users."""

import os
from uuid import uuid4

import pymysql
import pymupdf
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.history_api import COOKIE, attach_history, recent_context
from app.history_db import configured_db_name, connect
from ui_api import EvidenceAnswer, create_ui_app

pytestmark = pytest.mark.skipif(os.getenv("NIDUS_LIVE_HISTORY") != "1", reason="Opt in to Aiven history tests")


def application():
    app = FastAPI()

    def answer(body, request, history):
        if body.question == "Synthetic provider failure":
            raise HTTPException(502, "The answer provider is temporarily unavailable.")
        return EvidenceAnswer(
            answer="Synthetic NidusLab explanation.",
            book_passages=["Synthetic passage."],
            sources=[{"section": "Fixture section", "page": 17, "type": "figure", "label": "Figure 2.3.1"},
                     {"section": "Fixture appendix", "page": 47, "type": "table", "label": "Table A.1.1"}],
            evidence=[["Synthetic passage."], ["Exact table excerpt."]],
        ), [{"figure_number": "2.3.1", "caption": "Synthetic caption.", "pdf_page": 17,
             "asset_reference": "/reference/Machine_Learning_Essentials.pdf#page=17"}]

    attach_history(app, answer)
    return app


@pytest.fixture
def clients():
    app = application()
    cookies = []
    try:
        with TestClient(app, base_url="https://testserver") as first, TestClient(app, base_url="https://testserver") as second:
            for client in (first, second):
                response = client.get("/ui/history")
                assert response.status_code == 200 and response.json() == []
                cookies.append(client.cookies[COOKIE])
                header = response.headers["set-cookie"]
                assert all(flag in header for flag in ("Secure", "HttpOnly", "SameSite=strict", "Path=/", "Max-Age=31536000"))
                assert response.headers["cache-control"] == "no-store"
            assert cookies[0] != cookies[1]
            yield first, second
    finally:
        if cookies:
            with connect() as cursor:
                cursor.executemany("DELETE FROM anonymous_users WHERE device_id=%s", [(cookie,) for cookie in cookies])


def test_aiven_schema_foreign_keys_and_reconnection():
    expected = {"anonymous_users", "conversations", "messages", "message_sources", "message_figures"}
    with connect() as cursor:
        cursor.execute("SELECT CONNECTION_ID() AS id, @@session.time_zone AS zone")
        first = cursor.fetchone()
        assert first["zone"] == "+00:00"
        cursor.execute(
            """SELECT TABLE_NAME AS name, ENGINE AS engine, TABLE_COLLATION AS collation
               FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE()"""
        )
        rows = cursor.fetchall()
        assert expected <= {row["name"] for row in rows}
        assert all(row["engine"] == "InnoDB" and row["collation"].startswith("utf8mb4")
                   for row in rows if row["name"] in expected)
    with connect(fresh=True) as cursor:
        cursor.execute("SELECT CONNECTION_ID() AS id, DATABASE() AS name")
        reopened = cursor.fetchone()
        assert reopened["id"] != first["id"] and reopened["name"] == configured_db_name()
        with pytest.raises(pymysql.IntegrityError) as failure:
            cursor.execute(
                "INSERT INTO messages (conversation_id, turn_id, role, content) VALUES (%s,%s,'user','orphan')",
                (str(uuid4()), str(uuid4())),
            )
        assert failure.value.args[0] == 1452


def test_aiven_history_lifecycle(clients):
    owner, stranger = clients
    root = "/ui/history"
    conversation = str(uuid4())
    path = f"{root}/{conversation}"
    assert owner.put(path).status_code == 204
    assert owner.get(path).json()["turns"] == []
    assert stranger.put(path).status_code == 404
    assert stranger.get(path).status_code == 404
    assert stranger.patch(path, json={"title": "stolen"}).status_code == 404
    assert stranger.delete(path).status_code == 404
    assert stranger.put(f"{path}/turns/{uuid4()}", json={"question": "Hidden"}).status_code == 404
    assert owner.delete(path, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert stranger.get(root).json() == []

    question = {"question": "Fixture question"}
    turn = f"{path}/turns/{uuid4()}"
    saved = owner.put(turn, json=question)
    assert saved.status_code == 200
    assert owner.put(turn, json=question).json() == saved.json()
    assert owner.put(turn, json={"question": "Changed question"}).status_code == 409
    failure = owner.put(f"{path}/turns/{uuid4()}", json={"question": "Synthetic provider failure"})
    assert failure.status_code == 502
    assert owner.patch(path, json={"title": "Renamed chat"}).status_code == 204
    for query in ("fixture question", "renamed"):
        listing = owner.get(root, params={"q": query}).json()
        assert [(item["id"], item["title"]) for item in listing] == [(conversation, "Renamed chat")]
        assert listing[0]["created_at"].endswith("+00:00") and listing[0]["updated_at"].endswith("+00:00")
    assert stranger.get(root, params={"q": "renamed"}).json() == []

    with TestClient(application(), base_url="https://testserver", cookies={COOKIE: owner.cookies[COOKIE]}) as reopened:
        restored = reopened.get(path).json()
        assert restored["title"] == "Renamed chat"
        assert len(restored["turns"]) == 2
        assert restored["turns"][0]["question"] == question["question"]
        assert restored["turns"][0]["answer"] == saved.json()
        assert restored["turns"][0]["answer"]["book_passages"] == ["Synthetic passage."]
        assert restored["turns"][0]["answer"]["sources"][0]["page"] == 17
        assert restored["turns"][0]["answer"]["figures"][0]["caption"] == "Synthetic caption."
        assert "answer" not in restored["turns"][1]

    with connect() as cursor:
        cursor.execute("SELECT id FROM messages WHERE conversation_id=%s AND role='assistant'", (conversation,))
        message = cursor.fetchone()["id"]
    assert owner.delete(path).status_code == 204
    assert owner.get(path).status_code == 404
    with connect() as cursor:
        for table in ("message_sources", "message_figures"):
            cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE message_id=%s", (message,))
            assert cursor.fetchone()["count"] == 0
        cursor.execute("SELECT COUNT(*) AS count FROM messages WHERE conversation_id=%s", (conversation,))
        assert cursor.fetchone()["count"] == 0


def test_aiven_clear_and_pdf_export_are_owner_scoped(clients):
    owner, stranger = clients
    root = "/ui/history"
    paths = [f"{root}/{uuid4()}" for _ in range(3)]
    question = "Does η = 0.1 converge?"
    for client, path in zip((owner, owner, stranger), paths):
        assert client.put(path).status_code == 204
        assert client.put(f"{path}/turns/{uuid4()}", json={"question": question}).status_code == 200
    assert stranger.get(paths[0] + "/export.pdf").status_code == 404
    export = owner.get(paths[0] + "/export.pdf")
    assert export.status_code == 200 and export.headers["content-type"] == "application/pdf"
    assert export.headers["cache-control"] == "no-store"
    with pymupdf.open(stream=export.content) as pdf:
        text = "\n".join(page.get_text() for page in pdf)
    for value in (question, "Conversation created", "Book Answer", "Synthetic passage.",
                  "NidusLab Explanation", "Synthetic NidusLab explanation.", "PDF page 17",
                  "Figure 2.3.1", "Table A.1.1", "Exact table excerpt.", "Synthetic caption."):
        assert value in text

    own_ids = [path.rsplit("/", 1)[1] for path in paths[:2]]
    anonymous_id = owner.cookies[COOKIE]
    with connect() as cursor:
        cursor.execute("SELECT id FROM messages WHERE conversation_id IN (%s,%s)", own_ids)
        message_ids = [row["id"] for row in cursor.fetchall()]
    assert len(message_ids) == 4
    with TestClient(application(), base_url="https://testserver") as anonymous:
        assert anonymous.delete(root).status_code == 401
    assert owner.delete(root, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert owner.delete(root).status_code == 204
    assert owner.cookies[COOKIE] == anonymous_id
    assert owner.get(root).json() == []
    assert owner.cookies[COOKIE] == anonymous_id
    assert owner.get(paths[0] + "/export.pdf").status_code == 404
    surviving = stranger.get(paths[2]).json()["turns"][0]["answer"]
    assert len(surviving["sources"]) == 2 and len(surviving["figures"]) == 1
    placeholders = ",".join("%s" for _ in message_ids)
    with connect() as cursor:
        for table, field in (("messages", "id"), ("message_sources", "message_id"), ("message_figures", "message_id")):
            cursor.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE {field} IN ({placeholders})", message_ids)
            assert cursor.fetchone()["count"] == 0
        cursor.execute("SELECT id FROM anonymous_users WHERE device_id=%s", (anonymous_id,))
        assert cursor.fetchone()


def test_local_calculator_answer_restores_from_aiven(monkeypatch):
    from app.chat_intent import ChatIntent
    from app.main import DeferredGemini

    monkeypatch.setattr(DeferredGemini, "decide_intent", lambda _, q, h, **options: ChatIntent(route="BOOK_RELATED", book_query=q))
    device = None
    try:
        with TestClient(create_ui_app(), base_url="https://testserver") as client:
            root = "/ui/history"
            assert client.get(root).status_code == 200
            device = client.cookies[COOKIE]
            path = f"{root}/{uuid4()}"
            assert client.put(path).status_code == 204
            question = "House-price model: 70 m², 5 years old. Price?"
            response = client.put(f"{path}/turns/{uuid4()}", json={"question": question})
            assert response.status_code == 200
            payload = response.json()
            assert "179,500" in payload["answer"]
            assert any(source["page"] == 16 and source["type"] == "formula" for source in payload["sources"])
            assert client.get(path).json()["turns"][0]["answer"] == payload
    finally:
        if device:
            with connect() as cursor:
                cursor.execute("DELETE FROM anonymous_users WHERE device_id=%s", (device,))


def test_clarification_and_original_question_survive_aiven_reload(monkeypatch):
    from app.chat_intent import ChatIntent
    from app.main import DeferredGemini

    clarification = "Which topic would you like a diagram for?"

    def decide(_, question, history, **options):
        if question == "Can you show some diagram?":
            return ChatIntent(route="CLARIFICATION_REQUIRED", clarification=clarification)
        if question == "Gradient descent":
            assert history[-1].clarification == clarification
            return ChatIntent(route="BOOK_RELATED", book_query="Show a gradient descent figure",
                              visual_kind="figure", visual_topic="Gradient descent")
        return ChatIntent(route="BOOK_RELATED", book_query=question, visual_label="Figure 5.3.1")

    monkeypatch.setattr(DeferredGemini, "decide_intent", decide)
    device = None
    try:
        application = create_ui_app()
        with TestClient(application, base_url="https://testserver") as client:
            root = "/ui/history"
            assert client.get(root).status_code == 200
            device = client.cookies[COOKIE]
            conversation = str(uuid4())
            path = f"{root}/{conversation}"
            assert client.put(path).status_code == 204
            question = "Can you show some diagram?"
            prompt = client.put(f"{path}/turns/{uuid4()}", json={"question": question})
            assert prompt.status_code == 200 and prompt.json()["clarification"] == clarification
            assert prompt.json()["sources"] == []
            reopened = TestClient(application, base_url="https://testserver", cookies={COOKIE: device})
            assert reopened.get(path).json()["turns"][0]["answer"]["clarification"] == clarification
            reply = reopened.put(f"{path}/turns/{uuid4()}", json={"question": "Gradient descent"})
            assert reply.status_code == 200
            assert any(source["label"] == "Figure 2.3.1" and source["page"] == 13 for source in reply.json()["sources"])
            turns = reopened.get(path).json()["turns"]
            assert [turn["question"] for turn in turns] == [question, "Gradient descent"]
            assert turns[1]["answer"]["figures"][0]["figure_number"] == "2.3.1"
            reopened.close()
            for _ in range(5):
                assert client.put(f"{path}/turns/{uuid4()}", json={"question": "Show Figure 5.3.1."}).status_code == 200
            with connect() as cursor:
                cursor.execute(
                    "INSERT INTO messages (conversation_id, turn_id, role, content) VALUES (%s,%s,'user','Unfinished')",
                    (conversation, str(uuid4())),
                )
                cutoff = cursor.lastrowid
                context = recent_context(cursor, conversation, cutoff + 1)
                assert len(context) == 5
                assert all(item.question == "Show Figure 5.3.1." for item in context)
            assert len(client.get(path).json()["turns"]) == 8
    finally:
        if device:
            with connect() as cursor:
                cursor.execute("DELETE FROM anonymous_users WHERE device_id=%s", (device,))


def test_changed_inputs_after_reopening_saved_conversation(monkeypatch):
    from app.chat_intent import ChatIntent
    from app.main import DeferredGemini

    def decide(_, question, history, **options):
        if history:
            assert history[-1].question == "House-price model: 70 m², 5 years old. Price?"
            return ChatIntent(route="BOOK_RELATED", book_query="House-price model for 80 m².",
                              scenario_method="house_price", context_turn=len(history))
        return ChatIntent(route="BOOK_RELATED", book_query=question)

    monkeypatch.setattr(DeferredGemini, "decide_intent", decide)
    device = None
    try:
        app = create_ui_app()
        with TestClient(app, base_url="https://testserver") as first:
            assert first.get("/ui/history").status_code == 200
            device = first.cookies[COOKIE]
            path = f"/ui/history/{uuid4()}"
            original = "House-price model: 70 m², 5 years old. Price?"
            assert first.put(path).status_code == 204
            assert "$179,500" in first.put(f"{path}/turns/{uuid4()}", json={"question": original}).json()["answer"]
            reopened = TestClient(app, base_url="https://testserver", cookies={COOKIE: device})
            revised = "What if it is 80 m² instead?"
            response = reopened.put(f"{path}/turns/{uuid4()}", json={"question": revised})
            assert response.status_code == 200
            assert "$200,500" in response.json()["answer"]
            saved = reopened.get(path).json()["turns"]
            assert [turn["question"] for turn in saved] == [original, revised]
            assert saved[-1]["answer"]["sources"][0]["page"] == 16
            reopened.close()
    finally:
        if device:
            with connect() as cursor:
                cursor.execute("DELETE FROM anonymous_users WHERE device_id=%s", (device,))
