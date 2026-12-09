import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.answer_generator import GroundedAnswerGenerator
from app.config import ACTIVE_CHUNKED_DIR
from app.conversation_context import ContextTurn, interpret
from app.main import verified_references
from app.query_understanding import QueryUnderstanding
from app.ui_normalization import variants
from ui_api import original_visual


@pytest.fixture(scope="module")
def generator():
    with (ACTIVE_CHUNKED_DIR / "records.jsonl").open(encoding="utf-8") as stream:
        parents = {record["id"]: record for record in map(json.loads, stream)}
    return SimpleNamespace(retriever=SimpleNamespace(parents=parents))


def reference(generator, label):
    for key, record in generator.retriever.parents.items():
        if record["label"] == label:
            result = original_visual(key, generator.retriever.parents)
            return key, verified_references(result, generator.retriever.parents)[0].model_dump()
    raise AssertionError(label)


def test_ask_for_a_diagram_then_use_clarification_without_loop(generator):
    original = "Can you show some diagram?"
    assert interpret(original, (), generator).clarification == "figure"
    context = (ContextTurn(original, clarification="figure"),)
    resolved = interpret("Gradient descent", context, generator)
    assert resolved.visual_id == reference(generator, "Figure 2.3.1")[0]
    assert interpret("Can you show a diagram?", context, generator).unresolved
    assert interpret("What is a decision tree?", context, generator).question == "What is a decision tree?"


def test_pronouns_explanations_and_independent_topics(generator):
    context = (ContextTurn("What is gradient descent?"),)
    assert interpret("How does it work?", context, generator).question == "How does gradient descent work?"
    assert interpret("Explain more", context, generator).question == "Explain gradient descent in more detail."
    assert interpret("Show its diagram", context, generator).visual_id == reference(generator, "Figure 2.3.1")[0]
    for question in ("What is machine language?", "What is a decision tree?", "How does a neural network learn its weights?"):
        assert interpret(question, context, generator).question == question


def test_ordered_visuals_and_expiring_lookback(generator):
    _, first = reference(generator, "Figure 5.3.1")
    chosen, second = reference(generator, "Figure 5.5.1")
    prior = ContextTurn("Compare the two plots", (first, second))
    assert interpret("Show the second one", (prior,), generator).visual_id == chosen
    assert interpret("Show that figure", (prior,), generator).clarification == "reference"
    older = ContextTurn("Show ROC", (first,))
    filler = ContextTurn("What is a decision tree?")
    question = "Show the earlier figure"
    assert interpret(question, (older, filler, filler, filler), generator).visual_id == reference(generator, "Figure 5.3.1")[0]
    assert interpret(question, (older, filler, filler, filler, filler), generator).clarification == "reference"
    assert interpret(question, (ContextTurn(question, clarification="reference"),), generator).unresolved


def test_contextual_gemini_choice_is_bounded_to_cited_visuals(generator):
    _, roc = reference(generator, "Figure 5.3.1")
    _, loss = reference(generator, "Figure 5.5.1")
    client = Mock()
    portal = SimpleNamespace(retriever=generator.retriever, gemini=client)
    history = (ContextTurn("Compare those plots", (roc, loss)),)
    question = "What trend does that figure show for validation loss?"
    approved = "What trend does Figure 5.5.1 show for validation loss?"
    client.choose_query.return_value = approved
    assert interpret(question, history, portal).question == approved
    client.choose_query.assert_called_once_with(question, (approved,))
    client.choose_query.return_value = "What is the formula for Figure 9.3.1?"
    assert interpret(question, history, portal).clarification == "reference"


def test_ambiguous_initials_and_malformed_spelling(generator):
    understanding = QueryUnderstanding(generator.retriever.parents)
    assert "gradient descent" in variants("GD", understanding)[0].lower()
    assert "machine learning" in variants("wht is ml", understanding)[0].lower()
    assert variants("break down gradient descent", understanding) == ("Explain gradient descent?",)
    assert not variants("What is machine language?", understanding)
    history = (ContextTurn("What is machine language?", insufficient=True),)
    assert interpret("ML", history, generator).clarification == "abbreviation"
    pending = (ContextTurn("ML", clarification="abbreviation"),)
    assert interpret("Machine language", pending, generator).question == "What is machine language?"
    assert interpret("ML", pending, generator).unresolved


def test_visual_caption_still_requires_current_verified_record(generator):
    identifier, _ = reference(generator, "Figure 2.3.1")
    assert interpret("Show Figure 2.3.1.", (), generator).visual_id == identifier
    parent = generator.retriever.parents[identifier]
    wrong = {identifier: {**parent, "source": {**parent["source"], "caption": "Invented caption"}}}
    assert original_visual(identifier, wrong) is None


def test_companion_search_retries_current_facet_without_prior_evidence(monkeypatch):
    app = GroundedAnswerGenerator(SimpleNamespace(parents={}), None)
    calls = []

    def search(question, depth=5):
        calls.append((question, depth))
        return []

    monkeypatch.setattr(app, "search", search)
    monkeypatch.setattr(app, "gate", lambda *_: SimpleNamespace(accepted=False, reason="no_qualifying_parent"))
    question = "What is machine language?"
    assert app.answer(question, expand_search=True).status == "no_qualifying_parent"
    assert calls == [(question, 5), (question, 8)]


def test_companion_hybrid_retry_keeps_exact_detail_refusal(monkeypatch):
    retriever = Mock(parents={})
    retriever.retrieve.return_value = []
    app = GroundedAnswerGenerator(retriever, None, ranker=Mock())
    empty = SimpleNamespace(accepted=False, reason="no_qualifying_parent")
    gate = Mock(return_value=empty)
    monkeypatch.setattr(app, "gate", gate)
    monkeypatch.setattr(app, "search", lambda question, depth=5: [])
    question = "Describe how the book compares these curves."
    assert app.answer(question, expand_search=True).status == "no_qualifying_parent"
    retriever.retrieve.assert_called_once_with(question, top_k=8, strategy="hybrid")
    assert gate.call_args.kwargs == {"hybrid": True}

    retriever.retrieve.reset_mock()
    gate.return_value = SimpleNamespace(accepted=False, reason="requested_detail_unsupported")
    assert app.answer(question, expand_search=True).status == "requested_detail_unsupported"
    retriever.retrieve.assert_not_called()

@pytest.mark.parametrize("reason", ["no_qualifying_parent", "requested_detail_unsupported"])
def test_explicit_figure_keeps_hard_unsupported_gate(generator, monkeypatch, reason):
    identifier, _ = reference(generator, "Figure 2.3.1")
    child = {"id": "figure-child", "original_record_id": identifier,
             "citation_type": "figure", "label": "Figure 2.3.1"}
    retriever = SimpleNamespace(parents=generator.retriever.parents, segments={child["id"]: child})
    pipeline = GroundedAnswerGenerator(retriever, None)
    missed = SimpleNamespace(accepted=False, reason=reason, support=())
    monkeypatch.setattr(pipeline, "search", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(pipeline, "retry_evidence", lambda *_args, **_kwargs: missed)
    monkeypatch.setattr(pipeline, "gate", lambda *_args, **_kwargs: missed)
    plan, failure = pipeline.evidence_plan(
        "What visual details does Figure 2.3.1 show?", None, expand_search=True
    )
    if reason == "requested_detail_unsupported":
        assert not plan and failure == reason
    else:
        assert failure is None
        assert {w["source"]["original_record_id"] for _, witnesses in plan for w in witnesses} == {identifier}
