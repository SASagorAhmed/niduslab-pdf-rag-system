import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.answer_generator import GroundedAnswerGenerator, UNKNOWN, calculated_answer
from app.calculator import (
    CALCULATION_SOURCES,
    GRADIENT_ID,
    HOUSE_ID,
    METRICS_ID,
    ROC_ID,
    calculate,
    calculation_intent,
)
from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import read_jsonl


@pytest.fixture(scope="module")
def parents():
    needed = {source_id for source_id, _ in CALCULATION_SOURCES.values()}
    return {r["id"]: r for r in read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
            if r["id"] in needed}


@pytest.mark.parametrize(("intent", "question", "value", "page", "printed", "kind", "label"), [
    ("house_price", "House-price model: 70 m², 5 years old. Price?", "179.5", 16, "12", "formula", ""),
    ("roc_auc_difference", "By how much does the AUC for the orange ROC trace exceed that of the blue trace in the figure?",
     "0.09", 27, "23", "figure", "Figure 5.3.1"),
])
def test_required_benchmark_calculations(parents, intent, question, value, page, printed, kind, label):
    assert calculation_intent(question) == intent
    result = calculated_answer(intent, question, parents)
    assert result.status == "answered" and not result.gemini_called
    assert result.calculation["value"] == value
    assert result.calculation["formula"] and result.calculation["substitution"] and result.calculation["steps"]
    assert result.answer == calculate(intent, question, parents).render()
    assert result.answer.splitlines()[-1].startswith(f"Result: {value} ")
    if page == 16:
        assert result.calculation["dollars"] == "179500"
        assert "$179,500" in result.answer
    citation, = result.sources
    assert (citation["page"], citation["printed_page_label"], citation["type"], citation["label"]) == (
        page, printed, kind, label
    )
    for quote in result.verified_quotes:
        assert quote["quote"] in parents[citation["source_id"]]["text"]


@pytest.mark.parametrize(("question", "status"), [
    ("Predict the house price for 70 m².", "calculation_missing_input"),
    ("Predict house price for a house 5 years old.", "calculation_missing_input"),
    ("Predict house price for 70 m2, age 5.", "calculation_missing_input"),
    ("Predict house price for -70 m² and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 70 m² and −5 years.", "calculation_invalid_input"),
    ("Predict house price for NaN m² and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 1e3 m² and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 1270000 m² and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 70 square feet and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 70 m² and 60 months.", "calculation_invalid_input"),
    ("Predict house price for 70 m and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 70 m² or 75 m² and 5 years.", "calculation_invalid_input"),
    ("Predict house price for 70 m² and 5 years with an intercept of 99.", "calculation_invalid_input"),
    ("Predict house price for 70 m² and 5 years, then double it.", "calculation_unsupported"),
    ("Compute 2 + 2.", "calculation_unsupported"),
    ("Compute relative percentage difference in AUC.", "calculation_unsupported"),
    ("Find the ROC AUC difference using 0.99 and 0.8.", "calculation_invalid_input"),
    ("By how much does k-NN AUC exceed?", "calculation_missing_input"),
])
def test_unsafe_or_incomplete_inputs_fail_closed(parents, question, status):
    result = calculated_answer(calculation_intent(question), question, parents)
    assert result.status == status and result.sources == []
    assert result.calculation is None and not result.gemini_called


@pytest.mark.parametrize(("intent", "question", "identifier", "change"), [
    ("house_price", "Predict house price for 70 m² and 5 years.", HOUSE_ID, {"pdf_page": 17}),
    ("house_price", "Predict house price for 70 m² and 5 years.", HOUSE_ID, {"source": {"formula": "0"}}),
    ("roc_auc_difference", "Find the ROC AUC difference.", ROC_ID, {"text": "AUC values of 0.95 and 0.86."}),
])
def test_verified_source_is_required(parents, intent, question, identifier, change):
    for allowed in ({}, {identifier: {**parents[identifier], **change}}):
        result = calculated_answer(intent, question, allowed)
        assert result.status == "calculation_source_unverified"
        assert result.answer == UNKNOWN and not result.sources


def test_decimal_precision_and_direction(parents):
    price = calculate("house_price", "Predict house price for 0.000001 m² and 0 years.", parents)
    assert price.value == Decimal("40.0000021") and price.dollars == Decimal("40000.0021")
    assert "$40,000.0021" in price.render()
    difference = calculate("roc_auc_difference", "Logistic regression AUC minus k-NN AUC?", parents)
    assert difference.value == Decimal("-0.09")


@pytest.mark.parametrize("question", [
    "What does the gradient-descent equation subtract from the old weights?",
    "Which open-source Python package version did the book use to fit the house-price model?",
    "What is the fifth house price in the toy housing table?",
    "What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1?",
    "What is the difference between bias and variance?",
    "What is the difference between L1 and L2 regularization?",
    "What is the difference between supervised and unsupervised learning?",
    "What is the difference between bagging and boosting?",
    "What is the difference between CNN and RNN?",
    "What is the difference between k = 1 and k = 15 in Figure 6.1.1?",
    "What is the difference between degree 1 and degree 12 in Figure 3.3.1?",
    "In Figure 5.3.1, which classifier has the higher AUC?",
    "What is recall?",
    "Why can accuracy be misleading on imbalanced data?",
    "What is the role of the learning rate in gradient descent?",
])
def test_fact_and_formula_explanation_questions_are_not_calculation_intents(question):
    assert calculation_intent(question) is None


@pytest.mark.parametrize(("intent", "question", "value", "page", "printed", "kind", "label", "extra"), [
    ("classification_metric",
     "A fraud detector correctly identifies 80 out of 100 fraudulent transactions. Calculate recall.",
     "0.8", 26, "22", "table", "Table 5.3.2", "(80%)"),
    ("classification_metric",
     "TP = 80, FP = 40. Calculate precision.",
     "0.6667", 26, "22", "table", "Table 5.3.2", "(66.67%)"),
    ("classification_metric",
     "TP = 80, TN = 9860, FP = 40, FN = 20. Calculate accuracy.",
     "0.994", 26, "22", "table", "Table 5.3.2", "(99.4%)"),
    ("classification_metric",
     "TN = 90, FP = 10. Calculate specificity.",
     "0.9", 26, "22", "table", "Table 5.3.2", "(90%)"),
    ("classification_metric",
     "Precision is 0.8 and recall is 0.8. Calculate F1 score.",
     "0.8", 26, "22", "table", "Table 5.3.2", "(80%)"),
    ("gradient_update",
     "In gradient descent, the old weight is 2, learning rate is 0.2 and gradient is 3. Calculate the new weight.",
     "1.4", 13, "9", "formula", "", ""),
    ("linear_model",
     "Calculate predicted value for intercept = 10, weight = 2.5, feature = 4.",
     "20", 15, "11", "formula", "", ""),
    ("sigmoid",
     "Calculate sigmoid(0).",
     "0.5", 20, "16", "formula", "", ""),
    ("odds_log_odds",
     "Calculate odds for probability = 0.75.",
     "3", 20, "16", "formula", "", ""),
    ("rmse",
     "Calculate RMSE when MSE = 25.",
     "5", 18, "14", "formula", "", ""),
])
def test_all_verified_textbook_formulas(parents, intent, question, value, page, printed, kind, label, extra):
    assert calculation_intent(question) == intent
    result = calculated_answer(intent, question, parents)
    assert result.status == "answered" and not result.gemini_called
    assert result.calculation["value"] == value
    if extra:
        assert extra in result.answer
    citation, = result.sources
    assert (citation["page"], citation["printed_page_label"], citation["type"], citation["label"]) == (
        page, printed, kind, label
    )
    for quote in result.verified_quotes:
        assert quote["quote"] in parents[citation["source_id"]]["text"].splitlines()


@pytest.mark.parametrize(("question", "status"), [
    ("A fraud detector identifies 120 out of 100 fraudulent transactions. Calculate recall.", "calculation_invalid_input"),
    ("A fraud detector identifies 0 out of 0 fraudulent transactions. Calculate recall.", "calculation_invalid_input"),
    ("In gradient descent, old weight is 2, learning rate is -0.2 and gradient is 3. Calculate the new weight.", "calculation_invalid_input"),
    ("In gradient descent, old weight is 2 and learning rate is 0.2. Calculate the new weight.", "calculation_missing_input"),
    ("Calculate odds for probability = 1.", "calculation_invalid_input"),
    ("Calculate RMSE when MSE = -4.", "calculation_invalid_input"),
])
def test_new_textbook_calculators_fail_closed_on_invalid_inputs(parents, question, status):
    intent = calculation_intent(question)
    assert intent is not None and intent != "unsupported"
    result = calculated_answer(intent, question, parents)
    assert result.status == status and result.sources == []
    assert result.calculation is None and not result.gemini_called


@pytest.mark.parametrize("question", [
    "What is the difference between 10 and 4?",
    "Find the difference between 0.95 and 0.86.",
    "What is the difference between $268,000 and $200,000?",
    "What is the difference between 20% and 15%?",
    "What is the numerical difference between training loss and validation loss?",
    "What is the percentage difference between Ridge and Lasso?",
    "What is the difference in price between house 1 and house 5 in Table 1.2.1?",
])
def test_numeric_difference_requests_remain_unsupported_calculations(parents, question):
    assert calculation_intent(question) == "unsupported"
    result = calculated_answer("unsupported", question, parents)
    assert result.status == "calculation_unsupported" and result.sources == []
    assert result.calculation is None and not result.gemini_called


def test_roc_auc_difference_question_still_routes_to_calculator(parents):
    question = "What is the difference between k-NN and logistic regression AUC in Figure 5.3.1?"
    assert calculation_intent(question) == "roc_auc_difference"
    result = calculated_answer("roc_auc_difference", question, parents)
    assert result.status == "answered" and not result.gemini_called
    assert result.calculation["value"] == "0.09"


def test_figure_8_2_1_comparison_routes_through_rag_and_verifies_citation(monkeypatch):
    records = read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
    fig_record = next(r for r in records if r.get("label") == "Figure 8.2.1")
    parent_id = fig_record["id"]
    parents_map = {parent_id: fig_record}
    segment = {
        "id": f"seg-{parent_id}",
        "original_record_id": parent_id,
        "text": fig_record["text"],
        "label": "Figure 8.2.1",
        "content_type": "figure",
        "pdf_page": fig_record["pdf_page"],
        "printed_page_label": fig_record["printed_page_label"],
        "section": fig_record["section"],
        "citation_type": fig_record["citation_type"],
    }
    hit = SimpleNamespace(segment=segment, source=segment, cosine_distance=0.12, rank_score=0.92)

    class FakeGemini:
        def __init__(self):
            self.called_with = None

        def generate(self, question, evidence, **kwargs):
            self.called_with = (question, evidence)
            excerpts = evidence[0]["excerpts"]
            matching_id = next(eid for eid, text in excerpts.items() if "Leaky ReLU" in text and "flat at zero" in text)
            return json.dumps({
                "status": "answered",
                "claims": [{
                    "text": "ReLU is flat at zero for negative inputs, while Leaky ReLU retains a shallow slope on the negative side.",
                    "evidence": [{"source_id": parent_id, "excerpt_id": matching_id}],
                    "facet_ids": [1],
                }],
            })

    retriever = SimpleNamespace(
        retrieve=lambda *args, **kwargs: [hit],
        parents=parents_map,
        segments={segment["id"]: segment},
    )
    gemini = FakeGemini()
    generator = GroundedAnswerGenerator(retriever, gemini)
    monkeypatch.setattr("app.answer_generator.evaluate_evidence",
                        lambda *args, **kwargs: SimpleNamespace(
                            accepted=True,
                            reason="accepted",
                            support=({"source": segment, "segment_id": segment["id"]},),
                        ))

    question = "What is the difference between ReLU and Leaky ReLU shown in Figure 8.2.1?"
    result = generator.answer(question)
    assert gemini.called_with is not None
    assert result.status == "answered" and result.gemini_called
    assert result.calculation is None
    assert len(result.sources) == 1
    assert result.sources[0]["label"] == "Figure 8.2.1"
    assert result.sources[0]["page"] == 39
    assert result.sources[0]["type"] == "figure"
    assert result.verified_quotes
    assert result.verified_quotes[0]["quote"] in " ".join(fig_record["text"].split())


def test_evidence_gate_is_not_bypassed(monkeypatch, parents):
    retriever = SimpleNamespace(retrieve=lambda *args, **kwargs: [], parents=parents)
    generator = GroundedAnswerGenerator(retriever, None)
    monkeypatch.setattr("app.answer_generator.evaluate_evidence",
                        lambda *args, **kwargs: SimpleNamespace(accepted=False, reason="no_evidence"))
    result = generator.answer("Predict house price for 70 m² and 5 years.")
    assert result.status == "no_evidence" and result.answer == UNKNOWN and not result.sources
