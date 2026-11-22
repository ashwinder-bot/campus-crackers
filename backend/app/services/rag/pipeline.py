import json
import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.db import Document
from app.prompts import build_user_message, format_context, get_prompt
from app.schemas.chat import Citation
from app.services.generation.llm import LLM
from app.services.generation.validator import (
    Validation, detect_conflict, strip_invalid_markers, validate_answer,
)
from app.services.retrieval.classifier import classify, detect_injection, has_domain_signal
from app.services.retrieval.retriever import Retriever, RetrievalResult, rewrite_query

# Which indexed department page to point at, per category (only used if such a doc is indexed).
_POINTER_DEPT = {
    "Examination": "Examination Department", "Attendance": "Registrar Office", "Registrar": "Registrar Office",
    "Academics": "Registrar Office", "University Policies": "Registrar Office",
    "Hostel": "Hostel Office", "Fees & Finance": "Finance Office",
}

OUT_OF_SCOPE_MSG = ("I'm Campus Crackers, a helpdesk assistant for Bennett University, so I can only help with "
                    "university-related questions such as academics, examinations, fees, hostel and policies.")
UNSUPPORTED_MSG = ("I couldn't verify this from the available official university documents. "
                   "I don't want to give you incorrect information.")
VALIDATION_FAILED_MSG = ("I found related university documents, but I couldn't confirm the details in my draft answer "
                         "against them, so I'm not going to risk giving you incorrect information.")


@dataclass
class RagResult:
    answer: str
    status: str  # answered | unsupported | out_of_scope | validation_failed
    category: str
    citations: list[Citation] = field(default_factory=list)
    top_score: float | None = None
    prompt_version: str = ""
    warnings: list[str] = field(default_factory=list)
    # diagnostics for evaluation
    rewritten_query: str = ""
    retrieved: list = field(default_factory=list)
    raw_answer: str = ""
    validation: Validation | None = None
    declared_unanswerable: bool = False
    llm_called: bool = False
    retrieval_ok: bool = False
    relevant: list = field(default_factory=list)  # chunks that passed the (possibly raised) relevance floor
    gate_failure: str | None = None  # what the validator would reject, even when enforce=False


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 3}


def best_snippet(chunk_text: str, answer: str, limit: int = 240) -> str:
    """The sentence of the cited chunk that best supports the answer (not just the chunk's first words),
    so the source card shows the evidence. Falls back to the start of the chunk if nothing overlaps."""
    flat = " ".join(chunk_text.split())
    aw = _words(answer)
    best, score = flat, 0
    for sent in re.split(r"(?<=[.!?])\s+", flat):
        sc = len(aw & _words(sent))
        if sc > score:
            best, score = sent, sc
    return best[:limit]


def _pointer(db: Session, category: str) -> str:
    """Pointer to an indexed official page for the relevant department, or ''."""
    dept = _POINTER_DEPT.get(category)
    if not dept:
        return ""
    doc = db.scalar(select(Document).where(Document.department == dept, Document.doc_type == "webpage",
                                           Document.status == "indexed", Document.source_url.is_not(None)))
    if not doc:
        return ""
    return f"\n\nYou can check with the **{dept}**: [{doc.title}]({doc.source_url})"


def _parse(raw: str, json_output: bool) -> tuple[str, list[str], bool, bool]:
    """-> (answer, declared_citations, answerable, contradiction)"""
    if not json_output:
        return raw.strip(), [], True, False
    try:
        m = re.search(r"\{.*\}", raw, re.S)
        d = json.loads(m.group(0) if m else raw)
        return (str(d.get("answer", "")).strip(), [str(c) for c in d.get("citations", []) or []],
                bool(d.get("answerable", True)), bool(d.get("contradiction", False)))
    except (json.JSONDecodeError, AttributeError):
        return raw.strip(), [], True, False  # unparseable → treated as free text, validated as usual


class RagPipeline:
    def __init__(self, settings: Settings, retriever: Retriever, llm: LLM):
        self.settings, self.retriever, self.llm = settings, retriever, llm

    def answer(self, db: Session, question: str, history: list[str] | None = None,
               category_hint: str | None = None, prompt_version: str | None = None,
               enforce: bool = True, where: dict | None = None) -> RagResult:
        history = history or []
        version = prompt_version or self.settings.prompt_version
        prompt = get_prompt(version)
        category = category_hint or classify(question)
        injection = detect_injection(question)
        res = RagResult(answer="", status="unsupported", category=category, prompt_version=version)
        if injection:
            res.warnings.append("possible_prompt_injection")

        rq = rewrite_query(question, history, self.llm if history else None)
        retrieval: RetrievalResult = self.retriever.retrieve(rq, category, where)
        res.rewritten_query, res.retrieved, res.top_score = rq, retrieval.chunks, retrieval.best_score
        relevant = retrieval.relevant
        if category == "General" and not has_domain_signal(question):
            # No university signal in the question: demand a clearly higher match than the normal floor.
            floor = self.settings.relevance_threshold + self.settings.offtopic_margin
            relevant = [c for c in relevant if c.score >= floor]
        res.retrieval_ok, res.relevant = bool(relevant), relevant

        # Gate 1 (no LLM): nothing relevant retrieved → deterministic refusal.
        if not relevant:
            off_topic = injection or (not has_domain_signal(question) and category == "General")
            if off_topic:
                res.status, res.answer = "out_of_scope", OUT_OF_SCOPE_MSG
            else:
                res.status, res.answer = "unsupported", UNSUPPORTED_MSG + _pointer(db, category)
            return res

        sources = [(f"S{i}", c) for i, c in enumerate(relevant, 1)]
        by_id = dict(sources)
        notes = []
        conflict = detect_conflict(question, relevant)
        if conflict:
            notes.append("Possible conflicting percentages across documents: " + ", ".join(f"{p}%" for p in conflict)
                         + ". Verify carefully and report all versions.")
            res.warnings.append("possible_conflict")
        context = format_context(sources)
        user = build_user_message(question, category, context, history, notes)

        raw = self.llm.complete(prompt.SYSTEM, user, json_mode=prompt.JSON_OUTPUT)
        res.llm_called, res.raw_answer = True, raw
        answer, declared, answerable, contradiction = _parse(raw, prompt.JSON_OUTPUT)
        res.declared_unanswerable = not answerable
        if contradiction and "possible_conflict" not in res.warnings:
            res.warnings.append("model_flagged_contradiction")

        ctx_text = "\n".join(c.text for _, c in sources)
        v = validate_answer(answer, declared, set(by_id), ctx_text)
        res.validation = v
        answer = strip_invalid_markers(answer, set(by_id))
        if v.invalid_ids:
            res.warnings.append("invalid_citations_removed:" + ",".join(v.invalid_ids))
        res.answer = answer

        # Gate 2: model itself says it cannot verify → unsupported (no citations shown).
        if not answerable or (v.says_unverified and not v.has_valid_citation):
            res.status = "unsupported"
            res.answer = (answer or UNSUPPORTED_MSG) + (_pointer(db, category) if "check with the" not in answer else "")
            return res

        # Gate 3: validator (the LLM is not trusted).
        if not v.numbers_ok:
            res.gate_failure = "unsupported_numbers"
        elif not v.has_valid_citation:
            res.gate_failure = "no_valid_citation"
        if enforce and res.gate_failure:
            res.warnings.append(f"unsupported_numbers:{','.join(v.unsupported_numbers)}" if res.gate_failure == "unsupported_numbers" else "no_valid_citation")
            res.status, res.answer = "validation_failed", VALIDATION_FAILED_MSG + _pointer(db, category)
            return res

        res.status = "answered"
        res.citations = [
            Citation(id=sid, document_id=by_id[sid].document_id, title=str(by_id[sid].metadata.get("title", "Untitled")),
                     url=by_id[sid].metadata.get("source_url"), page=by_id[sid].metadata.get("page"),
                     snippet=best_snippet(by_id[sid].text, answer), score=round(by_id[sid].score, 4))
            for sid in v.cited_ids
        ]
        return res
