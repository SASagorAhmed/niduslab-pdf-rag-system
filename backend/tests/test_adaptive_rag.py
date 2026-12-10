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
    assert "enum" not in ref_props["source_id"] and "enum" not in ref_props["excerpt_id"]


def test_page_reference_resolves_graph_on_page_39_and_table_on_page_18():
    from app.answer_generator import page_witnesses

    segments = {
        "seg-f39": {"id": "seg-f39", "original_record_id": "rec-f39", "pdf_page": 39, "citation_type": "figure", "label": "Figure 8.2.1"},
        "seg-t39": {"id": "seg-t39", "original_record_id": "rec-t39", "pdf_page": 39, "citation_type": "text", "label": ""},
        "seg-tb18": {"id": "seg-tb18", "original_record_id": "rec-tb18", "pdf_page": 18, "citation_type": "table", "label": "Table 3.5.1"},
        "seg-tx18": {"id": "seg-tx18", "original_record_id": "rec-tx18", "pdf_page": 18, "citation_type": "text", "label": ""},
    }
    retriever = SimpleNamespace(segments=segments)
    fig_hits = page_witnesses("Explain the graph on page 39.", retriever)
    assert [w["source"]["label"] for w in fig_hits] == ["Figure 8.2.1"]
    tbl_hits = page_witnesses("Explain the table on page 18.", retriever)
    assert [w["source"]["label"] for w in tbl_hits] == ["Table 3.5.1"]
    all_hits = page_witnesses("What is covered on PDF page 18?", retriever)
    assert {w["source"]["original_record_id"] for w in all_hits} == {"rec-tb18", "rec-tx18"}
    assert page_witnesses("Explain page 99.", retriever) == ()


def test_search_variants_normalize_book_spelling_and_wrappers():
    parents = {
        "p1": {"text": "3.5 Regularisation\n2.3 Optimisation\n6.1 k-Nearest Neighbours\nGeneralisation matters.\nDefinition 1.1.1 (Machine learning)."},
    }
    qu = QueryUnderstanding(parents)
    assert "regularisation" in " ".join(qu.search_variants("Explain regularization and optimization.")).lower()
    assert "neighbours" in " ".join(qu.search_variants("How do k-nearest neighbors work?")).lower()
    assert "Bagging versus boosting" in qu.search_variants("How does the book explain Bagging versus boosting?")
    assert qu.conflicting_topic("What is machine language?")


def test_valid_excerpt_draft_rejects_mismatched_facets_and_empty_answered_claims():
    from app.answer_generator import valid_excerpt_draft

    evidence = [{
        "source_id": "s1",
        "facets": {1: {"question": "Q1", "interpretation": None}},
        "excerpts": {"e1": "Some supported textbook excerpt."},
    }]
    empty_answered = json.dumps({"status": "answered", "claims": []})
    bad_facet = json.dumps({"status": "answered", "claims": [
        {"text": "Claim", "facet_ids": [2], "evidence": [{"source_id": "s1", "excerpt_id": "e1"}]}
    ]})
    good = json.dumps({"status": "answered", "claims": [
        {"text": "Claim", "facet_ids": [1], "evidence": [{"source_id": "s1", "excerpt_id": "e1"}]}
    ]})
    assert not valid_excerpt_draft(empty_answered, evidence)
    assert not valid_excerpt_draft(bad_facet, evidence)
    assert valid_excerpt_draft(good, evidence)


def test_synthesis_claim_across_two_facets_verifies_without_weakening_coverage():
    from app.answer_generator import resolve_excerpt_reply
    from app.evidence_excerpts import Excerpt

    ex1 = Excerpt("e1", "p1", 35, 0, 40, "Bagging trains learners in parallel.")
    ex2 = Excerpt("e2", "p2", 35, 0, 40, "Boosting trains learners sequentially.")
    excerpts = {"e1": ex1, "e2": ex2}
    coverage = ({"p1"}, {"p2"})
    # Claim 1 covers facet 1, Claim 2 covers facet 2, Claim 3 synthesizes [1, 2] citing verified p1
    ok_raw = json.dumps({"status": "answered", "claims": [
        {"text": "Bagging trains in parallel.", "facet_ids": [1], "evidence": [{"source_id": "p1", "excerpt_id": "e1"}]},
        {"text": "Boosting trains sequentially.", "facet_ids": [2], "evidence": [{"source_id": "p2", "excerpt_id": "e2"}]},
        {"text": "Bagging and boosting differ in training order.", "facet_ids": [1, 2], "evidence": [{"source_id": "p1", "excerpt_id": "e1"}]},
    ]})
    resolved = json.loads(resolve_excerpt_reply(ok_raw, excerpts, coverage))
    assert resolved["status"] == "answered" and len(resolved["claims"]) == 3

    # Without Claim 2 covering facet 2 from coverage[1], synthesis claim alone CANNOT satisfy facet 2!
    missing_f2 = json.dumps({"status": "answered", "claims": [
        {"text": "Bagging and boosting differ.", "facet_ids": [1, 2], "evidence": [{"source_id": "p1", "excerpt_id": "e1"}]},
    ]})
    resolved_missing = json.loads(resolve_excerpt_reply(missing_f2, excerpts, coverage))
    assert resolved_missing["status"] == "insufficient"


def test_bounded_verification_recovery_recovers_once_and_never_approves_unverified():
    parent = {
        "id": "rec-recov", "pdf_page": 35, "printed_page_label": "31",
        "section": "7.2 Ensemble Methods", "citation_type": "text", "label": "",
        "text": "Bagging trains learners independently and in parallel, while boosting trains learners sequentially.",
    }
    seg = {
        "id": "seg-recov", "original_record_id": "rec-recov", "pdf_page": 35,
        "printed_page_label": "31", "section": "7.2 Ensemble Methods",
        "citation_type": "text", "label": "", "text": parent["text"],
    }
    hit = SimpleNamespace(segment=seg, source=seg, cosine_distance=0.15, rank_score=0.85)
    retriever = SimpleNamespace(
        parents={"rec-recov": parent},
        segments={"seg-recov": seg},
        retrieve=lambda *args, **kwargs: [hit],
    )

    class RecoveringGemini:
        supports_correction = True

        def __init__(self, fail_twice=False):
            self.calls = []
            self.fail_twice = fail_twice

        def generate(self, question, evidence, **kwargs):
            self.calls.append(kwargs.get("correction_feedback"))
            eid = next(iter(evidence[0]["excerpts"]))
            if len(self.calls) == 1 or self.fail_twice:
                return json.dumps({"status": "answered", "claims": [
                    {"text": "Bagging trains 99 learners independently.",
                     "facet_ids": [1], "evidence": [{"source_id": "rec-recov", "excerpt_id": eid}]}
                ]})
            return json.dumps({"status": "answered", "claims": [
                {"text": "Bagging trains learners independently and in parallel, while boosting trains sequentially.",
                 "facet_ids": [1], "evidence": [{"source_id": "rec-recov", "excerpt_id": eid}]}
            ]})

    ok_gemini = RecoveringGemini(fail_twice=False)
    recovered = GroundedAnswerGenerator(retriever, ok_gemini).answer("Explain bagging and boosting.")
    assert recovered.status == "answered" and len(ok_gemini.calls) == 2
    assert ok_gemini.calls[0] is None and "number" in (ok_gemini.calls[1] or "").lower()

    bad_gemini = RecoveringGemini(fail_twice=True)
    still_blocked = GroundedAnswerGenerator(retriever, bad_gemini).answer("Explain bagging and boosting.")
    assert still_blocked.status == "unsupported_number" and not still_blocked.sources and len(bad_gemini.calls) == 2


def test_multi_section_overfitting_and_regularisation_preserves_both_facets():
    p16 = {
        "id": "p16", "pdf_page": 16, "printed_page_label": "12",
        "section": "3.3 Flexibility, Underfitting and Overfitting", "citation_type": "text", "label": "",
        "text": "Definition 3.3.1 (Overfitting). Overfitting happens when a model learns noise and quirks of its training sample and performs worse on new data.",
    }
    p17 = {
        "id": "p17", "pdf_page": 17, "printed_page_label": "13",
        "section": "3.5 Regularisation", "citation_type": "text", "label": "",
        "text": "Definition 3.5.1 (Regularisation). Regularisation discourages unnecessary complexity by adding a penalty for large weights.",
    }
    segs = {
        "s16": {"id": "s16", "original_record_id": "p16", "pdf_page": 16, "printed_page_label": "12",
                "section": p16["section"], "citation_type": "text", "label": "", "text": p16["text"]},
        "s17": {"id": "s17", "original_record_id": "p17", "pdf_page": 17, "printed_page_label": "13",
                "section": p17["section"], "citation_type": "text", "label": "", "text": p17["text"]},
    }
    parents = {"p16": p16, "p17": p17}

    def retrieve(query, top_k=5, strategy="hybrid"):
        if "regularis" in query.lower():
            return [SimpleNamespace(segment=segs["s17"], source=segs["s17"], cosine_distance=0.12, rank_score=0.88)]
        return [SimpleNamespace(segment=segs["s16"], source=segs["s16"], cosine_distance=0.12, rank_score=0.88)]

    retriever = SimpleNamespace(parents=parents, segments=segs, retrieve=retrieve)
    gen = GroundedAnswerGenerator(retriever, None)
    plan, failure = gen.evidence_plan("What is overfitting and how does regularisation help prevent it?", None)
    assert failure is None and len(plan) == 2
    pages = {parents[w["source"]["original_record_id"]]["pdf_page"] for _, ws in plan for w in ws}
    assert pages == {16, 17}


def test_named_table_false_insufficient_recovers_while_unlabelled_stays_blocked():
    from app.answer_generator import _should_recover_named_visual

    t551 = {
        "id": "rec-t551", "pdf_page": 28, "printed_page_label": "24",
        "section": "5.5 Diagnosing Problems", "content_type": "table",
        "citation_type": "table", "label": "Table 5.5.1",
        "text": "Table 5.5.1\n5.5 Diagnosing Problems\nReading training and validation errors.\n"
                "Training error | Validation error | Diagnosis | Remedies\n"
                "High | High | Underfitting (high bias) | richer features, more flexible model, less regularisation, longer training",
        "source": {
            "caption": "Reading training and validation errors.",
            "headers": ["Training error", "Validation error", "Diagnosis", "Remedies"],
            "rows": [["High", "High", "Underfitting (high bias)", "richer features, more flexible model, less regularisation, longer training"]],
        },
    }
    f821 = {
        "id": "rec-f821", "pdf_page": 39, "printed_page_label": "35",
        "section": "8.2 Activation Functions", "content_type": "figure",
        "citation_type": "figure", "label": "Figure 8.2.1",
        "text": "Figure 8.2.1\nReLU outputs zero for negative inputs, whereas Leaky ReLU maintains a small negative-side slope.",
        "source": {"caption": "ReLU and Leaky ReLU."},
    }
    assert _should_recover_named_visual("What are some remedies for underfitting listed in Table 5.5.1?", {"rec-t551": t551}) is True
    assert _should_recover_named_visual("What is the exact negative-side numerical slope of Leaky ReLU in Figure 8.2.1?", {"rec-f821": f821}) is False

    seg = {
        "id": "seg-t551", "original_record_id": "rec-t551", "pdf_page": 28, "printed_page_label": "24",
        "section": t551["section"], "content_type": "table", "citation_type": "table",
        "label": "Table 5.5.1", "text": t551["text"],
    }
    retriever = SimpleNamespace(
        parents={"rec-t551": t551},
        segments={"seg-t551": seg},
        retrieve=lambda query, top_k=5, strategy="hybrid": [
            SimpleNamespace(segment=seg, source=seg, cosine_distance=0.1, rank_score=0.9)
        ],
    )

    class FlakyTableGemini:
        supports_correction = True

        def __init__(self):
            self.feedbacks = []

        def generate(self, question, evidence, **options):
            self.feedbacks.append(options.get("correction_feedback"))
            if len(self.feedbacks) == 1:
                return json.dumps({"status": "insufficient", "claims": []})
            excerpts = evidence[0]["excerpts"]
            row_eid = next(eid for eid, text in excerpts.items() if "richer features" in text)
            return json.dumps({"status": "answered", "claims": [
                {"text": "Table 5.5.1 lists richer features, more flexible model, less regularisation, and longer training.",
                 "facet_ids": [1], "evidence": [{"source_id": "rec-t551", "excerpt_id": row_eid}]}
            ]})

    gemini = FlakyTableGemini()
    result = GroundedAnswerGenerator(retriever, gemini).answer(
        "What are some remedies for underfitting listed in Table 5.5.1?", expand_search=True
    )
    assert result.status == "answered"
    assert len(gemini.feedbacks) == 2
    assert gemini.feedbacks[0] is None and "Table or Figure" in (gemini.feedbacks[1] or "")
    assert result.sources[0]["label"] == "Table 5.5.1"
