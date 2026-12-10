"""Regression tests for natural Gemini suggested questions and same+extra chunk follow-up context."""

from contextlib import contextmanager
import json
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.answer_generator import (
    AnswerResult,
    GroundedAnswerGenerator,
    extract_verified_suggestions,
    source_citation,
)
from app.book_followups import book_followups
from app.chat_intent import ChatIntent
from app.conversation_context import ContextTurn
from app.main import verified_references
from ui_api import create_ui_app, prior_parent_ids_for


PARENTS = {
    "p-bagging-text": {
        "id": "p-bagging-text",
        "pdf_page": 35,
        "printed_page_label": "31",
        "section": "7.2 Ensemble Methods",
        "content_type": "text",
        "citation_type": "text",
        "label": "",
        "text": "Bagging trains each base learner on its own bootstrap sample and averages their predictions to reduce variance.",
    },
    "p-bagging-table": {
        "id": "p-bagging-table",
        "pdf_page": 35,
        "printed_page_label": "31",
        "section": "7.2 Ensemble Methods",
        "content_type": "table",
        "citation_type": "table",
        "label": "Table 7.2.1",
        "text": "Table 7.2.1\n7.2 Ensemble Methods\nBagging versus boosting.\nMainly reduces | variance | bias",
        "source": {"caption": "Bagging versus boosting.", "headers": ["", "Bagging", "Boosting"], "rows": [["Mainly reduces", "variance", "bias"]]},
    },
    "p-gradient-formula": {
        "id": "p-gradient-formula",
        "pdf_page": 13,
        "printed_page_label": "9",
        "section": "2.3 Optimisation",
        "content_type": "formula",
        "citation_type": "formula",
        "label": "",
        "text": "2.3.1\n2.3 Optimisation\nnew weights = old weights − learning rate × gradient",
        "source": {"formula": "new weights = old weights − learning rate × gradient"},
    },
    "p-learning-rate-text": {
        "id": "p-learning-rate-text",
        "pdf_page": 13,
        "printed_page_label": "9",
        "section": "2.3 Optimisation",
        "content_type": "text",
        "citation_type": "text",
        "label": "",
        "text": "The learning rate is the hyperparameter that sets the size of each gradient-descent step.",
    },
    "p-relu-figure": {
        "id": "p-relu-figure",
        "pdf_page": 39,
        "printed_page_label": "35",
        "section": "8.2 Activation Functions",
        "content_type": "figure",
        "citation_type": "figure",
        "label": "Figure 8.2.1",
        "text": "Figure 8.2.1\n8.2 Activation Functions\nCommon activation functions.\nReLU is flat at zero for negative z, while the dashed Leaky ReLU retains a shallow slope there.",
        "source": {"caption": "Common activation functions."},
    },
}


def _segment(pid):
    p = PARENTS[pid]
    return {
        "id": f"seg-{pid}",
        "original_record_id": pid,
        "pdf_page": p["pdf_page"],
        "printed_page_label": p["printed_page_label"],
        "section": p["section"],
        "content_type": p["content_type"],
        "citation_type": p["citation_type"],
        "label": p["label"],
        "text": p["text"],
    }


def test_natural_gemini_suggested_questions_validated_and_mapped():
    actual_sources = {"p-bagging-text": source_citation("p-bagging-text", PARENTS["p-bagging-text"])}
    raw = json.dumps({
        "status": "answered",
        "claims": [],
        "suggested_questions": [
            {"question": "Why does averaging bootstrap learners reduce variance?", "source_id": "p-bagging-text"},
            {"question": "How does bagging differ from boosting?", "source_id": "p-bagging-text"},
            {"question": "Tell me more?", "source_id": "p-bagging-text"},  # generic -> dropped
            {"question": "What is Bagging?", "source_id": "p-bagging-text"},  # repeats current -> dropped
            {"question": "What is the weather in Tokyo?", "source_id": "p-fake-id"},  # invalid source_id -> dropped
        ],
    })
    verified = extract_verified_suggestions(raw, "What is Bagging?", actual_sources)
    assert [v["question"] for v in verified] == [
        "Why does averaging bootstrap learners reduce variance?",
        "How does bagging differ from boosting?",
    ]
    assert all(v["source_id"] == "p-bagging-text" for v in verified)

    result = AnswerResult(
        "Bagging trains learners on bootstrap samples.",
        [actual_sources["p-bagging-text"]],
        "answered",
        True,
        verified_quotes=({"source_id": "p-bagging-text", "quote": PARENTS["p-bagging-text"]["text"]},),
        suggested_questions=verified,
    )
    projected = [SimpleNamespace(section="7.2 Ensemble Methods", page=35, type="text", label="")]
    refs = verified_references(result, PARENTS)
    followups = book_followups("What is Bagging?", result, refs, PARENTS, projected)
    assert followups["suggested_questions"] == [
        {"question": "Why does averaging bootstrap learners reduce variance?", "source_index": 0},
        {"question": "How does bagging differ from boosting?", "source_index": 0},
    ]


def test_fallback_suggestions_preserved_when_gemini_suggestions_absent_or_invalid():
    parent = {
        "id": "p-def",
        "pdf_page": 17,
        "printed_page_label": "13",
        "section": "3.5 Regularisation",
        "content_type": "text",
        "citation_type": "text",
        "label": "",
        "text": "Definition 3.5.1 (Regularisation). Regularisation discourages complexity.\n\nLasso regression. Lasso adds an absolute penalty.",
    }
    parents = {"p-def": parent}
    cit = source_citation("p-def", parent)
    # Deterministic / calculator result has empty suggested_questions -> falls back safely
    result = AnswerResult(
        "Regularisation discourages complexity, and Lasso regression adds an absolute penalty.",
        [cit],
        "answered",
        False,
        verified_quotes=({"source_id": "p-def", "quote": "Definition 3.5.1 (Regularisation). Regularisation discourages complexity."},),
        suggested_questions=(),
    )
    projected = [SimpleNamespace(section="3.5 Regularisation", page=17, type="text", label="")]
    refs = verified_references(result, parents)
    followups = book_followups("Explain regularisation.", result, refs, parents, projected)
    assert any("Lasso regression" in item["question"] for item in followups["suggested_questions"])


def test_prior_parent_resolution_covers_text_formula_table_and_figure():
    text_turn = ContextTurn(
        "What is Bagging?",
        sources=({"section": "7.2 Ensemble Methods", "page": 35, "type": "text", "label": ""},),
        assistant="Bagging uses bootstrap samples.",
    )
    formula_turn = ContextTurn(
        "Gradient descent formula?",
        sources=({"section": "2.3 Optimisation", "page": 13, "type": "formula", "label": ""},),
        assistant="new weights = old weights - learning rate * gradient",
    )
    visual_turn = ContextTurn(
        "Explain Figure 8.2.1 and Table 7.2.1.",
        sources=(
            {"section": "8.2 Activation Functions", "page": 39, "type": "figure", "label": "Figure 8.2.1"},
            {"section": "7.2 Ensemble Methods", "page": 35, "type": "table", "label": "Table 7.2.1"},
        ),
        assistant="Activation functions and ensemble table.",
    )
    assert prior_parent_ids_for(text_turn, PARENTS) == ("p-bagging-text",)
    assert prior_parent_ids_for(formula_turn, PARENTS) == ("p-gradient-formula",)
    assert set(prior_parent_ids_for(visual_turn, PARENTS)) == {"p-relu-figure", "p-bagging-table"}


def test_same_plus_extra_chunk_merging_deduplicates_and_verifies_citations():
    segs = {pid: _segment(pid) for pid in PARENTS}

    def retrieve(query, top_k=5, strategy="hybrid"):
        # Fresh retrieval returns the learning-rate text parent ("extra chunk")
        s = segs["p-learning-rate-text"]
        return [SimpleNamespace(segment=s, source=s, cosine_distance=0.14, rank_score=0.86)]

    seen_evidence = []

    class FakeGemini:
        def generate(self, question, evidence, **kwargs):
            seen_evidence.append(evidence)
            by_id = {e["source_id"]: e for e in evidence}
            assert "p-learning-rate-text" in by_id and "p-gradient-formula" in by_id
            lr_eid = next(iter(by_id["p-learning-rate-text"]["excerpts"]))
            fm_eid = next(iter(by_id["p-gradient-formula"]["excerpts"]))
            return json.dumps({
                "status": "answered",
                "claims": [
                    {
                        "text": "The learning rate sets the step size in the gradient descent update equation.",
                        "facet_ids": [1],
                        "evidence": [
                            {"source_id": "p-learning-rate-text", "excerpt_id": lr_eid},
                            {"source_id": "p-gradient-formula", "excerpt_id": fm_eid},
                        ],
                    }
                ],
                "suggested_questions": [
                    {"question": "What happens when the learning rate is too large?", "source_id": "p-learning-rate-text"}
                ],
            })

    retriever = SimpleNamespace(parents=PARENTS, segments=segs, retrieve=retrieve)
    gen = GroundedAnswerGenerator(retriever, FakeGemini())
    # Pass duplicate prior IDs + already-retrieved ID to verify deduplication
    result = gen.answer(
        "How does the learning rate affect the update?",
        prior_parent_ids=("p-learning-rate-text", "p-gradient-formula", "p-gradient-formula"),
    )
    assert result.status == "answered"
    assert len(seen_evidence[0]) == 2
    assert {s["source_id"] for s in result.sources} == {"p-learning-rate-text", "p-gradient-formula"}
    assert len(result.suggested_questions) == 1


def test_prior_parents_never_bypass_evidence_gate_on_unsupported_followup(monkeypatch):
    segs = {pid: _segment(pid) for pid in PARENTS}
    retriever = SimpleNamespace(parents=PARENTS, segments=segs, retrieve=lambda *a, **k: [])
    gemini = Mock()
    gen = GroundedAnswerGenerator(retriever, gemini)
    monkeypatch.setattr(
        "app.answer_generator.evaluate_evidence",
        lambda *a, **k: SimpleNamespace(accepted=False, reason="no_qualifying_parent", support=()),
    )
    result = gen.answer(
        "What is the capital of Japan?",
        prior_parent_ids=("p-bagging-text",),
    )
    assert result.status == "no_qualifying_parent" and result.sources == []
    gemini.generate.assert_not_called()


def test_ui_api_passes_prior_parents_only_on_related_followup_and_isolates_unrelated_topic():
    generator = Mock()
    generator.retriever = SimpleNamespace(
        parents=PARENTS,
        embedder=SimpleNamespace(input_lengths=lambda texts: [len(t.split()) for t in texts]),
    )
    # Turn 2: related follow-up (context_turn = 1)
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="BOOK_RELATED",
        book_query="Why does bagging reduce variance?",
        context_turn=1,
    )
    cit_text = source_citation("p-bagging-text", PARENTS["p-bagging-text"])
    cit_tbl = source_citation("p-bagging-table", PARENTS["p-bagging-table"])
    generator.answer.return_value = AnswerResult(
        "Bagging averages bootstrap learners and mainly reduces variance.",
        [cit_text, cit_tbl],
        "answered",
        True,
        verified_quotes=(
            {"source_id": "p-bagging-text", "quote": PARENTS["p-bagging-text"]["text"]},
            {"source_id": "p-bagging-table", "quote": "Mainly reduces | variance | bias"},
        ),
        suggested_questions=(
            {"question": "How does boosting differ from bagging?", "source_id": "p-bagging-table"},
        ),
    )

    from app.query_understanding import QueryUnderstanding

    generator.query_understanding = QueryUnderstanding(PARENTS)
    app = create_ui_app()
    app.state.generator = generator
    client = TestClient(app)
    prior_context = [{
        "question": "What is Bagging?",
        "answer": "Bagging trains each base learner on its own bootstrap sample.",
        "sources": [{"section": "7.2 Ensemble Methods", "page": 35, "type": "text", "label": ""}],
    }]
    res_related = client.post("/ui/ask", json={"question": "Why does it reduce variance?", "context": prior_context})
    assert res_related.status_code == 200
    body = res_related.json()
    assert generator.answer.call_args.kwargs.get("prior_parent_ids") == ("p-bagging-text",)
    assert body["suggested_questions"] == [
        {"question": "How does boosting differ from bagging?", "source_index": 1}
    ]

    # Unrelated follow-up ("What is the capital of Japan?") has context_turn=None -> NO prior_parent_ids!
    generator.answer.reset_mock()
    generator.gemini.decide_intent.return_value = ChatIntent(
        route="BOOK_RELATED",
        book_query="What is the capital of Japan?",
        context_turn=None,
    )
    generator.answer.return_value = AnswerResult("", [], "no_qualifying_parent", False)
    res_unrelated = client.post("/ui/ask", json={"question": "What is the capital of Japan?", "context": prior_context})
    assert res_unrelated.status_code == 200
    assert res_unrelated.json()["insufficient"] is True
    assert res_unrelated.json()["sources"] == []
    assert "prior_parent_ids" not in generator.answer.call_args.kwargs
