from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.database.session import get_db
from app.models.db import Document, Feedback, Message

router = APIRouter(tags=["analytics"])


class Analytics(BaseModel):
    total_questions: int
    by_category: dict[str, int]
    by_status: dict[str, int]
    retrieval_success_rate: float | None  # answers where >=1 chunk cleared the relevance threshold
    unsupported_rate: float | None  # status == unsupported (couldn't verify)
    out_of_scope_rate: float | None
    citation_coverage: float | None  # answered responses carrying >=1 validated citation
    feedback_total: int
    feedback_helpful: int
    feedback_not_helpful: int
    helpful_rate: float | None
    documents_indexed: int
    documents_failed: int


def _rate(n: int, d: int) -> float | None:
    """None (not 0) when there is no data, so the UI never shows a fabricated 0%."""
    return round(n / d, 4) if d else None


@router.get("/analytics", response_model=Analytics, dependencies=[Depends(require_admin)])
def analytics(db: Session = Depends(get_db)):
    ans = Message.role == "assistant"
    total = db.scalar(select(func.count()).select_from(Message).where(ans)) or 0
    by_cat = dict(db.execute(select(Message.category, func.count()).where(ans).group_by(Message.category)).all())
    by_status = dict(db.execute(select(Message.status, func.count()).where(ans).group_by(Message.status)).all())
    retr = db.scalar(select(func.count()).select_from(Message).where(ans, Message.retrieval_ok.is_(True))) or 0
    answered = by_status.get("answered", 0)
    cited = db.scalar(select(func.count()).select_from(Message).where(ans, Message.status == "answered", Message.has_valid_citation.is_(True))) or 0
    helpful = db.scalar(select(func.count()).select_from(Feedback).where(Feedback.helpful.is_(True))) or 0
    unhelpful = db.scalar(select(func.count()).select_from(Feedback).where(Feedback.helpful.is_(False))) or 0
    docs = dict(db.execute(select(Document.status, func.count()).group_by(Document.status)).all())
    return Analytics(
        total_questions=total,
        by_category={k or "Unknown": v for k, v in by_cat.items()},
        by_status={k or "unknown": v for k, v in by_status.items()},
        retrieval_success_rate=_rate(retr, total),
        unsupported_rate=_rate(by_status.get("unsupported", 0), total),
        out_of_scope_rate=_rate(by_status.get("out_of_scope", 0), total),
        citation_coverage=_rate(cited, answered),
        feedback_total=helpful + unhelpful, feedback_helpful=helpful, feedback_not_helpful=unhelpful,
        helpful_rate=_rate(helpful, helpful + unhelpful),
        documents_indexed=docs.get("indexed", 0), documents_failed=docs.get("failed", 0),
    )
