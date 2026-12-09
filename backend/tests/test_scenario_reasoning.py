import json

import pytest

from app.config import ACTIVE_CHUNKED_DIR
from app.main import verified_references
from app.scenario_reasoning import GRADIENT_ID, scenario_answer


@pytest.fixture(scope="module")
def parents():
    with (ACTIVE_CHUNKED_DIR / "records.jsonl").open(encoding="utf-8") as stream:
        return {record["id"]: record for record in map(json.loads, stream)}


def test_changing_one_and_then_two_house_model_inputs(parents):
    original = "House-price model: 70 m², 5 years old. Price?"
    result, _ = scenario_answer("house_price", "What if the area changes to 80 m²?", [original], parents)
    assert "$200,500" in result.answer
    result, _ = scenario_answer("house_price", "Use 90 m² and 8 years instead.", [original], parents)
    assert "$217,000" in result.answer
    assert verified_references(result, parents)[0].page == 16


def test_gradient_uses_current_rate_and_original_formula(parents):
    base = "For Equation 2.3.1 use old weight = 2, learning rate = 0.1, gradient = 3."
    result, _ = scenario_answer("gradient_update", "What if η = 0.2 instead?", [base], parents)
    assert "The new weight is 1.4" in result.answer
    assert verified_references(result, parents)[0].page == 13


def test_loan_tree_strict_thresholds_and_required_branch_inputs(parents):
    result, _ = scenario_answer("loan_tree", "Income 40k, no guarantor.", [], parents)
    assert "Reject under" in result.answer
    result, _ = scenario_answer("loan_tree", "Income 45k, debt ratio 0.45.", [], parents)
    assert "Approve under" in result.answer
    assert verified_references(result, parents)[0].label == "Figure 7.1.1"
    result, _ = scenario_answer("loan_tree", "Loan tree: income above 40k, debt ratio 0.5. Approve?", [], parents)
    assert "Reject under" in result.answer
    result, _ = scenario_answer("loan_tree", "Income 45k.", [], parents)
    assert result.status == "calculation_missing_input" and "debt ratio" in result.answer


def test_unsupported_changes_and_missing_method_do_not_create_values(parents):
    assert scenario_answer("gradient_update", "What if we use a vector?", [], parents) is None
    assert scenario_answer("gradient_update", "Use Equation 8.2.1 with learning rate 0.2.", [], parents) is None
    result, _ = scenario_answer("gradient_update", "Can you calculate one gradient step?", [], parents)
    assert result.status == "calculation_missing_input" and not result.sources
    result, _ = scenario_answer("gradient_update", "What if a = 6?", [], parents)
    assert result.status == "calculation_invalid_input" and not result.sources
    result, _ = scenario_answer("gradient_update", "Use old weight = 2, learning rate = 0.1, gradient = 3.", [],
                                {k: v for k, v in parents.items() if k != GRADIENT_ID})
    assert result.status == "calculation_source_unverified" and not result.sources
