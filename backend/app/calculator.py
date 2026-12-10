"""Deterministic, source-bound calculation for verified textbook relationships."""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

HOUSE_ID = "record-2d2480b61be308a6ef839b65e9757b48b2a1be9f233fa93098e0f1f3ca7a7739"
ROC_ID = "record-8150150079bf438ad01acb24efaf40a45e8d398164317200d26f9ca89e6d5d30"
GRADIENT_ID = "record-03e78912b25bce2081952944461b3274dad36c12273b2f125277fa0cc5b73404"
METRICS_ID = "record-a7239b9983eab79478ae3809f4e1f985666f7f0a7150ac6c914c85102a81139d"
LINEAR_ID = "record-6efe812e90195b962977e947180fa62e8c3c74af1ea47c7aad1f080e86480b1a"
SIGMOID_ID = "record-218cde96d1b25b30b474c6ba0b9740a1e66f192d7c0a5570a4d60b8753672418"
ODDS_ID = "record-77144ed832d284862759d03fbc792f3624ddc06ae989a84f41d16de806d89f87"
RMSE_ID = "record-a05029ab78cba3d6b580bbebd8ba556ce9e53b6dfeb0be2841ffa36e3945b5b5"

HOUSE_FORMULA = (
    "price (thousands of dollars) = 40 + 2.1 × area (m²) − 1.5 × age (years)"
)
GRADIENT_FORMULA = "new weights = old weights − learning rate × gradient"
LINEAR_FORMULA = "predicted value = intercept + weight × feature"
SIGMOID_FORMULA = "sigmoid(z) = 1 / (1 + e^(−z))"
ODDS_FORMULA = "odds = p / (1 − p); log-odds = ln(odds)"
RMSE_FORMULA = "RMSE = √MSE; MAE = mean(|residual|)"

SUPPORTED_CALCULATIONS = frozenset({
    "house_price",
    "roc_auc_difference",
    "gradient_update",
    "classification_metric",
    "linear_model",
    "sigmoid",
    "odds_log_odds",
    "rmse",
})
CALCULATION_SOURCES = {
    "house_price": (HOUSE_ID, "3.2 Fitting by Least Squares"),
    "roc_auc_difference": (ROC_ID, "5.3 Measuring Classification Performance"),
    "gradient_update": (GRADIENT_ID, "2.3 Optimisation"),
    "classification_metric": (METRICS_ID, "5.3 Measuring Classification Performance"),
    "linear_model": (LINEAR_ID, "3.1 The Linear Model"),
    "sigmoid": (SIGMOID_ID, "4.1 Logistic Regression"),
    "odds_log_odds": (ODDS_ID, "4.1 Logistic Regression"),
    "rmse": (RMSE_ID, "3.6 Measuring Regression Quality"),
}

HOUSE_COEFFICIENTS = (Decimal("40"), Decimal("2.1"), Decimal("1.5"))
ROC_VALUES = {"k-NN": Decimal("0.95"), "logistic regression": Decimal("0.86")}
HOUSE_LIMITS = {"area": Decimal("1000000"), "age": Decimal("10000")}
VALUE_LIMIT = Decimal("1000000000")

NUMBER = r"[+−-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
NUMBER_TOKEN = re.compile(rf"(?<![\w.]){NUMBER}(?!\w|[.,]\d)")
REFERENCE_LABEL = re.compile(
    r"\b(?:fig(?:ure)?|table|section|chapter|eq(?:uation)?|definition|page)\s+(?:[A-Z]|\d+)(?:\.\d+)*\b",
    re.I,
)
UNSUPPORTED_NUMBER = re.compile(r"\b(?:nan|inf(?:inity)?)\b|\d+(?:\.\d+)?e[+-]?\d+", re.I)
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
DIFFERENCE = re.compile(
    r"\b(?:differen\w*|exceed\w*|subtract\w*|minus|gap|by how much|"
    r"how much (?:higher|lower|more|less)|(?:higher|lower)\s+by|"
    r"(?:higher|lower)\s+than\b.+\bby)\b",
    re.I,
)
CALC_ACTION = re.compile(
    r"\b(?:calculate|compute|evaluate|find|determine|solve|what(?:'s| is)\s+(?:the\s+)?(?:new|updated|predicted|resulting)?)\b",
    re.I,
)
GRADIENT_TOPIC = re.compile(r"\b(?:gradient\s+descent|new\s+weights?|updated?\s+weights?)\b", re.I)
GRADIENT_TERMS = re.compile(r"\b(?:learning\s+rate|step\s+size|eta|η|gradient)\b", re.I)
METRIC_TOPIC = re.compile(r"\b(?:recall|sensitivity|precision|accuracy|specificity|f1(?:\s*[- ]?score)?)\b", re.I)
LINEAR_TERMS = (
    re.compile(r"\bintercept\b", re.I),
    re.compile(r"\bweight\b", re.I),
    re.compile(r"\bfeature\b", re.I),
)
SIGMOID_TOPIC = re.compile(r"\bsigmoid\b", re.I)
ODDS_TOPIC = re.compile(r"\b(?:log[- ]?odds|odds)\b", re.I)
RMSE_TOPIC = re.compile(r"\brmse\b", re.I)
MSE_TOPIC = re.compile(r"\bmse\b", re.I)
QUANTITY = (
    rf"(?:[$€£৳₹]\s*)?{NUMBER}"
    r"(?:\s*(?:%|m²|m2|m\^2|years?|yrs?|dollars?|thousands?(?:\s+of\s+dollars)?|bits|epochs?))?"
)
DIFFERENCE_REQUEST = re.compile(
    r"\b(?:what(?:'s| is)|find)\s+the\s+(?:(?:\w+\s+)?difference)\b",
    re.I,
)
NUMERIC_DIFFERENCE = re.compile(
    r"\b(?:numerical|numeric|arithmetic|exact|absolute|relative|percent(?:age)?|signed|net|total)\s+difference\b"
    r"|\bdifference\s+in\s+(?:price|cost|worth|score|accuracy|auc|percent(?:age)?|rate|probability|parameters?|count|amount|number|area|age|dollars?|years?)\b"
    rf"|\bdifference\s+(?:between|of)\s+{QUANTITY}\s+and\s+{QUANTITY}(?!\w)",
    re.I,
)
CALCULATION = re.compile(
    r"\b(?:calculate|compute|evaluate|multiply|divide|subtract|derive|solve|add up)\b"
    r"|\b(?:what(?:'s| is)|find)\s+the\s+(?:sum|product|quotient)\b"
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
    percent: Decimal | None = None

    def render(self):
        result = f"{decimal_text(self.value)} {self.unit}".strip()
        if self.dollars is not None:
            dollars = format(self.dollars, ",f")
            if "." in dollars:
                dollars = dollars.rstrip("0").rstrip(".")
            result += f" (${dollars})"
        if self.percent is not None:
            result += f" ({decimal_text(self.percent)}%)"
        return "\n".join((
            f"Formula: {self.formula}",
            f"Substitute: {self.substitution}",
            *(f"Step {i}: {step}" for i, step in enumerate(self.steps, 1)),
            f"Result: {result}.",
        ))


def decimal_text(value):
    exact = format(value, "f")
    return exact.rstrip("0").rstrip(".") if "." in exact else exact


def parse_decimal(token):
    try:
        value = Decimal(token.replace(",", "").replace("−", "-"))
    except InvalidOperation as exc:
        raise CalculationError("calculation_invalid_input", "Provide valid numeric values.") from exc
    if not value.is_finite() or abs(value) > VALUE_LIMIT or value.as_tuple().exponent < -6:
        raise CalculationError("calculation_invalid_input", "Use finite values within supported range and up to six decimal places.")
    return value


def rounded_decimal(value, places=6):
    quant = Decimal("1").scaleb(-places)
    return value.quantize(quant, rounding=ROUND_HALF_UP).normalize()


def is_numeric_difference(question):
    return bool(DIFFERENCE_REQUEST.search(question) and NUMERIC_DIFFERENCE.search(question))


def has_numeric_operand(question):
    cleaned = REFERENCE_LABEL.sub(" ", question)
    cleaned = re.sub(r"\bf1\b", " ", cleaned, flags=re.I)
    return bool(NUMBER_TOKEN.search(cleaned))


def calculation_intent(question):
    contextual = re.search(r"\b(?:package|software|version|dataset|author)\b", question, re.I)
    if not contextual and HOUSE_TOPIC.search(question) and HOUSE_MODEL.search(question) and PRICE_REQUEST.search(question):
        return "house_price"
    if ROC_TOPIC.search(question) and DIFFERENCE.search(question):
        return "roc_auc_difference"
    # Describing what an equation does is a grounded-answer request.
    if re.search(r"^\s*what (?:does|term|formula|equation)\b", question, re.I):
        return None
    if has_numeric_operand(question) and CALC_ACTION.search(question):
        if GRADIENT_TOPIC.search(question) and GRADIENT_TERMS.search(question):
            return "gradient_update"
        if METRIC_TOPIC.search(question) and not ROC_TOPIC.search(question):
            return "classification_metric"
        if all(pattern.search(question) for pattern in LINEAR_TERMS):
            return "linear_model"
        if SIGMOID_TOPIC.search(question) and re.search(r"\b(?:calculate|compute|evaluate|find)\b", question, re.I):
            return "sigmoid"
        if ODDS_TOPIC.search(question) and re.search(r"\b(?:calculate|compute|evaluate|find)\b", question, re.I):
            return "odds_log_odds"
        if RMSE_TOPIC.search(question) and MSE_TOPIC.search(question) and re.search(r"\b(?:calculate|compute|evaluate|find)\b", question, re.I):
            return "rmse"
    return "unsupported" if CALCULATION.search(question) or is_numeric_difference(question) else None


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


def _assign(name):
    return re.compile(
        rf"(?<!\w)(?:{name})\s*(?:=|:|is\b|of\b|at\b)?\s*(?P<number>{NUMBER})(?P<pct>\s*%)?(?!\w|[.,]\d)",
        re.I,
    )


def _extract_named(question, patterns, *, extra_strip=()):
    raw = REFERENCE_LABEL.sub(" ", question)
    for pat in extra_strip:
        raw = pat.sub(" ", raw)
    if UNSUPPORTED_NUMBER.search(raw):
        raise CalculationError("calculation_invalid_input", "Provide finite numeric values without scientific notation.")
    fields, spans = {}, []
    for key, pattern in patterns.items():
        matches = list(pattern.finditer(raw))
        if len(matches) > 1:
            raise CalculationError("calculation_invalid_input", f"Provide only one value for {key}.")
        if matches:
            match = matches[0]
            value = parse_decimal(match["number"])
            if match.groupdict().get("pct"):
                value = value / Decimal("100")
            fields[key] = value
            spans.append(match.span())
    remaining = raw
    for start, end in sorted(spans, reverse=True):
        remaining = remaining[:start] + " " + remaining[end:]
    return fields, remaining


def gradient_update(question, allowed):
    parent = verified_parent(allowed, GRADIENT_ID, 13, "9", "2.3 Optimisation", "formula", "")
    if parent.get("source", {}).get("formula") != GRADIENT_FORMULA or GRADIENT_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    if re.search(r"\b(?:double|halve|percent|vector|matrix|multiple steps|second step|iterations?)\b|%", question, re.I):
        raise CalculationError("calculation_unsupported")
    patterns = {
        "weight": _assign(r"old weights?|initial weights?|weights?|w"),
        "rate": _assign(r"learning rate|step size|eta|η"),
        "gradient": _assign(r"(?:scalar )?gradient|g"),
    }
    fields, remaining = _extract_named(question, patterns)
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Provide only old weight, learning rate, and gradient.")
    missing = [name for name in ("weight", "rate", "gradient") if name not in fields]
    if missing:
        raise CalculationError("calculation_missing_input", "Provide old weight, learning rate, and gradient.")
    weight, rate, grad = fields["weight"], fields["rate"], fields["gradient"]
    if rate < 0:
        raise CalculationError("calculation_invalid_input", "Learning rate must be non-negative.")
    with localcontext() as ctx:
        ctx.prec = 36
        step = rate * grad
        updated = weight - step
    return Calculation(
        GRADIENT_ID,
        (GRADIENT_FORMULA,),
        GRADIENT_FORMULA,
        f"{decimal_text(weight)} − {decimal_text(rate)} × {decimal_text(grad)}",
        (
            f"Learning rate × gradient = {decimal_text(step)}.",
            f"{decimal_text(weight)} − {decimal_text(step)} = {decimal_text(updated)}.",
        ),
        updated,
        "",
    )


METRIC_QUOTES = {
    "recall": ("Recall = TP / (TP + FN)", "Recall | TP / (TP + FN) | How many positives were found?"),
    "precision": ("Precision = TP / (TP + FP)", "Precision | TP / (TP + FP) | How reliable are the alarms?"),
    "accuracy": ("Accuracy = (TP + TN) / all", "Accuracy | (TP + TN) / all | What fraction is correct?"),
    "specificity": ("Specificity = TN / (TN + FP)", "Specificity | TN / (TN + FP) | How many negatives were cleared?"),
    "f1": ("F1 score = 2 × Precision × Recall / (Precision + Recall)", "F1 score | harmonic mean of precision and recall | Balance of the two"),
}
OUT_OF = re.compile(rf"(?<![\w.])(?P<num>{NUMBER})\s+(?:out\s+of|of)\s+(?P<den>{NUMBER})(?!\w|[.,]\d)", re.I)


def _requested_metric(question):
    explicit = re.findall(
        r"\b(?:calculate|compute|evaluate|find|determine|what(?:'s| is)\s+(?:the\s+)?)\s*(?:the\s+)?"
        r"(recall|sensitivity|precision|accuracy|specificity|f1(?:\s*[- ]?score)?)\b",
        question,
        re.I,
    )
    hits = explicit or re.findall(r"\b(recall|sensitivity|precision|accuracy|specificity|f1(?:\s*[- ]?score)?)\b", question, re.I)
    normalized = []
    for item in hits:
        low = item.lower()
        key = "f1" if low.startswith("f1") else ("recall" if low == "sensitivity" else low)
        if key not in normalized:
            normalized.append(key)
    if len(normalized) != 1:
        raise CalculationError("calculation_unsupported")
    return normalized[0]


def classification_metric(question, allowed):
    metric = _requested_metric(question)
    formula, quote = METRIC_QUOTES[metric]
    parent = verified_parent(
        allowed, METRICS_ID, 26, "22", "5.3 Measuring Classification Performance", "table", "Table 5.3.2"
    )
    if quote not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    patterns = {
        "tp": _assign(r"true positives?|tp"),
        "fp": _assign(r"false positives?|fp"),
        "tn": _assign(r"true negatives?|tn"),
        "fn": _assign(r"false negatives?|fn"),
        "total": _assign(r"total(?: cases| examples| transactions| positives| negatives)?|all"),
        "precision": _assign(r"precision"),
        "recall": _assign(r"recall|sensitivity"),
    }
    fields, remaining = _extract_named(question, patterns, extra_strip=(re.compile(r"\bf1\b", re.I),))
    ratio_matches = list(OUT_OF.finditer(remaining))
    if len(ratio_matches) > 1:
        raise CalculationError("calculation_invalid_input", "Provide one set of counts for the requested metric.")
    ratio = None
    if ratio_matches:
        num = parse_decimal(ratio_matches[0]["num"])
        den = parse_decimal(ratio_matches[0]["den"])
        start, end = ratio_matches[0].span()
        remaining = remaining[:start] + " " + remaining[end:]
        ratio = (num, den)
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Name each confusion-matrix count clearly.")
    for key in ("tp", "fp", "tn", "fn", "total"):
        if key in fields and fields[key] < 0:
            raise CalculationError("calculation_invalid_input", "Counts must be non-negative.")

    with localcontext() as ctx:
        ctx.prec = 36
        if metric == "recall":
            if "tp" in fields and "fn" in fields:
                num, den = fields["tp"], fields["tp"] + fields["fn"]
                sub = f"{decimal_text(fields['tp'])} / ({decimal_text(fields['tp'])} + {decimal_text(fields['fn'])})"
            elif "tp" in fields and "total" in fields:
                num, den = fields["tp"], fields["total"]
                sub = f"{decimal_text(num)} / {decimal_text(den)}"
            elif ratio is not None:
                num, den = ratio
                sub = f"{decimal_text(num)} / {decimal_text(den)}"
            else:
                raise CalculationError("calculation_missing_input", "Provide TP and FN (or true positives out of total positives).")
            if num < 0 or den <= 0 or num > den:
                raise CalculationError("calculation_invalid_input", "True positives must be between 0 and total positives, with a positive denominator.")
            raw_val = num / den
        elif metric == "precision":
            if "tp" in fields and "fp" in fields:
                num, den = fields["tp"], fields["tp"] + fields["fp"]
                sub = f"{decimal_text(fields['tp'])} / ({decimal_text(fields['tp'])} + {decimal_text(fields['fp'])})"
            elif ratio is not None:
                num, den = ratio
                sub = f"{decimal_text(num)} / {decimal_text(den)}"
            else:
                raise CalculationError("calculation_missing_input", "Provide TP and FP (or true positives out of flagged positives).")
            if num < 0 or den <= 0 or num > den:
                raise CalculationError("calculation_invalid_input", "True positives must be between 0 and predicted positives, with a positive denominator.")
            raw_val = num / den
        elif metric == "accuracy":
            if all(k in fields for k in ("tp", "tn", "fp", "fn")):
                num = fields["tp"] + fields["tn"]
                den = num + fields["fp"] + fields["fn"]
                sub = (f"({decimal_text(fields['tp'])} + {decimal_text(fields['tn'])}) / "
                       f"({decimal_text(fields['tp'])} + {decimal_text(fields['tn'])} + {decimal_text(fields['fp'])} + {decimal_text(fields['fn'])})")
            elif "tp" in fields and "tn" in fields and "total" in fields:
                num, den = fields["tp"] + fields["tn"], fields["total"]
                sub = f"({decimal_text(fields['tp'])} + {decimal_text(fields['tn'])}) / {decimal_text(den)}"
            elif ratio is not None:
                num, den = ratio
                sub = f"{decimal_text(num)} / {decimal_text(den)}"
            else:
                raise CalculationError("calculation_missing_input", "Provide TP, TN, FP, and FN (or correct predictions out of total).")
            if num < 0 or den <= 0 or num > den:
                raise CalculationError("calculation_invalid_input", "Correct predictions must be between 0 and total cases, with a positive denominator.")
            raw_val = num / den
        elif metric == "specificity":
            if "tn" in fields and "fp" in fields:
                num, den = fields["tn"], fields["tn"] + fields["fp"]
                sub = f"{decimal_text(fields['tn'])} / ({decimal_text(fields['tn'])} + {decimal_text(fields['fp'])})"
            elif ratio is not None:
                num, den = ratio
                sub = f"{decimal_text(num)} / {decimal_text(den)}"
            else:
                raise CalculationError("calculation_missing_input", "Provide TN and FP (or true negatives out of total negatives).")
            if num < 0 or den <= 0 or num > den:
                raise CalculationError("calculation_invalid_input", "True negatives must be between 0 and total negatives, with a positive denominator.")
            raw_val = num / den
        else:  # f1
            if "precision" in fields and "recall" in fields:
                p, r = fields["precision"], fields["recall"]
                if not (0 <= p <= 1 and 0 <= r <= 1) or (p + r) == 0:
                    raise CalculationError("calculation_invalid_input", "Precision and recall must be in [0, 1] and not both zero.")
                raw_val = (Decimal("2") * p * r) / (p + r)
                sub = f"2 × {decimal_text(p)} × {decimal_text(r)} / ({decimal_text(p)} + {decimal_text(r)})"
                num, den = Decimal("2") * p * r, p + r
            elif all(k in fields for k in ("tp", "fp", "fn")):
                tp, fp, fn = fields["tp"], fields["fp"], fields["fn"]
                if (2 * tp + fp + fn) == 0:
                    raise CalculationError("calculation_invalid_input", "Denominator for F1 score must be positive.")
                num, den = Decimal("2") * tp, Decimal("2") * tp + fp + fn
                raw_val = num / den
                sub = f"2 × {decimal_text(tp)} / (2 × {decimal_text(tp)} + {decimal_text(fp)} + {decimal_text(fn)})"
            else:
                raise CalculationError("calculation_missing_input", "Provide precision and recall (or TP, FP, and FN).")
        value = rounded_decimal(raw_val, 4)
        percent = rounded_decimal(raw_val * Decimal("100"), 2)

    return Calculation(
        METRICS_ID,
        (quote,),
        formula,
        sub,
        (f"Divide {decimal_text(num)} by {decimal_text(den)} = {decimal_text(value)} ({decimal_text(percent)}%).",),
        value,
        "",
        percent=percent,
    )


def linear_model_value(question, allowed):
    parent = verified_parent(allowed, LINEAR_ID, 15, "11", "3.1 The Linear Model", "formula", "")
    if parent.get("source", {}).get("formula") != LINEAR_FORMULA or LINEAR_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    patterns = {
        "intercept": _assign(r"intercept"),
        "weight": _assign(r"weight"),
        "feature": _assign(r"feature(?: value)?"),
    }
    fields, remaining = _extract_named(question, patterns)
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Provide only intercept, weight, and feature.")
    if not all(k in fields for k in ("intercept", "weight", "feature")):
        raise CalculationError("calculation_missing_input", "Provide intercept, weight, and feature.")
    intercept, weight, feature = fields["intercept"], fields["weight"], fields["feature"]
    with localcontext() as ctx:
        ctx.prec = 36
        prod = weight * feature
        value = intercept + prod
    return Calculation(
        LINEAR_ID,
        (LINEAR_FORMULA,),
        LINEAR_FORMULA,
        f"{decimal_text(intercept)} + {decimal_text(weight)} × {decimal_text(feature)}",
        (
            f"Weight × feature = {decimal_text(prod)}.",
            f"{decimal_text(intercept)} + {decimal_text(prod)} = {decimal_text(value)}.",
        ),
        value,
        "",
    )


def sigmoid_value(question, allowed):
    parent = verified_parent(allowed, SIGMOID_ID, 20, "16", "4.1 Logistic Regression", "formula", "")
    if parent.get("source", {}).get("formula") != SIGMOID_FORMULA or SIGMOID_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    patterns = {
        "z": re.compile(rf"(?:sigmoid\s*\(\s*(?P<number>{NUMBER})\s*\)|(?<!\w)(?:z|score)\s*(?:=|:|is\b|of\b)?\s*(?P<number2>{NUMBER})(?!\w|[.,]\d))", re.I),
    }
    raw = REFERENCE_LABEL.sub(" ", question)
    if UNSUPPORTED_NUMBER.search(raw):
        raise CalculationError("calculation_invalid_input", "Provide a finite value for z.")
    matches = list(patterns["z"].finditer(raw))
    if len(matches) != 1:
        raise CalculationError("calculation_missing_input" if not matches else "calculation_invalid_input", "Provide a single numeric score z.")
    tok = matches[0]["number"] or matches[0]["number2"]
    z = parse_decimal(tok)
    start, end = matches[0].span()
    if NUMBER_TOKEN.search(raw[:start] + " " + raw[end:]):
        raise CalculationError("calculation_invalid_input", "Provide only one numeric value z.")
    if abs(z) > Decimal("500"):
        raise CalculationError("calculation_invalid_input", "Use z between −500 and 500.")
    with localcontext() as ctx:
        ctx.prec = 36
        exp_neg = (-z).exp()
        val = rounded_decimal(Decimal("1") / (Decimal("1") + exp_neg), 6)
    return Calculation(
        SIGMOID_ID,
        (SIGMOID_FORMULA,),
        SIGMOID_FORMULA,
        f"1 / (1 + e^(−({decimal_text(z)})))",
        (f"Evaluate 1 / (1 + e^({decimal_text(-z)})) = {decimal_text(val)}.",),
        val,
        "",
    )


def odds_log_odds_value(question, allowed):
    parent = verified_parent(allowed, ODDS_ID, 20, "16", "4.1 Logistic Regression", "formula", "")
    if parent.get("source", {}).get("formula") != ODDS_FORMULA or ODDS_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    patterns = {"p": _assign(r"probability|p")}
    fields, remaining = _extract_named(question, patterns)
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Provide only the probability p.")
    if "p" not in fields:
        raise CalculationError("calculation_missing_input", "Provide a probability p strictly between 0 and 1.")
    p = fields["p"]
    if not (Decimal("0") < p < Decimal("1")):
        raise CalculationError("calculation_invalid_input", "Probability p must be strictly between 0 and 1.")
    want_log = bool(re.search(r"\blog[- ]?odds\b", question, re.I))
    with localcontext() as ctx:
        ctx.prec = 36
        odds = p / (Decimal("1") - p)
        if want_log:
            val = rounded_decimal(odds.ln(), 6)
            return Calculation(
                ODDS_ID,
                (ODDS_FORMULA,),
                "log-odds = ln(p / (1 − p))",
                f"ln({decimal_text(p)} / (1 − {decimal_text(p)}))",
                (
                    f"odds = {decimal_text(rounded_decimal(odds, 6))}.",
                    f"ln({decimal_text(rounded_decimal(odds, 6))}) = {decimal_text(val)}.",
                ),
                val,
                "",
            )
        val = rounded_decimal(odds, 6)
        return Calculation(
            ODDS_ID,
            (ODDS_FORMULA,),
            "odds = p / (1 − p)",
            f"{decimal_text(p)} / (1 − {decimal_text(p)})",
            (f"Divide {decimal_text(p)} by {decimal_text(Decimal('1') - p)} = {decimal_text(val)}.",),
            val,
            "",
        )


def rmse_value(question, allowed):
    parent = verified_parent(allowed, RMSE_ID, 18, "14", "3.6 Measuring Regression Quality", "formula", "")
    if parent.get("source", {}).get("formula") != RMSE_FORMULA or RMSE_FORMULA not in parent["text"].splitlines():
        raise CalculationError("calculation_source_unverified")
    patterns = {"mse": _assign(r"mse|mean squared error")}
    fields, remaining = _extract_named(question, patterns)
    if NUMBER_TOKEN.search(remaining):
        raise CalculationError("calculation_invalid_input", "Provide only the MSE value.")
    if "mse" not in fields:
        raise CalculationError("calculation_missing_input", "Provide a non-negative MSE value.")
    mse = fields["mse"]
    if mse < 0:
        raise CalculationError("calculation_invalid_input", "MSE must be non-negative.")
    with localcontext() as ctx:
        ctx.prec = 36
        val = rounded_decimal(mse.sqrt(), 6)
    return Calculation(
        RMSE_ID,
        (RMSE_FORMULA,),
        "RMSE = √MSE",
        f"√{decimal_text(mse)}",
        (f"Square root of {decimal_text(mse)} = {decimal_text(val)}.",),
        val,
        "",
    )


def calculate(intent, question, allowed):
    if intent == "house_price":
        return house_price(question, allowed)
    if intent == "roc_auc_difference":
        return roc_auc_difference(question, allowed)
    if intent == "gradient_update":
        return gradient_update(question, allowed)
    if intent == "classification_metric":
        return classification_metric(question, allowed)
    if intent == "linear_model":
        return linear_model_value(question, allowed)
    if intent == "sigmoid":
        return sigmoid_value(question, allowed)
    if intent == "odds_log_odds":
        return odds_log_odds_value(question, allowed)
    if intent == "rmse":
        return rmse_value(question, allowed)
    raise CalculationError("calculation_unsupported")
