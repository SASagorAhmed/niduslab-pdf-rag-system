"""Companion UI API. The assessment /ask route is inherited unchanged."""

import re
from time import perf_counter

from fastapi import HTTPException, Request
from pydantic import BaseModel, Field

from app.book_followups import book_followups
from app.book_visuals import attach_book_visuals
from app.cache import BoundedLRU, answer_cache_enabled, cache_key
from app.answer_generator import (
    AnswerResult, GroundedAnswerGenerator, ProviderError, normalize, numbers, source_citation, structured_table_answer,
)
from app.chat_intent import ChatIntent
from app.calculator import SUPPORTED_CALCULATIONS, calculation_intent
from app.conversation_context import ContextTurn, INSUFFICIENT, WINDOW_SIZE, catalog_visual
from app.evidence_evaluation import CURVE_REQUESTS, FIELDS
from app.evidence_sufficiency import required_fields
from app.history_api import attach_history

from app.main import (
    AskRequest, AskResponse, CitationError, create_app, log, project_answer,
    resolve_generator, verified_references,
)
from app.security import attach_production_security
from app.timing import measure, timings
from app.ui_normalization import variants
from app.scenario_reasoning import LABEL, METHOD_METADATA, scenario_answer

FOLLOWUP_INSUFFICIENT = "I couldn't find sufficient information about this in the provided book."
DISPLAY_REQUEST = re.compile(r"^(?:(?:can|could|would) you\s+)?(?:please\s+)?(?:show|display|open)\b", re.I)
SUBSTANTIVE = re.compile(r"\b(?:and|then)\s+(?:explain|predict|calculate|tell|compare|describe|compute)\b|"
                         r"\b(?:if|why|how|what happens|formula for)\b", re.I)


class RelatedTopic(BaseModel):
    title: str
    source_index: int


class SuggestedQuestion(BaseModel):
    question: str
    source_index: int


class EvidenceAnswer(AskResponse):
    book_passages: list[str] = Field(default_factory=list)
    related_topics: list[RelatedTopic] = Field(default_factory=list)
    suggested_questions: list[SuggestedQuestion] = Field(default_factory=list)
    evidence: list[list[str]]


class PipelineStep(BaseModel):
    stage: str
    label: str
    ms: float


class PipelineTrace(BaseModel):
    total_ms: float
    cached: bool = False
    steps: list[PipelineStep] = Field(default_factory=list)


class ConversationAnswer(EvidenceAnswer):
    clarification: str | None = None
    search_interpretation: str | None = None
    insufficient: bool = False
    route: str | None = None
    conversational_reply: str | None = None
    pipeline_trace: PipelineTrace | None = None


_STAGE_META = (
    ("intent_ms", "intent", "Understanding question & intent"),
    ("table_lookup_ms", "table_lookup", "Checking textbook table data"),
    ("embedding_ms", "embedding", "Encoding query with MiniLM"),
    ("retrieval_ms", "retrieval", "Searching ChromaDB textbook index"),
    ("cross_encoder_ms", "cross_encoder", "Reranking top textbook passages"),
    ("evidence_ms", "evidence", "Checking evidence sufficiency"),
    ("calculator_ms", "calculator", "Running verified Python calculation"),
    ("gemini_ms", "gemini", "Generating book-grounded answer"),
    ("verification_ms", "verification", "Verifying exact quotes & citations"),
)


def build_pipeline_trace(values: dict[str, float], started: float, *, cached: bool = False) -> PipelineTrace:
    total_ms = round(max(0.0, (perf_counter() - started) * 1000), 1)
    if cached:
        return PipelineTrace(
            total_ms=total_ms,
            cached=True,
            steps=[PipelineStep(stage="cache", label="Served from verified answer cache", ms=total_ms)],
        )
    steps: list[PipelineStep] = []
    for raw_key, stage, label in _STAGE_META:
        if raw_key not in values:
            continue
        raw_ms = values[raw_key]
        if raw_key == "retrieval_ms":
            # Exclude nested embedding and cross-encoder work so stage durations do not double-count.
            raw_ms = max(0.0, raw_ms - values.get("embedding_ms", 0.0) - values.get("cross_encoder_ms", 0.0))
        steps.append(PipelineStep(stage=stage, label=label, ms=round(max(0.0, raw_ms), 1)))
    return PipelineTrace(total_ms=total_ms, cached=False, steps=steps)


class LocalTurn(BaseModel):
    question: str = Field(max_length=4096)
    answer: str = Field(max_length=4096)
    clarification: str | None = Field(default=None, max_length=400)
    sources: list[dict] = Field(default_factory=list, max_length=10)


class LocalAsk(AskRequest):
    context: list[LocalTurn] = Field(default_factory=list, max_length=WINDOW_SIZE)


def prior_parent_ids_for(context, parents):
    """Resolve verified parent record IDs from a related prior turn across all content types."""
    if not context or not getattr(context, "sources", None):
        return ()
    context_words = set(re.findall(r"[^\W_]+", f"{context.question} {context.assistant}".casefold()))
    resolved = []
    for ref in context.sources:
        if not isinstance(ref, dict):
            continue
        matches = [
            (pid, parent) for pid, parent in parents.items()
            if parent["section"] == ref.get("section")
            and parent["pdf_page"] == ref.get("page")
            and parent["citation_type"] == ref.get("type")
            and parent["label"] == ref.get("label")
        ]
        if not matches:
            continue
        if len(matches) == 1:
            pid = matches[0][0]
            if pid not in resolved:
                resolved.append(pid)
            continue
        ranked = sorted(
            matches,
            key=lambda item: len(context_words & set(re.findall(r"[^\W_]+", item[1]["text"].casefold()))),
            reverse=True,
        )
        for pid, _ in ranked[:2]:
            if pid not in resolved:
                resolved.append(pid)
    return tuple(resolved[:3])


def original_visual(identifier, parents):
    parent = parents[identifier]
    caption = normalize(parent["source"].get("caption", ""))
    if not caption or caption not in normalize(parent["text"]):
        return None
    return AnswerResult(
        caption, [source_citation(identifier, parent)], "answered", False,
        verified_quotes=({"source_id": identifier, "quote": caption},),
    )


def create_ui_app(**options):
    options.setdefault("attach_security", False)
    application = create_app(**options)
    ui_answer_cache = BoundedLRU(128)

    def answer_question(body: AskRequest, request: Request, history=()):
        started = perf_counter()
        history = tuple(history[-WINDOW_SIZE:])
        use_cache = not history and answer_cache_enabled()
        key = cache_key(body.question) if use_cache else None
        if key is not None:
            cached = ui_answer_cache.get(key)
            if cached is not None:
                cached_answer, cached_figures = cached
                log.info("ui_answer_cache=hit")
                copied = cached_answer.model_copy(deep=True)
                copied.pipeline_trace = build_pipeline_trace({}, started, cached=True)
                return copied, [dict(item) for item in cached_figures]
        generator = resolve_generator(request.app)
        values = {}
        token = timings.set(values)
        try:
            parents = generator.retriever.parents
            hints = variants(body.question, generator.query_understanding)
            t_table = perf_counter()
            exact_table = structured_table_answer(body.question, parents)
            if exact_table is not None:
                values["table_lookup_ms"] = (perf_counter() - t_table) * 1000
            intent = calculation_intent(body.question)
            standalone_detail_request = (
                not history and exact_table is None and intent is None
                and isinstance(generator, GroundedAnswerGenerator)
                and (
                    bool(required_fields(body.question))
                    or any(re.search(req, body.question, re.I) for req, _ in (*FIELDS.values(), *CURVE_REQUESTS.values()))
                )
            )
            if standalone_detail_request:
                _, detail_failure = generator.evidence_plan(body.question, None, expand_search=True)
                if detail_failure == "requested_detail_unsupported":
                    return ConversationAnswer(
                        answer=INSUFFICIENT, sources=[], evidence=[], insufficient=True, route="BOOK_RELATED",
                        pipeline_trace=build_pipeline_trace(values, started),
                    ), []
            if not history and (exact_table is not None or intent in SUPPORTED_CALCULATIONS):
                decision = ChatIntent(route="BOOK_RELATED", book_query=body.question)
            else:
                try:
                    with measure("intent_ms"):
                        decision = generator.gemini.decide_intent(body.question, history, normalization_hints=hints)
                except ProviderError:
                    if exact_table is None and (history or intent not in SUPPORTED_CALCULATIONS):
                        raise
                    decision = ChatIntent(route="BOOK_RELATED", book_query=body.question)
            pending = bool(history and history[-1].clarification)
            route = decision.route
            if route == "GENERAL":
                general_reply = ConversationAnswer(
                    answer=decision.social_response, sources=[], evidence=[], route=route,
                    pipeline_trace=build_pipeline_trace(values, started),
                )
                if key is not None:
                    ui_answer_cache.set(key, (general_reply.model_copy(deep=True), []))
                return general_reply, []
            if route == "CLARIFICATION_REQUIRED":
                if pending and (decision.continues_pending or decision.clarification == history[-1].clarification):
                    return ConversationAnswer(
                        answer=FOLLOWUP_INSUFFICIENT, sources=[], evidence=[], route=route, insufficient=True,
                        pipeline_trace=build_pipeline_trace(values, started),
                    ), []
                return ConversationAnswer(
                    answer=decision.clarification, sources=[], evidence=[],
                    route=route, clarification=decision.clarification,
                    pipeline_trace=build_pipeline_trace(values, started),
                ), []

            query = body.question if intent in SUPPORTED_CALCULATIONS else decision.book_query
            context = history[decision.context_turn - 1] if decision.context_turn and decision.context_turn <= len(history) else None
            result = exact_table
            scenario = decision.scenario_method
            if result is None and scenario and (intent not in SUPPORTED_CALCULATIONS
                             or (intent == scenario and context)):
                page, _, section, kind, label = METHOD_METADATA[scenario]
                matching = {"section": section, "page": page, "type": kind, "label": label}
                prior = []
                if context:
                    for turn in reversed(history[:decision.context_turn]):
                        if matching not in turn.sources and not (
                            scenario == "house_price" and calculation_intent(turn.question) == "house_price"
                        ):
                            break
                        prior.append(turn.question)
                    prior.reverse()
                if pending:
                    prior.append(history[-1].question)
                solved = scenario_answer(scenario, body.question, prior, parents)
                if solved:
                    result, applied_query = solved
                    query = applied_query or query
                else:
                    result = AnswerResult("", [], "calculation_unsupported", False)
            if result is None and context and intent is None:
                visual_labels = {ref["label"] for ref in context.sources if ref["type"] in {"figure", "table"}}
                if len(visual_labels) == 1 and not decision.visual_label and not LABEL.search(query):
                    query = f"{query.rstrip()} Reference: {next(iter(visual_labels))}."
            if result is None and calculation_intent(query) in SUPPORTED_CALCULATIONS and query != body.question:
                supplied = numbers(body.question)
                if pending:
                    supplied |= numbers(history[-1].question)
                if not numbers(query) <= supplied:
                    query = body.question
            if result is None and DISPLAY_REQUEST.search(query) and SUBSTANTIVE.search(body.question) and not SUBSTANTIVE.search(query):
                query = body.question
            try:
                generator.retriever.embedder.input_lengths([query])
            except ValueError:
                raise HTTPException(422, "The search question exceeds the 256-word-piece limit.") from None
            display_only = (DISPLAY_REQUEST.search(query) and
                            (DISPLAY_REQUEST.search(body.question) or pending or LABEL.fullmatch(body.question.strip(" .?!"))) and
                            not SUBSTANTIVE.search(body.question) and not SUBSTANTIVE.search(query))
            if result is None and intent is None and calculation_intent(query) is None and display_only:
                label = decision.visual_label
                named = label and (label.casefold() in body.question.casefold() or any(
                    ref["label"] == label for turn in history for ref in turn.sources))
                identifier = (catalog_visual(parents, label.split()[0].lower(), label) if named else
                              catalog_visual(parents, decision.visual_kind, decision.visual_topic) if decision.visual_kind else None)
                if identifier:
                    result = original_visual(identifier, parents)
            if result is None:
                prior_ids = prior_parent_ids_for(context, parents) if context else ()
                answer_kwargs = {"expand_search": True, "conversation": (body.question, history)}
                if prior_ids:
                    answer_kwargs["prior_parent_ids"] = prior_ids
                result = generator.answer(query, **answer_kwargs)
            with measure("verification_ms"):
                response = project_answer(result, parents)
                insufficient = result.status not in {"answered", "calculation_missing_input", "calculation_invalid_input"}
                if scenario and pending and result.status == "calculation_missing_input":
                    return ConversationAnswer(
                        answer=FOLLOWUP_INSUFFICIENT, sources=[], evidence=[],
                        insufficient=True, route=route, conversational_reply=decision.social_response,
                        pipeline_trace=build_pipeline_trace(values, started),
                    ), []
                if insufficient:
                    clarification = decision.incomplete_question if not pending and result.status == "no_qualifying_parent" else None
                    fallback = FOLLOWUP_INSUFFICIENT if context or pending or scenario else INSUFFICIENT
                    return ConversationAnswer(
                        answer=clarification or fallback, sources=[], evidence=[],
                        clarification=clarification, insufficient=not clarification,
                        route=route, conversational_reply=decision.social_response,
                        pipeline_trace=build_pipeline_trace(values, started),
                    ), []
                by_source = {}
                references = verified_references(result, parents) if response.sources else ()
                for ref in references:
                    key_ref = (ref.section, ref.page, ref.type, ref.label)
                    by_source.setdefault(key_ref, {}).update(dict.fromkeys(ref.supporting_quotes))
                followups = book_followups(query, result, references, parents, response.sources)
                if references and not followups.get("book_passages"):
                    followups["book_passages"] = list(dict.fromkeys(quote for ref in references for quote in ref.supporting_quotes))
            answer = ConversationAnswer(
                **response.model_dump(),
                **followups, route=route, conversational_reply=decision.social_response,
                clarification=response.answer if scenario and result.status == "calculation_missing_input" and not pending else None,
                search_interpretation=query if query != body.question else None,
                evidence=[list(by_source[(s.section, s.page, s.type, s.label)]) for s in response.sources],
                pipeline_trace=build_pipeline_trace(values, started),
            )
            figures = {}
            for ref in references:
                if ref.type == "figure":
                    figures[ref.label] = {
                        "figure_number": ref.label.removeprefix("Figure "),
                        "caption": parents[ref.source_id]["source"]["caption"],
                        "pdf_page": ref.page,
                        "asset_reference": f"/reference/Machine_Learning_Essentials.pdf#page={ref.page}",
                    }
            figures_list = list(figures.values())
            if key is not None:
                ui_answer_cache.set(key, (answer.model_copy(deep=True), [dict(item) for item in figures_list]))
            return answer, figures_list
        except ProviderError as exc:
            if exc.daily_quota:
                raise HTTPException(502, "Today's Gemini daily quota has been reached. Please try again after the quota resets.") from None
            raise HTTPException(502, "The conversation provider could not determine how to respond.") from None
        except CitationError:
            log.warning("UI answer rejected by citation validation (%s)", getattr(locals().get("result"), "status", "projection"))
            raise HTTPException(502, "The answer could not be verified.") from None
        except HTTPException:
            raise
        except Exception as exc:
            log.error("UI answer failed (%s)", type(exc).__name__)
            if "retrieval_ms" in values and "evidence_ms" not in values:
                raise HTTPException(503, "The local retrieval service is temporarily unavailable.") from None
            raise HTTPException(500, "The question could not be processed.") from None
        finally:
            timings.reset(token)

    @application.post("/ui/ask", response_model=ConversationAnswer)
    def ask_with_evidence(body: LocalAsk, request: Request) -> ConversationAnswer:
        history = tuple(
            ContextTurn(turn.question, sources=tuple(turn.sources), clarification=turn.clarification, assistant=turn.answer)
            for turn in body.context
        )
        return answer_question(body, request, history)[0]

    attach_history(application, answer_question)
    attach_book_visuals(application)
    attach_production_security(application)
    return application


app = create_ui_app()
