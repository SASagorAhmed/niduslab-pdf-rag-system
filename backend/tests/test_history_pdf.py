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
