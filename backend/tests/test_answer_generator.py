import json

import pytest

from app.answer_generator import GroundedAnswerGenerator, ProviderError, UNKNOWN, verified_answer
from app.retriever import RetrievalHit


PID = "record-book-source"
BOOK_TEXT = ("Ridge regression does not set weights exactly to zero. "
             "Lasso regression can set weights exactly to zero.")
PARENT = {"id": PID, "text": BOOK_TEXT, "pdf_page": 18, "printed_page_label": "14",
          "section": "3.5 Regularisation", "content_type": "table",
          "citation_type": "table", "label": "Table 3.5.1"}


def draft(text, quote=BOOK_TEXT, pid=PID):
    return json.dumps({"status": "answered", "claims": [
        {"text": text, "evidence": [{"source_id": pid, "quote": quote}]}
    ]})


class Retriever:
    def __init__(self, parent=PARENT, distance=.25):
        self.parents = {parent["id"]: parent}
        child = {"id": "segment-book", "text": parent["text"]}
        self.hits = [RetrievalHit(child, parent, {"original_record_id": parent["id"]}, distance, distance)]

    def retrieve(self, question, *, top_k):
        assert top_k == 5
        return self.hits


class FakeGemini:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def generate(self, question, evidence):
        self.calls.append((question, evidence))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_grounded_pipeline_returns_citation_with_backend_metadata():
    gemini = FakeGemini(draft("Ridge does not, but lasso can set weights exactly to zero."))
    result = GroundedAnswerGenerator(Retriever(), gemini).answer("Does ridge set weights to zero?")
    assert result.status == "answered" and len(gemini.calls) == 1
    assert gemini.calls[0][1][0]["text"] == BOOK_TEXT
    assert result.sources == [{
        "source_id": PID, "page": 18, "printed_page_label": "14", "section": "3.5 Regularisation",
        "type": "table", "label": "Table 3.5.1",
    }]
    assert result.verified_quotes == ({"source_id": PID, "quote": BOOK_TEXT},)


@pytest.mark.parametrize(("raw", "status"), [
    (draft("Ridge cannot.", pid="not-retrieved"), "unverified_citation"),
    (draft("Ridge cannot.", quote="Ridge adopts penalties never mentioned in this record."), "unverified_citation"),
    (draft("Ridge drives 92% of weights to zero."), "unsupported_number"),
    ('{"status":"answered","claims":[]}', "invalid_model_response"),
    ('{"status":"insufficient","claims":[]}', "model_insufficient"),
    ("not JSON", "invalid_model_response"),
])
def test_model_output_fails_closed_for_invalid_support(raw, status):
    result = verified_answer(raw, "Does ridge set weights to zero?", {PID: PARENT}, 0.1)
    assert result.answer == UNKNOWN and result.sources == []
    assert result.status == status and result.gemini_called


@pytest.mark.parametrize("question", [
    "Give the exact annual salaries of the customers in the bank example.",
    "What were all 30 raw x and y data values in the least-squares plot?",
    "What are the exact numerical initial means and covariance matrices for the Gaussian mixture used in the chapter?",
])
def test_unsupported_value_requests_stop_before_gemini(question):
    parent = {**PARENT, "text": "A Gaussian mixture is described by means and covariance matrices. Consider the plot."}
    gemini = FakeGemini(draft("Do not call this."))
    result = GroundedAnswerGenerator(Retriever(parent), gemini).answer(question)
    assert result.answer == UNKNOWN and result.status == "requested_detail_unsupported"
    assert not gemini.calls and not result.gemini_called


def test_provider_failure_returns_safe_status_without_secret():
    gemini = FakeGemini(ProviderError(429))
    result = GroundedAnswerGenerator(Retriever(), gemini).answer("Does ridge set weights to zero?")
    assert result.status == "gemini_api_error" and result.provider_status == 429
    assert result.answer == UNKNOWN and result.sources == []


def test_equation_signs_and_percentages_are_preserved():
    formula = "new weights = old weights − learning rate × gradient"
    roc = "Logistic regression gives AUC 0.86, while k-NN gives AUC 0.95."
    source = {**PARENT, "text": formula + "\n" + roc}
    result = verified_answer(draft(formula, formula), "Give the equation.", {PID: source}, 0)
    assert result.answer == formula
    assert verified_answer(draft("k-NN AUC is 0.95.", roc), "What is k-NN AUC?",
                           {PID: source}, 0).answer == "k-NN AUC is 0.95."
    assert verified_answer(draft("k-NN AUC is 0.95%.", roc), "What is k-NN AUC?",
                           {PID: source}, 0).status == "unsupported_number"

@pytest.mark.parametrize(("claim", "status"), [
    ("Cat wins with about 66%.", "answered"),
    ("The probabilities are approximately 66%, 24%, and 10%.", "answered"),
    ("Cat wins with about 66%, while dog gets 24% and rabbit gets 10%.", "missing_approximation"),
    ("Dog gets 24%.", "missing_approximation"),
    ("Cat wins with exactly 66%.", "missing_approximation"),
])
def test_rounded_softmax_percentages_retain_the_source_qualifier(claim, status):
    quote = "Softmax converts these to probabilities of about 66%, 24% and 10%."
    parent = {**PARENT, "text": quote}
    result = verified_answer(draft(claim, quote), "What are the probabilities?", {PID: parent}, 0)
    assert result.status == status
    if status != "answered":
        assert result.answer == UNKNOWN and result.sources == []


def test_cropped_quote_cannot_hide_approximation():
    parent = {**PARENT, "text": "Softmax converts these to probabilities of about 66%, 24% and 10%."}
    result = verified_answer(draft("Dog gets 24%.", "24% and 10%."), "What does dog get?", {PID: parent}, 0)
    assert result.status == "missing_approximation"
