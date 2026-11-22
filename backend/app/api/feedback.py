from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.db import Feedback, Message

router = APIRouter(tags=["feedback"])


class FeedbackIn(BaseModel):
    message_id: int
    helpful: bool
    comment: str | None = Field(default=None, max_length=500)


class FeedbackOut(BaseModel):
    message_id: int
    helpful: bool


@router.post("/feedback", response_model=FeedbackOut)
def submit_feedback(body: FeedbackIn, db: Session = Depends(get_db)):
    """One vote per answer; voting again replaces the previous vote."""
    msg = db.get(Message, body.message_id)
    if msg is None or msg.role != "assistant":
        raise HTTPException(404, "Answer not found")
    fb = db.scalar(select(Feedback).where(Feedback.message_id == msg.id))
    if fb is None:
        fb = Feedback(message_id=msg.id, helpful=body.helpful)
        db.add(fb)
    fb.helpful, fb.comment = body.helpful, body.comment
    db.commit()
    db.refresh(msg)
    return FeedbackOut(message_id=msg.id, helpful=fb.helpful)
