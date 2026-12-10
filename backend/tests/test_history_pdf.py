import pymupdf

from app.history_pdf import conversation_pdf


def test_long_chat_pdf_wraps_and_preserves_text():
    question = "X" * 700
    answer = {
        "answer": ("Next calculation step. " * 30 + "\n") * 20 + "Final value: η = 0.1",
        "sources": [{"section": "2.3 Optimisation", "page": 17, "type": "figure", "label": "Figure 2.3.1"}],
        "evidence": [["Exact excerpt."]],
    }
    chat = {"title": "<Gradient & notes>", "created_at": "2026-12-09T10:00:00+00:00",
            "turns": [{"question": question, "answer": answer}]}
    with pymupdf.open(stream=conversation_pdf(chat)) as pdf:
        assert len(pdf) > 1
        text = "\n".join(page.get_text() for page in pdf)
        assert text.count("X") == len(question)
        assert " ".join(text.split()).count("Next calculation step.") == 600
        assert "<Gradient & notes>" in text
        assert "Final value: η = 0.1" in text
        assert "PDF page 17" in text and "Figure 2.3.1" in text and "Exact excerpt." in text


def test_chat_pdf_includes_response_timing_when_present():
    answer = {
        "answer": "Overfitting happens when a model fits noise in the training data.",
        "sources": [{"section": "3.3 Overfitting", "page": 16, "type": "text", "label": ""}],
        "evidence": [["Overfitting occurs when a model fits noise."]],
        "pipeline_trace": {
            "total_ms": 3420.5,
            "cached": False,
            "steps": [
                {"stage": "intent", "label": "Understanding question & intent", "ms": 820.0},
                {"stage": "embedding", "label": "Encoding query with MiniLM", "ms": 28.4},
                {"stage": "gemini", "label": "Generating book-grounded answer", "ms": 1890.0},
            ],
        },
    }
    chat = {
        "title": "Overfitting check",
        "created_at": "2026-12-10T10:00:00+00:00",
        "turns": [{"question": "Why does overfitting occur?", "answer": answer}],
    }
    with pymupdf.open(stream=conversation_pdf(chat)) as pdf:
        text = " ".join("\n".join(page.get_text() for page in pdf).split())
        assert "Response timing" in text
        assert "Total: 3.42 s" in text
        assert "Understanding question & intent: 820 ms" in text
        assert "Generating book-grounded answer: 1.89 s" in text
