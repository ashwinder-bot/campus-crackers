from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import Services, get_services
from app.core.config import get_settings
from app.database.session import get_db
from app.models.db import Conversation, Message
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: Session = Depends(get_db), svc: Services = Depends(get_services)):
    if svc.pipeline is None:
        raise HTTPException(503, f"{get_settings().key_env_name} is not configured; the assistant cannot answer yet.")
    if req.conversation_id is not None:
        conv = db.get(Conversation, req.conversation_id)
        if not conv:
            raise HTTPException(404, "Conversation not found")
    else:
        conv = Conversation(title=req.question[:60])
        db.add(conv)
        db.flush()
    # Only prior *student questions* are passed on; old assistant answers must never override documents.
    history = [m.content for m in conv.messages if m.role == "user"][-4:]
    try:
        result = svc.pipeline.answer(db, req.question, history, req.category, req.prompt_version)
    except Exception as e:  # upstream (OpenAI/Chroma) failure
        db.rollback()
        raise HTTPException(502, f"Upstream failure while answering: {type(e).__name__}") from e
    db.add(Message(conversation_id=conv.id, role="user", content=req.question))
    msg = Message(
        conversation_id=conv.id, role="assistant", content=result.answer, category=result.category,
        status=result.status, top_score=result.top_score, prompt_version=result.prompt_version,
        citations=[c.model_dump() for c in result.citations], warnings=result.warnings,
        has_valid_citation=bool(result.citations), retrieval_ok=result.retrieval_ok,
    )
    db.add(msg)
    db.commit()
    return ChatResponse(conversation_id=conv.id, message_id=msg.id, answer=result.answer, citations=result.citations,
                        category=result.category, status=result.status, top_score=result.top_score,
                        prompt_version=result.prompt_version, warnings=result.warnings)
