import os

import pytest

from app.answer_generator import open_gemini, verified_answer


@pytest.mark.skipif(os.environ.get("RUN_GEMINI_LIVE") != "1", reason="explicit opt-in to call Gemini")
def test_live_sdk_grounded_structured_reply():
    source = {"text": "The minimum is a red star at the coordinate (0, 0).",
              "pdf_page": 13, "printed_page_label": "9", "section": "2.3 Optimisation",
              "citation_type": "figure", "label": "Figure 2.3.1"}
    with open_gemini() as gemini:
        raw = gemini.generate("What symbol marks the minimum?",
                              [{"source_id": "test-source", "text": source["text"], "manual_review": []}])
    result = verified_answer(raw, "What symbol marks the minimum?", {"test-source": source}, 0)
    assert result.status == "answered" and "star" in result.answer.lower()
    assert result.sources[0]["label"] == "Figure 2.3.1"
