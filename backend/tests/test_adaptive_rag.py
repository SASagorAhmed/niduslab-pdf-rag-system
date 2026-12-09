import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.answer_generator import GeminiClient, GroundedAnswerGenerator, ProviderError, verified_answer
from app.evidence_excerpts import excerpts_for
from app.query_understanding import QueryUnderstanding
from app.retriever import RetrievalHit


def record(name, text, page):
    return {"id": name, "text": text, "pdf_page": page, "printed_page_label": str(page - 4),
            "section": "Test section", "citation_type": "text", "label": ""}


PARENTS = {p["id"]: p for p in (
    record("ml", "Definition 1.1.1 (Machine learning). Models learn from data.", 5),
    record("overfit", "Definition 3.3.1 (Overfitting). It hurts generalization.", 16),
    record("regular", "Definition 3.5.1 (Regularisation). It reduces model complexity.", 17),
    record("gradient", "Definition 2.3.2 (Gradient descent). It follows the negative gradient.", 13),
)}


@pytest.mark.parametrize(("question", "search", "inferred"), [
    ("ml", "What is machine learning?", True),
    ("what is ml", "what is machine learning", True),
    ("what does ml stand for?", "Define machine learning.", True),
    ("What is ML?", "What is machine learning?", True),
    ("What does ML stand for?", "Define machine learning.", True),
    ("Define machine learning.", "Define machine learning.", False),
    ("What is machine language?", "What is machine language?", False),
    ("Explain regularization?", "Explain regularisation?", False),
    ("Does Ridge not set exactly 0 weights?", "Does Ridge not set exactly 0 weights?", False),
])
def test_corpus_query_understanding(question, search, inferred):
    facet, = QueryUnderstanding(PARENTS).plan(question)
    assert facet.question == question and facet.search == search
    assert bool(facet.interpretation) is inferred
    if inferred:
        assert "not attested" in facet.interpretation


def test_no_split_for_formula_arguments_or_negation():
    for question in ("House price for 70 m² and 5 years?", "Which is not true of Ridge and Lasso?"):
        assert len(QueryUnderstanding(PARENTS).plan(question)) == 1


def test_coverage_three_parents_and_deduplication():
    class Retriever:
        parents = PARENTS

        def retrieve(self, question, *, top_k):
            ids = {
                "Explain overfitting, regularization, and gradient descent?": ("overfit",),
                "Explain overfitting?": ("overfit", "overfit"),
                "Explain regularisation?": ("regular",),
                "Explain gradient descent?": ("gradient",),
            }[question]
            return [RetrievalHit({"id": f"child-{i}", "text": PARENTS[pid]["text"]}, PARENTS[pid],
                                 {"original_record_id": pid}, .25, .25) for i, pid in enumerate(ids)]

    gemini = Mock()

    def draft(question, evidence, complete=True):
        assert question == "Explain overfitting, regularization, and gradient descent?"
        assert [e["source_id"] for e in evidence] == ["overfit", "regular", "gradient"]
        return json.dumps({"status": "answered", "claims": [
            {"text": "This is a supported statement.", "facet_ids": [i], "evidence": [
                {"source_id": e["source_id"], "excerpt_id": next(iter(e["excerpts"]))}]}
            for i, e in enumerate(evidence if complete else evidence[:1], 1)
        ]})

    gemini.generate.side_effect = draft
    pipeline = GroundedAnswerGenerator(Retriever(), gemini)
    question = "Explain overfitting, regularization, and gradient descent?"
    assert len(pipeline.answer(question).sources) == 3
    gemini.generate.side_effect = lambda q, e: draft(q, e, complete=False)
    assert pipeline.answer(question).status == "model_insufficient"


def test_server_excerpt_exact_greek_and_parent_binding():
    text = "With η = 0.1 the steps approach the minimum smoothly."
    parent = record("fig", text, 13)
    excerpt = excerpts_for(parent)[0]
    assert excerpt.text == text[excerpt.start:excerpt.end] and excerpt.page == 13

    def response(source, support):
        return json.dumps({"status": "answered", "claims": [
            {"text": "The steps approach the minimum smoothly.", "evidence": [{"source_id": source, **support}]}]})

    results = []
    for source, support in (("fig", {"excerpt_id": excerpt.id}),
                            ("wrong", {"excerpt_id": excerpt.id}),
                            ("fig", {"excerpt_id": "e-unknown"}),
                            ("fig", {"quote": text.replace("η", "Η")})):
        results.append(verified_answer(response(source, support), "What happens?", {"fig": parent}, 0,
                                       excerpts={excerpt.id: excerpt}).status)
    assert results == ["answered", "unverified_citation", "unverified_citation", "unverified_citation"]


class FakeProviderError(Exception):
    def __init__(self, code, details=""):
        self.code = code
        self.details = details


@pytest.mark.parametrize(("failures", "expected_waits", "success"), [
    ([503, 429], [.5, 1], True),
    ([504], [.5], True),
    ([400], [], False),
    ([503, 503, 503], [.5, 1], False),
    ([429], [], False),
])
def test_transient_provider_retries(monkeypatch, failures, expected_waits, success):
    wait = Mock()
    monkeypatch.setattr("app.answer_generator.sleep", wait)
    sdk = Mock()
    sdk.models.generate_content.side_effect = [
        *(FakeProviderError(code, "requestsPerDay" if not expected_waits and code == 429 else "")
          for code in failures),
        SimpleNamespace(text="ok"),
    ]
    service = GeminiClient(sdk, "test")
    if success:
        assert service.generate("question", []) == "ok"
    else:
        with pytest.raises(ProviderError) as exc:
            service.generate("question", [])
        assert exc.value.status == failures[-1]
    assert [call.args[0] for call in wait.call_args_list] == expected_waits

def test_distinct_machine_language_does_not_borrow_machine_learning_evidence():
    class Retriever:
        parents = PARENTS

        def retrieve(self, question, *, top_k):
            parent = PARENTS["ml"]
            return [RetrievalHit({"id": "child", "text": parent["text"]}, parent,
                                 {"original_record_id": "ml"}, .25, .25)]

    gemini = Mock()
    result = GroundedAnswerGenerator(Retriever(), gemini).answer("What is machine language?")
    assert result.status == "no_qualifying_parent"
    gemini.generate.assert_not_called()

def test_dependent_probability_facet_retains_class_scores():
    question = "Which animal wins with class scores 2.0, 1.0 and 0.1, and what probability does it get?"
    first, second = QueryUnderstanding(PARENTS).plan(question)
    assert first.search.startswith("Which animal wins")
    assert second.question == "what probability does it get?"
    assert second.search == question


def test_daily_quota_per_day_with_space_fast_fails_without_retries(monkeypatch):
    wait = Mock()
    monkeypatch.setattr("app.answer_generator.sleep", wait)
    sdk = Mock()
    sdk.models.generate_content.side_effect = FakeProviderError(
        429, "Generate content requests per day limit exceeded on Free Tier."
    )
    service = GeminiClient(sdk, "gemini-test")
    with pytest.raises(ProviderError) as gen_exc:
        service.generate("question", [])
    assert gen_exc.value.status == 429 and sdk.models.generate_content.call_count == 1
    assert not wait.called

    sdk.models.generate_content.reset_mock()
    with pytest.raises(ProviderError) as intent_exc:
        service.decide_intent("What is overfitting?", ())
    assert intent_exc.value.status == 429 and sdk.models.generate_content.call_count == 1
    assert not wait.called


def test_p03_demonstrative_reference_inherits_prior_facet():
    question = "Can learning accidental peculiarities of the training sample hurt performance on new data, and what is this problem called?"
    first, second = QueryUnderstanding(PARENTS).plan(question)
    assert first.search.startswith("Can learning accidental peculiarities")
    assert second.question == "what is this problem called?"
    assert second.search == question


def test_t01_single_parent_direct_evidence_prevents_split_coverage_rejection():
    p8 = record(
        "p8",
        "Parameter. A parameter is an internal setting of a model whose value is learned automatically from the training data.\n\n"
        "Definition 1.6.1 (Hyperparameter). A hyperparameter is a setting chosen by the practitioner before training begins.",
        8,
    )
    p14 = record("p14", "Chapter Summary\n\nLearning is optimisation: choose model settings that minimise an objective.", 14)

    class Retriever:
        parents = {"p8": p8, "p14": p14}

        def retrieve(self, question, *, top_k=5):
            if "chosen before training" in question:
                return [RetrievalHit({"id": "c8", "text": p8["text"]}, p8, {"original_record_id": "p8"}, 0.2, 0.2)]
            return [RetrievalHit({"id": "c14", "text": p14["text"]}, p14, {"original_record_id": "p14"}, 0.2, 0.2)]

    gemini = Mock()

    def draft(question, evidence):
        assert [e["source_id"] for e in evidence] == ["p8"]
        eid = next(iter(evidence[0]["excerpts"]))
        return json.dumps({"status": "answered", "claims": [
            {"text": "Parameters are learned from training data; hyperparameters are chosen before training.",
             "facet_ids": [1], "evidence": [{"source_id": "p8", "excerpt_id": eid}]}
        ]})

    gemini.generate.side_effect = draft
    result = GroundedAnswerGenerator(Retriever(), gemini).answer(
        "Which settings are learned from the data and which are chosen before training?"
    )
    assert result.status == "answered"
    assert [s["page"] for s in result.sources] == [8]


def test_t06_excerpt_schema_enum_and_malformed_draft_retry(monkeypatch):
    monkeypatch.setattr("app.answer_generator.sleep", lambda _: None)
    evidence = [{
        "source_id": "overfit",
        "text": PARENTS["overfit"]["text"],
        "facets": {1: {"question": "What changes when a model memorises quirks?", "interpretation": None}},
        "excerpts": {"e-abc123": PARENTS["overfit"]["text"]},
    }]
    good = json.dumps({"status": "answered", "claims": [
        {"text": "It hurts generalization.", "facet_ids": [1],
         "evidence": [{"source_id": "overfit", "excerpt_id": "e-abc123"}]}
    ]})
    bad = json.dumps({"status": "answered", "claims": [
        {"text": "It hurts generalization.", "facet_ids": [1],
         "evidence": [{"source_id": "overfit", "excerpt_id": "e-wrong"}]}
    ]})
    sdk = Mock()
    sdk.models.generate_content.side_effect = [SimpleNamespace(text=bad), SimpleNamespace(text=good)]
    service = GeminiClient(sdk, "gemini-test")
    reply = service.generate("What changes?", evidence)
    assert reply == good and sdk.models.generate_content.call_count == 2
    schema = sdk.models.generate_content.call_args_list[0].kwargs["config"].response_json_schema
    ref_props = schema["$defs"]["ExcerptReference"]["properties"]
    assert ref_props["source_id"]["enum"] == ["overfit"]
    assert ref_props["excerpt_id"]["enum"] == ["e-abc123"]
    assert schema["$defs"]["ExcerptClaim"]["properties"]["facet_ids"]["items"]["enum"] == [1]
