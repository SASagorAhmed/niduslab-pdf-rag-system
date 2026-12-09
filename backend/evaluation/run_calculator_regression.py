"""Offline Phase 10 regression against the unchanged transcription-v2 corpus."""

import json
import shutil
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

from app.answer_generator import GroundedAnswerGenerator, UNKNOWN
from app.config import CHROMA_DIR, REFERENCE_PDF
from app.cross_encoder import load
from app.embeddings import file_sha256
from app.evidence_audit_8_2 import load_cases
from app.retrieval_evaluation import fingerprint
from app.retrieval_experiment import LexicalIndex, retrieve_cross_reranked
from app.retriever import open_retriever

EXPECTED = {"W01": ("179.5", 16, "12", "formula", ""), "P09": ("0.09", 27, "23", "figure", "Figure 5.3.1")}
UNSUPPORTED = {"O05", "O08", "H01", "J02"}


class OfflineOnly:
    def generate(self, *args, **kwargs):
        raise AssertionError("The calculator regression must not call Gemini.")


def run():
    saved = fingerprint()
    pdf_hash = file_sha256(REFERENCE_PDF)
    rows = []
    cases = {r["id"]: r["question"] for r in load_cases()}
    with pymupdf.open(REFERENCE_PDF) as pdf, TemporaryDirectory() as temporary:
        copy = Path(temporary) / "i"
        shutil.copytree(CHROMA_DIR, copy)
        with open_retriever(copy) as retriever:
            cross = load()
            lexical = LexicalIndex(retriever.segments.values())

            def ranker(question):
                return retrieve_cross_reranked(retriever, cross, lexical, question)

            for mode, rerank in (("hybrid", None), ("cross_encoder_12", ranker)):
                generator = GroundedAnswerGenerator(retriever, OfflineOnly(), rerank)
                for case_id in sorted(EXPECTED.keys() | UNSUPPORTED):
                    question = cases[case_id]
                    result = generator.answer(question)
                    assert not result.gemini_called
                    if case_id in EXPECTED:
                        value, page, printed, kind, label = EXPECTED[case_id]
                        assert result.status == "answered" and result.calculation["value"] == value
                        citation, = result.sources
                        assert (citation["page"], citation["printed_page_label"],
                                citation["type"], citation["label"]) == (page, printed, kind, label)
                        assert pdf[page - 1].get_label() == printed
                        assert result.answer.endswith("AUC units.") if case_id == "P09" else "$179,500" in result.answer
                        for q in result.verified_quotes:
                            source = retriever.parents[q["source_id"]]
                            assert q["quote"] in source["text"] and citation["section"] == source["section"]
                    else:
                        assert result.answer == UNKNOWN and not result.sources and result.calculation is None
                    rows.append({"id": case_id, "mode": mode, "question": question, **asdict(result)})
    assert fingerprint() == saved and file_sha256(REFERENCE_PDF) == pdf_hash
    return {
        "corpus": "transcription-v2", "arithmetic": "Decimal", "rows": rows,
        "required_calculations_passed": sum(row["status"] == "answered" for row in rows),
        "unsupported_cases_blocked": sum(row["id"] in UNSUPPORTED for row in rows),
        "gemini_calls": 0, "source_assets_unchanged": True,
    }


if __name__ == "__main__":
    result = run()
    Path("evaluation/calculator_report.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print({key: value for key, value in result.items() if key != "rows"})
