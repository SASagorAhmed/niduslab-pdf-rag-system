import pytest

from app.evidence_sufficiency import direct_witness, evaluate_evidence


def parent(text, kind="text", **source):
    return {"text": text, "content_type": kind, "source": source}


def hit(parent_id, score, **source):
    return {"segment_id": "child-" + parent_id, "cross_encoder_score": score,
            "source": {"original_record_id": parent_id, **source}}


@pytest.mark.parametrize(("question", "record", "proof"), [
    ("How can overfitting lead to worse performance on new data when training noise is memorised?",
     parent("An overfit model learns the quirks of its training sample and does worse on new data."),
     "definition_with_consequence"),
    ("What distinguishes fitted values from knobs chosen before training?",
     parent("Parameter. A parameter is learned from training data.\n\n"
            "Hyperparameter. A hyperparameter is chosen before training."),
     "contrasting_definitions"),
    ("What must we subtract from the old weights for a gradient update?",
     parent("Gradient descent. A step moves opposite to the gradient.", "formula",
            formula="new weights = old weights − learning rate × gradient"),
     "equation_with_requested_operator"),
])
def test_one_direct_parent_can_pass_despite_weak_relevance(question, record, proof):
    hits = [hit("sole", -10)]
    result = evaluate_evidence(question, hits, {"sole": record})
    assert result.accepted and result.reason == "direct_parent_evidence"
    assert len(result.support) == 1 and result.support[0]["kind"] == proof
    assert not evaluate_evidence(question, hits, {"sole": record}, direct_proof=False).accepted


def test_nearby_terms_without_requested_relation_do_not_override():
    text = parent("Training data may contain noise. Generalisation describes performance on new data.")
    question = "Why can learning training noise cause overfitting?"
    assert direct_witness(question, text) is None
    assert not evaluate_evidence(question, [hit("nearby", -7.0)], {"nearby": text}).accepted


def test_unsupported_extra_detail_takes_priority_over_direct_definition():
    text = parent("An overfit model learns quirks of its training sample and performs worse on new data.")
    question = "Why does learning training noise hurt performance on new data, and what exact test-set accuracy was measured?"
    result = evaluate_evidence(question, [hit("definition", 5.0)], {"definition": text})
    assert result.blocked_fields == ("measured performance percentages", "test split accuracy")
    assert not result.accepted


def test_exact_coordinates_are_not_inferred_from_a_plot():
    text = parent("Three support vectors are circled. The horizontal and vertical axes both run from −4 to 4.")
    result = evaluate_evidence("What are the exact coordinate pairs of the circled points?",
                               [hit("plot", 9.0)], {"plot": text})
    assert result.blocked_fields == ("exact coordinates",)
    assert not result.accepted


def test_no_candidates_means_no_evidence():
    assert not evaluate_evidence("Which setting did the practitioner choose?", [], {}).accepted



def test_each_requested_split_needs_its_own_percentage():
    question = "What were the exact training and validation accuracy percentages?"
    unrelated = parent("A different evaluation example reports accuracy of 99.4%.")
    partial = parent("The training accuracy was 90%.")
    complete = parent("Training accuracy was 90% and validation accuracy was 82%.")
    assert not evaluate_evidence(question, [hit("reported", 6.0)], {"reported": unrelated}).accepted
    assert not evaluate_evidence(question, [hit("reported", 6.0)], {"reported": partial}).accepted
    assert evaluate_evidence(question, [hit("reported", 6.0)], {"reported": complete}).accepted
