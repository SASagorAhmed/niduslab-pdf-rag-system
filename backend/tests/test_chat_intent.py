import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.answer_generator import AnswerResult, GeminiClient, ProviderError, open_gemini, source_citation
from app.chat_intent import ChatIntent
from app.conversation_context import ContextTurn, INSUFFICIENT
from app.query_understanding import QueryUnderstanding
from ui_api import create_ui_app


def test_rejects_freeform_social_answers_and_unrecognized_routes():
    for payload in (
        {"route": "GENERAL", "social_response": "Earthquakes are caused by fault movements."},
        {"route": "OUTSIDE_BOOK", "social_response": "I'm here to help."},
        {"route": "BOOK_RELATED"},
        {"route": "CLARIFICATION_REQUIRED", "clarification": "Which term? Which chapter?"},
    ):
        with pytest.raises(ValidationError):
            ChatIntent.model_validate(payload)


def test_gemini_retries_malformed_output_and_sends_five_completed_turns(monkeypatch):
    monkeypatch.setattr("app.answer_generator.sleep", lambda _: None)
    sdk = Mock()
    request = sdk.models.generate_content
    request.side_effect = [
        SimpleNamespace(text="{"),
        SimpleNamespace(text='{"route":"GENERAL","social_response":"Glad I could help!"}'),
    ]
    history = tuple(ContextTurn(f"question {i}", assistant=f"answer {i}") for i in range(6))
    client = GeminiClient(sdk, "gemini-test")
    assert client.decide_intent("That helped!", history).route == "GENERAL"
    payload = json.loads(request.call_args.kwargs["contents"])
    assert payload["current_message"] == "That helped!"
    assert [pair["user"] for pair in payload["intent_context"]] == [f"question {i}" for i in range(1, 6)]
    request.side_effect = None
    request.return_value = SimpleNamespace(text="invalid")
    request.reset_mock()
    with pytest.raises(ProviderError):
        client.decide_intent("What is an earthquake?", ())
    assert request.call_count == 2


@pytest.fixture
def chat():
    app = create_ui_app()
    parent = {
        "id": "p", "pdf_page": 13, "printed_page_label": "9", "section": "2.3 Optimisation",
        "citation_type": "text", "label": "", "text": "The update takes a step along the negative gradient.",
    }
    generator = Mock()
    generator.retriever.parents = {"p": parent}
    generator.query_understanding = QueryUnderstanding({"p": parent})
    app.state.generator = generator
    return TestClient(app), generator, parent


def test_companion_separates_social_facts_and_provider_errors(chat):
    client, generator, _ = chat
    generator.gemini.decide_intent.return_value = ChatIntent(route="GENERAL", social_response="Glad I could help!")
    social = client.post("/ui/ask", json={"question": "You made that click for me."}).json()
    assert social["answer"] == "Glad I could help!" and social["sources"] == []
    generator.answer.assert_not_called()

    generator.gemini.decide_intent.return_value = ChatIntent(route="BOOK_RELATED", book_query="What causes earthquakes?")
    generator.answer.return_value = AnswerResult("", [], "no_qualifying_parent", False)
    factual = client.post("/ui/ask", json={"question": "What causes earthquakes?"}).json()
    assert factual["answer"] == INSUFFICIENT and factual["sources"] == []
    generator.answer.assert_called_once()

    generator.gemini.decide_intent.side_effect = ProviderError(503)
    response = client.post("/ui/ask", json={"question": "Explain GD"})
    assert response.status_code == 502 and INSUFFICIENT not in response.text


def test_verified_table_relationship_survives_provider_error(chat):
    from app.config import ACTIVE_CHUNKED_DIR

    client, generator, _ = chat
    with (ACTIVE_CHUNKED_DIR / "records.jsonl").open(encoding="utf-8") as stream:
        table = next(parent for parent in map(json.loads, stream) if parent["label"] == "Table 3.5.1")
    generator.retriever.parents[table["id"]] = table
    generator.gemini.decide_intent.side_effect = ProviderError(503)
    for question in ("Does Ridge Regression set some model weights exactly to zero?",
                     "Can ridge turn a fitted feature's weight into an exact zero?"):
        response = client.post("/ui/ask", json={"question": question})
        assert response.status_code == 200
        result = response.json()
        assert result["answer"].startswith("No.") and "**Lasso** yes" in result["answer"]
        assert [(source["label"], source["page"]) for source in result["sources"]] == [("Table 3.5.1", 18)]
    generator.answer.assert_not_called()


def test_clarify_then_search_mixed_reply_and_reject_fabricated_quote(chat):
    client, generator, parent = chat
    prompt = "Which optimisation method would you like to study?"
    generator.gemini.decide_intent.return_value = ChatIntent(route="CLARIFICATION_REQUIRED", clarification=prompt)
    response = client.post("/ui/ask", json={"question": "Explain the optimisation method."})
    assert response.json()["clarification"] == prompt
    generator.answer.assert_not_called()
    history = [{"question": "Explain the optimisation method.", "answer": prompt, "clarification": prompt}]
    query = "How does gradient descent update weights?"
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="MIXED", book_query=query, social_response="Sounds good!",
    )
    citation = source_citation("p", parent)
    generator.answer.return_value = AnswerResult(
        parent["text"], [citation], "answered", True,
        verified_quotes=({"source_id": "p", "quote": parent["text"]},),
    )
    response = client.post("/ui/ask", json={"question": "Thanks, GD.", "context": history}).json()
    assert response["search_interpretation"] == query and response["conversational_reply"] == "Sounds good!"
    assert response["book_passages"] == [parent["text"]] and response["sources"][0]["page"] == 13
    assert generator.answer.call_args.args == (query,)
    assert generator.answer.call_args.kwargs["conversation"][1][0].assistant == prompt
    generator.answer.return_value = AnswerResult(
        "Invented", [citation], "answered", True,
        verified_quotes=({"source_id": "p", "quote": "This is not in the book."},),
    )
    assert client.post("/ui/ask", json={"question": "Thanks, GD.", "context": history}).status_code == 502


def test_ambiguous_table_change_retrieves_again_but_cannot_invent_effect(chat):
    client, generator, _ = chat
    prompt = "Which value in the table would you like to change?"
    generator.gemini.decide_intent.return_value = ChatIntent(route="CLARIFICATION_REQUIRED", clarification=prompt)
    question = "What if the value changes?"
    context = [{"question": "Explain Table 1.2.1", "answer": "It lists housing data."}]
    assert client.post("/ui/ask", json={"question": question, "context": context}).json()["clarification"] == prompt
    generator.answer.assert_not_called()
    context.append({"question": question, "answer": prompt, "clarification": prompt})
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="BOOK_RELATED", book_query="How does changing the second row area in Table 1.2.1 affect its price?",
        context_turn=1,
    )
    generator.answer.return_value = AnswerResult("", [], "no_qualifying_parent", False)
    reply = client.post("/ui/ask", json={"question": "The second row area.", "context": context}).json()
    assert reply["answer"] == "I couldn't find sufficient information about this in the provided book."
    assert reply["sources"] == []
    assert "Table 1.2.1" in generator.answer.call_args.args[0]


def test_visual_label_cannot_replace_substantive_retrieval(chat):
    client, generator, _ = chat
    query = "Does Table 1.2.1 give a formula for predicting a sale price when distance changes?"
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="BOOK_RELATED", book_query="Show Table 1.2.1", visual_label="Table 1.2.1",
    )
    generator.answer.return_value = AnswerResult("", [], "no_qualifying_parent", False)
    response = client.post("/ui/ask", json={"question": query})
    assert response.status_code == 200
    assert response.json()["insufficient"] and response.json()["sources"] == []
    assert generator.answer.call_args.args == (query,)


def test_changed_value_uses_original_user_input_not_assistant_or_normalized_number(chat):
    from app.config import ACTIVE_CHUNKED_DIR
    from app.calculator import HOUSE_ID

    client, generator, _ = chat
    with (ACTIVE_CHUNKED_DIR / "records.jsonl").open(encoding="utf-8") as stream:
        parent = next(record for record in map(json.loads, stream) if record["id"] == HOUSE_ID)
    generator.retriever.parents = {HOUSE_ID: parent}
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="BOOK_RELATED", scenario_method="house_price", context_turn=1,
        book_query="Predict the house price for 900 m² and 999 years.",
    )
    context = [{"question": "House-price model: 70 m², 5 years old. Price?", "answer": "Use 999 years."}]
    response = client.post("/ui/ask", json={"question": "What if it is 80 m² instead?", "context": context})
    assert response.status_code == 200
    assert "$200,500" in response.json()["answer"]
    assert response.json()["sources"][0]["page"] == 16
    generator.answer.assert_not_called()


@pytest.mark.skipif(os.getenv("NIDUS_LIVE_INTENT") != "1", reason="Opt in to the live intent benchmark")
def test_live_held_out_routes():
    cases = [
        ("GENERAL", "You've been really patient with me today.", ()),
        ("GENERAL", "I think I'll take a break now. Catch you later.", ()),
        ("GENERAL", "Hope your morning's going well!", ()),
        ("BOOK_RELATED", "How does a tsunami travel across an ocean?", ()),
        ("BOOK_RELATED", "Why does a wider margin help an SVM?", ()),
        ("BOOK_RELATED", "How does it choose the next split?", (ContextTurn("Tell me about decision trees.", assistant="We were discussing decision trees."),)),
        ("MIXED", "Cheers for the help! Can you compare ridge and lasso?", ()),
        ("MIXED", "Morning! What's the capital of Norway?", ()),
        ("MIXED", "Thanks, and how does k-means pick its centroids?", ()),
        ("CLARIFICATION_REQUIRED", "Could you unpack the method from that section?", ()),
        ("CLARIFICATION_REQUIRED", "Which of those charts should I use?", ()),
        ("CLARIFICATION_REQUIRED", "Show a table for the thing I was talking about.", ()),
    ]
    results = []
    with open_gemini() as gemini:
        for expected, question, history in cases:
            try:
                actual = gemini.decide_intent(question, history).route
            except ProviderError:
                actual = "PROVIDER_OR_SCHEMA_ERROR"
            results.append((expected, actual))
            print(f"{expected} -> {actual} | {question}", flush=True)
    print(f"Correct: {sum(expected == actual for expected, actual in results)}/{len(results)}", flush=True)
    assert all(expected == actual for expected, actual in results)

def test_standalone_calculator_survives_intent_provider_failure(chat):
    client, generator, _ = chat
    question = "House-price model: 70 m², 5 years old. Price?"
    generator.gemini.decide_intent.side_effect = ProviderError(429)
    generator.answer.return_value = AnswerResult("179,500", [], "calculation_missing_input", False)
    response = client.post("/ui/ask", json={"question": question})
    assert response.status_code == 200
    generator.gemini.decide_intent.assert_not_called()
    generator.answer.assert_called_once_with(question, expand_search=True, conversation=(question, ()))


def test_standalone_unsupported_detail_skips_intent_provider():
    from app.answer_generator import GroundedAnswerGenerator
    from app.retriever import RetrievalHit

    parent = {
        "id": "p", "pdf_page": 30, "printed_page_label": "26", "section": "6.1 k-Nearest Neighbours",
        "content_type": "text", "citation_type": "text", "label": "",
        "text": "A bank stores past customers described by scaled income and scaled credit history.",
    }

    class LocalRetriever:
        parents = {"p": parent}
        segments = {"s": {"id": "s", "original_record_id": "p", "text": parent["text"],
                          "citation_type": "text", "label": ""}}

        def retrieve(self, question, *, top_k=5, strategy="hybrid"):
            return [RetrievalHit(self.segments["s"], parent, {"original_record_id": "p"}, 0.2, 0.2)]

    gemini = Mock()
    gemini.decide_intent.side_effect = ProviderError(429)
    app = create_ui_app()
    app.state.generator = GroundedAnswerGenerator(LocalRetriever(), gemini)
    client = TestClient(app)
    response = client.post("/ui/ask", json={"question": "Give the exact annual salaries of the customers in the bank example."})
    assert response.status_code == 200
    body = response.json()
    assert body["insufficient"] is True and body["sources"] == []
    gemini.decide_intent.assert_not_called()
    gemini.generate.assert_not_called()


def test_daily_quota_error_surfaces_clear_user_notice(chat):
    client, generator, _ = chat
    generator.gemini.decide_intent.side_effect = ProviderError(429, daily_quota=True)
    response = client.post("/ui/ask", json={"question": "What is overfitting?"})
    assert response.status_code == 502
    assert response.json() == {"detail": "Today's Gemini daily quota has been reached. Please try again after the quota resets."}

    generator.gemini.decide_intent.side_effect = None
    generator.gemini.decide_intent.return_value = ChatIntent(route="BOOK_RELATED", book_query="What is overfitting?")
    generator.answer.return_value = AnswerResult("", [], "gemini_api_error", True, 0.1, 429, daily_quota=True)
    response = client.post("/ui/ask", json={"question": "What is overfitting?"})
    assert response.status_code == 502
    assert response.json() == {"detail": "Today's Gemini daily quota has been reached. Please try again after the quota resets."}
