from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.answer_generator import GroundedAnswerGenerator, UNKNOWN, calculated_answer
from app.calculator import HOUSE_ID, ROC_ID, calculate, calculation_intent
from app.config import ACTIVE_CHUNKED_DIR
from app.embeddings import read_jsonl


@pytest.fixture(scope="module")
def parents():
    return {r["id"]: r for r in read_jsonl(ACTIVE_CHUNKED_DIR / "records.jsonl")
            if r["id"] in {HOUSE_ID, ROC_ID}}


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
])
def test_fact_and_formula_explanation_questions_are_not_calculation_intents(question):
    assert calculation_intent(question) is None


def test_evidence_gate_is_not_bypassed(monkeypatch, parents):
    retriever = SimpleNamespace(retrieve=lambda *args, **kwargs: [], parents=parents)
    generator = GroundedAnswerGenerator(retriever, None)
    monkeypatch.setattr("app.answer_generator.evaluate_evidence",
                        lambda *args, **kwargs: SimpleNamespace(accepted=False, reason="no_evidence"))
    result = generator.answer("Predict house price for 70 m² and 5 years.")
    assert result.status == "no_evidence" and result.answer == UNKNOWN and not result.sources
