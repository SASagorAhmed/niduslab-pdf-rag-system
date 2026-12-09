"""Deterministic, source-bound calculation for two textbook relationships."""

import re
from dataclasses import dataclass
from decimal import Decimal

HOUSE_ID = "record-2d2480b61be308a6ef839b65e9757b48b2a1be9f233fa93098e0f1f3ca7a7739"
ROC_ID = "record-8150150079bf438ad01acb24efaf40a45e8d398164317200d26f9ca89e6d5d30"

HOUSE_FORMULA = (
    "price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years)"
)
HOUSE_COEFFICIENTS = (Decimal("40"), Decimal("2.1"), Decimal("1.5"))
ROC_VALUES = {"k-NN": Decimal("0.95"), "logistic regression": Decimal("0.86")}
HOUSE_LIMITS = {"area": Decimal("1000000"), "age": Decimal("10000")}

NUMBER = r"[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
NUMBER_TOKEN = re.compile(rf"(?<![\w.]){NUMBER}(?!\w|[.,]\d)")
# Area and age are recognized only with explicitly supported units.
UNITS = {
    "area": re.compile(rf"(?<![\w.,])(?P<number>{NUMBER})\s*(?:m²|m2|m\^2|square\s+met(?:re|er)s?|sq\.?\s*m)(?![\w²³])", re.I),
    "age": re.compile(rf"(?<![\w.,])(?P<number>{NUMBER})\s*(?:years?|yrs?)(?!\w)", re.I),
}
INVALID_UNITS = re.compile(
    r"\b(?:ft\b|feet\b|foot\b|sq\.?\s*ft\b|sqft\b|cm\b|km\b|acres?\b|"
    r"months?\b|days?\b|decades?\b|weeks?\b|met(?:re|er)s?\b|"
    r"euros?\b|pounds?\b|taka\b|rupees?\b|(?:eur|inr|bdt|gbp)\b)|[€£৳₹]|\bm³",
    re.I,
)
HOUSE_TOPIC = re.compile(r"\b(?:hous(?:e|ing)|home|property)\b", re.I)
HOUSE_MODEL = re.compile(r"\b(?:model|predict\w*|estimate\w*|area|age|aged|old)\b|m²|m\^?2", re.I)
PRICE_REQUEST = re.compile(r"\b(?:price|cost|value|worth|predict\w*|estimate\w*)\b", re.I)
ROC_TOPIC = re.compile(r"\b(?:ROC|AUC)\b", re.I)
DIFFERENCE = re.compile(r"\b(?:differen\w*|exceed\w*|subtract\w*|minus|gap|by how much|higher|lower)\b", re.I)
CALCULATION = re.compile(
    r"\b(?:calculate|compute|evaluate|multiply|divide|subtract|derive|solve|add up)\b"
    r"|\b(?:what(?:'s| is)|find)\s+the\s+(?:sum|product|quotient|difference)\b"
    r"|\b(?:by how much|how much (?:higher|lower|more|less))\b"
    r"|\d\s*[+×*/−^]\s*\d",
    re.I,
)
MODEL_NAMES = re.compile(r"\b(?P<knn>k[ -]?nn|k[ -]nearest neighbou?rs?|orange)\b|\b(?P<logistic>logistic regression|blue)\b", re.I)


class CalculationError(ValueError):
    def __init__(self, status, message=""):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Calculation:
    source_id: str
    evidence: tuple[str, ...]
    formula: str
    substitution: str
    steps: tuple[str, ...]
    value: Decimal
    unit: str
    dollars: Decimal | None = None

    def render(self):
        result = f"{decimal_text(self.value)} {self.unit}"
        if self.dollars is not None:
            dollars = format(self.dollars, ",f")
            if "." in dollars:
                dollars = dollars.rstrip("0").rstrip(".")
            result += f" (${dollars})"
        return "\n".join((
            f"Formula: {self.formula}",
            f"Substitute: {self.substitution}",
            *(f"Step {i}: {step}" for i, step in enumerate(self.steps, 1)),
            f"Result: {result}.",
        ))


def decimal_text(value):
    exact = format(value, "f")
    return exact.rstrip("0").rstrip(".") if "." in exact else exact


def calculation_intent(question):
    contextual = re.search(r"\b(?:package|software|version|dataset|author)\b", question, re.I)
    if not contextual and HOUSE_TOPIC.search(question) and HOUSE_MODEL.search(question) and PRICE_REQUEST.search(question):
        return "house_price"
    if ROC_TOPIC.search(question) and DIFFERENCE.search(question):
        return "roc_auc_difference"
    # Describing what an equation does is a grounded-answer request.
    if re.search(r"^\s*what (?:does|term|formula|equation)\b", question, re.I):
        return None
    return "unsupported" if CALCULATION.search(question) else None


def verified_parent(allowed, source_id, page, printed_page, section, kind, label):
    parent = allowed.get(source_id)
    if not parent or (
        *(parent.get(key) for key in ("id", "pdf_page", "printed_page_label", "section", "citation_type", "label")),
    ) != (source_id, page, printed_page, section, kind, label):
        raise CalculationError("calculation_source_unverified")
    return parent


def house_inputs(question):
    # Strip supported square-metre phrases before looking for conflicting
    # length or time units elsewhere in the question.
    matches = {field: list(pattern.finditer(question)) for field, pattern in UNITS.items()}
    remaining = question
    for start, end in sorted(
        (match.span() for group in matches.values() for match in group), reverse=True
    ):
        remaining = remaining[:start] + " " + remaining[end:]
    # Require exactly the two quantities. Reject alternative coefficients,
    # ambiguous duplicates, and cases such as NaN, Infinity or exponent notation.
    unsupported_number = re.search(r"\b(?:nan|inf(?:inity)?)\b|\d+(?:\.\d+)?e[+-]?\d+|\d+\s*/\s*\d+", question, re.I)
    if INVALID_UNITS.search(remaining) or re.search(r"\d\s*m\b", remaining, re.I) or unsupported_number:
        raise CalculationError("calculation_invalid_input", "Provide one area in m² and one age in years.")
    if not all(len(group) == 1 for group in matches.values()):
        if any(len(group) > 1 for group in matches.values()):
            raise CalculationError("calculation_invalid_input", "Provide one area and one age without alternatives.")
        raise CalculationError("calculation_missing_input", "Provide an area in m² and an age in years.")
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Provide only the area and age for the book's fitted model.")
    if re.search(r"\b(?:adjust\w*|inflat\w*|discount\w*|tax\w*|doubl\w*|halve\w*|coefficients?|intercept)\b", question, re.I):
        raise CalculationError("calculation_unsupported")

    result = {}
    for field, group in matches.items():
        value = Decimal(group[0]["number"].replace(",", "").replace("−", "-"))
        if not value.is_finite() or not (0 <= value <= HOUSE_LIMITS[field]) or value.as_tuple().exponent < -6:
            raise CalculationError("calculation_invalid_input", "Use non-negative area and age within the supported ranges and up to six decimal places.")
        result[field] = value
    return result["area"], result["age"]


def house_price(question, allowed):
    parent = verified_parent(allowed, HOUSE_ID, 16, "12", "3.2 Fitting by Least Squares", "formula", "")
    if parent.get("source", {}).get("formula") != HOUSE_FORMULA or HOUSE_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    area, age = house_inputs(question)
    intercept, area_rate, age_rate = HOUSE_COEFFICIENTS
    area_term, age_term = area_rate * area, age_rate * age
    price = intercept + area_term - age_term
    dollars = price * 1000
    return Calculation(HOUSE_ID, (HOUSE_FORMULA,), HOUSE_FORMULA,
                       f"40 + 2.1 × {decimal_text(area)} − 1.5 × {decimal_text(age)}",
                       (f"Area contribution = {decimal_text(area_term)} thousand dollars.",
                        f"Age deduction = {decimal_text(age_term)} thousand dollars.",
                        f"40 + {decimal_text(area_term)} − {decimal_text(age_term)} = {decimal_text(price)} thousand dollars."),
                       price, "thousand dollars", dollars)


def roc_auc_difference(question, allowed):
    if re.search(r"%|\b(?:percent(?:age)?|ratio|relative|multiply|divide|average|sum|add)\b", question, re.I):
        raise CalculationError("calculation_unsupported")
    parent = verified_parent(allowed, ROC_ID, 27, "23", "5.3 Measuring Classification Performance", "figure", "Figure 5.3.1")
    text = parent["text"]
    knn_quote = "k-NN (k=15) (AUC=0.95)"
    logistic_quote = "Logistic regression (AUC=0.86)"
    if knn_quote not in text.splitlines() or logistic_quote not in text.splitlines():
        raise CalculationError("calculation_source_unverified")

    # No user-provided AUCs are accepted. The figure defines both operands.
    supplied = [Decimal(m.group().replace("−", "-").replace(",", "")) for m in NUMBER_TOKEN.finditer(question)]
    if supplied and sorted(supplied) != sorted(ROC_VALUES.values()):
        raise CalculationError("calculation_invalid_input", "Use the two AUC values from Figure 5.3.1.")
    mentions = list(MODEL_NAMES.finditer(question))
    names = ["k-NN" if m.lastgroup == "knn" else "logistic regression" for m in mentions]
    if mentions and len(set(names)) == 1:
        raise CalculationError("calculation_missing_input", "Which two ROC curves should be compared?")
    ordered = re.search(r"\b(?:minus|exceed\w*|higher than|lower than|subtract\w*)\b", question, re.I)
    if ordered:
        if len(set(names)) != 2:
            raise CalculationError("calculation_missing_input", "Name both ROC curves for a directed difference.")
        left, right = names[0], next(name for name in names if name != names[0])
        if re.search(r"\b(?:subtract\w*.+from|lower than)\b", question, re.I):
            left, right = right, left
    else:
        left, right = "k-NN", "logistic regression"
    a, b = ROC_VALUES[left], ROC_VALUES[right]
    difference = a - b
    return Calculation(ROC_ID, (knn_quote, logistic_quote), f"AUC ({left}) − AUC ({right})",
                       f"{decimal_text(a)} − {decimal_text(b)}",
                       (f"Subtract the second AUC from the first: {decimal_text(difference)}.",),
                       difference, "AUC units")


def calculate(intent, question, allowed):
    if intent == "house_price":
        return house_price(question, allowed)
    if intent == "roc_auc_difference":
        return roc_auc_difference(question, allowed)
    raise CalculationError("calculation_unsupported")
