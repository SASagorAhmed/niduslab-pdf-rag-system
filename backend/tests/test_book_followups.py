from types import SimpleNamespace
from unittest.mock import Mock

from app.answer_generator import GroundedAnswerGenerator
from app.book_followups import book_followups
from app.query_understanding import QueryUnderstanding
from app.ui_normalization import variants


def test_optional_sections_use_only_cited_book_terms_and_skip_repeats():
    source = SimpleNamespace(section="3.3", page=16, type="text", label="", source_id="p",
                             supporting_quotes=("Definition 3.3.1 (Overfitting). It hurts generalisation.",))
    parents = {
        "p": {"text": source.supporting_quotes[0]},
        "other": {"text": "Definition 2.1.1 (Probability). An unrelated term."},
    }
    result = SimpleNamespace(status="answered", answer="Overfitting hurts generalisation.", calculation=None)
    sections = book_followups("Why does performance fall on new data?", result, [source], parents, [source])
    assert sections["book_passages"] == list(source.supporting_quotes)
    assert sections["related_topics"] == [{"title": "Overfitting", "source_index": 0}]
    assert sections["suggested_questions"][0]["question"] == "How does the book explain Overfitting?"
    assert not book_followups("What is overfitting?", result, [source], parents, [source])["suggested_questions"]
    assert book_followups("Unknown", result, [], parents, []) == {}


def test_query_spelling_allowlist_preserves_constraints_and_language():
    understanding = QueryUnderstanding({"p": {"text": "Definition 1.1.1 (Machine learning)."}})
    assert variants("wht is ml", understanding) == ("what is machine learning (ML)",)
    assert not variants("What is machine language?", understanding)
    assert not variants("What is not machne learning at 0.6?", understanding)


def test_rejects_unlisted_provider_rewrite_and_keeps_original():
    portal = Mock()
    portal.choose_query.return_value = "What is machine language?"
    app = GroundedAnswerGenerator(Mock(parents={"p": {"text": "Definition 1.1.1 (Machine learning)."}}), portal)
    app.evidence_plan = Mock(return_value=((), "no_qualifying_parent"))
    result = app.answer("wht is ml", allow_normalization=True)
    assert result.status == "no_qualifying_parent"
    app.evidence_plan.assert_called_once_with("wht is ml", None)
    portal.generate.assert_not_called()

def test_bare_ml_checks_gemini_before_chunk_search():
    portal = Mock()
    app = GroundedAnswerGenerator(Mock(parents={"p": {"text": "Definition 1.1.1 (Machine learning)."}}), portal)
    events = []
    candidate = "What is machine learning (ML)?"
    def approve(question, candidates):
        events.append(("gemini", question, candidates))
        return candidate
    def retrieve(question, intent):
        events.append(("search", question))
        return (), "requested_detail_unsupported"
    portal.choose_query.side_effect = approve
    app.evidence_plan = retrieve
    app.answer("ml", allow_normalization=True)
    assert events == [("gemini", "ml", (candidate,)), ("search", candidate)]
