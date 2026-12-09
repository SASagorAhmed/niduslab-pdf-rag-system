"""Apply audited book methods to values stated in the user's own messages."""

import re
from decimal import Decimal, localcontext

from app.answer_generator import AnswerResult, calculated_answer, source_citation
from app.calculator import HOUSE_ID, INVALID_UNITS, NUMBER, NUMBER_TOKEN, UNITS, decimal_text, verified_parent, CalculationError

GRADIENT_ID = "record-03e78912b25bce2081952944461b3274dad36c12273b2f125277fa0cc5b73404"
LOAN_ID = "record-aacb278cf8130ead347835cda7e4c1a3aa78347ecbfeae3ba95bb4798975e517"
GRADIENT_FORMULA = "new weights = old weights − learning rate × gradient"
METHOD_SOURCES = {"house_price": HOUSE_ID, "gradient_update": GRADIENT_ID, "loan_tree": LOAN_ID}
METHOD_METADATA = {
    "house_price": (16, "12", "3.2 Fitting by Least Squares", "formula", ""),
    "gradient_update": (13, "9", "2.3 Optimisation", "formula", ""),
    "loan_tree": (33, "29", "7.1 Decision Trees", "figure", "Figure 7.1.1"),
}
BRANCHES = {
    (False, True): "Income above 40k: no → Has guarantor: yes → Approve",
    (False, False): "Income above 40k: no → Has guarantor: no → Reject",
    (True, True): "Income above 40k: yes → Debt ratio above 0.45: yes → Reject",
    (True, False): "Income above 40k: yes → Debt ratio above 0.45: no → Approve",
}


def assignment(name):
    return re.compile(rf"(?<!\w)(?:{name})\s*(?:=|:|(?:changes?\s+)?to\b|is\b|of\b|at\b)?\s*"
                      rf"(?P<number>{NUMBER})(?![\w%]|[.,]\d)", re.I)


GRADIENT_INPUTS = {
    "weight": assignment(r"old weights?|initial weights?|weights?|w"),
    "rate": assignment(r"learning rate|step size|eta|η"),
    "gradient": assignment(r"(?:scalar )?gradient|g"),
}
LOAN_INPUTS = {
    "income": re.compile(rf"\bincome\s*(?:=|:|is\b|(?:changes?\s+)?to\b|of\b)?\s*\$?"
                         rf"(?P<number>{NUMBER})\s*(?P<thousands>k\b|thousand\b)?(?![\w%]|[.,]\d)", re.I),
    "ratio": assignment(r"debt(?:-to-income)? ratio"),
}
GUARANTOR = re.compile(r"\b(?:guarantor\s*(?:=|:|is)?\s*(?P<flag>yes|no|true|false)|"
                       r"(?P<verb>no|has|with|without)\s+(?:a\s+)?guarantor)\b", re.I)
INCOME_BRANCH = re.compile(r"\bincome\s+(?:is\s+)?(?P<direction>above|over|at or below|not above)"
                           r"\s+\$?(?:40k\b|40\s+thousand\b|40,?000\b)", re.I)
LABEL = re.compile(r"\b(?:Equation|Figure|Table)\s+(?:[A-Z]|\d+)(?:\.\d+)+\b", re.I)
METHOD_LABELS = {
    "house_price": set(),
    "gradient_update": {"equation 2.3.1", "figure 2.3.1"},
    "loan_tree": {"figure 7.1.1"},
}
UNSUPPORTED_CHANGE = re.compile(
    r"\b(?:halve|double|tax\w*|inflation|discount\w*|threshold|coefficients?|intercept|"
    r"multiple steps|second step|next iteration|convergence|converge|vector|matrix|percent)\b|%",
    re.I,
)
CONDITION = re.compile(r"\b(?:if|instead|change\w*|suppose|assum\w*|using|for)\b", re.I)


def extract_inputs(method, question):
    # Read inputs from the original question. Removing identified spans leaves
    # any unbound quantity visible, including alternatives or invented units.
    raw = LABEL.sub("", question)
    patterns = {"house_price": UNITS, "gradient_update": GRADIENT_INPUTS, "loan_tree": LOAN_INPUTS}[method]
    fields, spans = {}, []
    for key, pattern in patterns.items():
        matches = list(pattern.finditer(raw))
        if len(matches) > 1:
            raise CalculationError("calculation_invalid_input", f"Provide only one value for {key}.")
        if matches:
            match = matches[0]
            value = Decimal(match["number"].replace(",", "").replace("−", "-"))
            if match.groupdict().get("thousands"):
                value *= 1000
            if abs(value) > 1_000_000_000 or value.as_tuple().exponent < -6:
                raise CalculationError("calculation_invalid_input", "Use values within range and up to six decimal places.")
            fields[key] = value
            spans.append(match.span())
    if method == "loan_tree":
        branches = list(INCOME_BRANCH.finditer(raw))
        if len(branches) > 1 or (branches and "income" in fields):
            raise CalculationError("calculation_invalid_input", "Provide one income or one income condition.")
        if branches:
            fields["income_above"] = branches[0]["direction"].lower() in {"above", "over"}
            spans.append(branches[0].span())
        flags = list(GUARANTOR.finditer(raw))
        if len(flags) > 1:
            raise CalculationError("calculation_invalid_input", "Specify whether there is a guarantor once.")
        if flags:
            fields["guarantor"] = (flags[0]["flag"] or flags[0]["verb"]).lower() in {"yes", "true", "has", "with"}
    for start, end in sorted(spans, reverse=True):
        raw = raw[:start] + " " + raw[end:]
    if method in {"house_price", "loan_tree"} and INVALID_UNITS.search(raw):
        raise CalculationError("calculation_invalid_input", "Use the units and currency shown in the book.")
    if NUMBER_TOKEN.search(raw) or re.search(r"\b(?:NaN|infinity)\b|\d+[eE][+-]?\d+", raw, re.I):
        raise CalculationError("calculation_invalid_input", "Name each changed input and include its required units.")
    return fields


def scenario_answer(method, original, prior_questions, parents):
    identifier = METHOD_SOURCES[method]
    try:
        parent = verified_parent(parents, identifier, *METHOD_METADATA[method])
        requested_labels = {" ".join(label.group().casefold().split()) for label in LABEL.finditer(original)}
        if UNSUPPORTED_CHANGE.search(original) or requested_labels - METHOD_LABELS[method]:
            return None
        current = extract_inputs(method, original)
        prior_inputs = []
        for prior in prior_questions:
            try:
                prior_inputs.append(extract_inputs(method, prior))
            except CalculationError:
                # A prior topic discussion need not contain executable inputs.
                pass
        if not current and any(prior_inputs) and CONDITION.search(original):
            return AnswerResult("Which input would you like to change, and what new value should I use?",
                                [], "calculation_missing_input", False), None
        inputs = {}
        for update in (*prior_inputs, current):
            if "income" in update:
                inputs.pop("income_above", None)
            if "income_above" in update:
                inputs.pop("income", None)
            inputs.update(update)
        fields = {"house_price": ("area", "age"), "gradient_update": ("weight", "rate", "gradient"),
                  "loan_tree": ("income",)}[method]
        missing = [name for name in fields if name not in inputs]
        if method == "loan_tree" and ("income" in inputs or "income_above" in inputs):
            missing = []
            above = inputs["income"] > 40000 if "income" in inputs else inputs["income_above"]
            required = "ratio" if above else "guarantor"
            if required not in inputs:
                missing.append("debt ratio" if required == "ratio" else required)
        if missing:
            names = {"area": "area in m²", "age": "age in years", "weight": "old weight",
                     "rate": "learning rate", "income": "income in dollars"}
            detail = " and ".join(names.get(name, name) for name in missing)
            return AnswerResult(f"Could you provide the {detail}?", [], "calculation_missing_input", False), None
        if method == "house_price":
            query = f"House-price model: {decimal_text(inputs['area'])} m², {decimal_text(inputs['age'])} years old. Price?"
            return calculated_answer(method, query, parents), query
        if method == "gradient_update":
            w, rate, grad = (inputs[key] for key in fields)
            if rate < 0 or parent["source"].get("formula") != GRADIENT_FORMULA:
                return None
            query = f"Gradient descent update: old weight = {w}, learning rate = {rate}, gradient = {grad}."
            with localcontext() as arithmetic:
                arithmetic.prec = 36
                step = rate * grad
                updated = w - step
            answer = (f"Formula: {GRADIENT_FORMULA}\nSubstitute: {w} − {rate} × ({grad})"
                      f"\nStep 1: The learning-rate product is {decimal_text(step)}."
                      f"\nStep 2: {w} − ({decimal_text(step)}) = {decimal_text(updated)}."
                      f"\nResult: The new weight is {decimal_text(updated)}.")
            quote = GRADIENT_FORMULA
        else:
            income = inputs.get("income")
            ratio = inputs.get("ratio")
            if (income is not None and income < 0) or (ratio is not None and not 0 <= ratio <= 1):
                return None
            branch = ratio > Decimal("0.45") if above else inputs["guarantor"]
            quote = BRANCHES[above, branch]
            income_text = f"income of ${decimal_text(income)}" if income is not None else (
                "stated income condition above $40,000" if above else "stated income condition at or below $40,000")
            answer = (f"Step 1: For your {income_text}, "
                      f"the answer to ‘above $40,000?’ is {'yes' if above else 'no'}.\n"
                      f"Step 2: With your {'debt ratio of ' + decimal_text(ratio) if above else 'guarantor answer of ' + ('yes' if branch else 'no')}, "
                      f"the book's path is: {quote}.\nResult: {quote.rsplit(' → ', 1)[1]} under the book's example tree.")
            query = (f"Loan decision: income = ${decimal_text(income)}" if income is not None else
                     f"Loan decision: income {'above' if above else 'at or below'} 40k")
            if ratio is not None:
                query += f", debt ratio = {decimal_text(ratio)}"
            if "guarantor" in inputs:
                query += ", guarantor = " + ("yes" if inputs["guarantor"] else "no")
        if quote not in parent["text"].splitlines():
            raise CalculationError("calculation_source_unverified")
        return AnswerResult(answer, [source_citation(identifier, parent)], "answered", False,
                            verified_quotes=({"source_id": identifier, "quote": quote},)), query
    except CalculationError as exc:
        return AnswerResult(str(exc) or "Could not verify the book's method.", [], exc.status, False), None
