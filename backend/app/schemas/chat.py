from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "Academics", "Examination", "Fees & Finance", "Hostel", "Attendance",
    "University Policies", "Registrar", "IT Support", "General",
]
AnswerStatus = Literal["answered", "unsupported", "out_of_scope", "validation_failed"]


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: int | None = None
    category: Category | None = None  # optional hint from the UI sidebar
    prompt_version: Literal["v0", "v1", "v2"] | None = None


class Citation(BaseModel):
    id: str  # "S1"
    document_id: int | None = None
    title: str
    url: str | None = None
    page: int | None = None
    snippet: str
    score: float


class ChatResponse(BaseModel):
    conversation_id: int
    message_id: int
    answer: str
    citations: list[Citation]
    category: Category
    status: AnswerStatus
    top_score: float | None
    prompt_version: str
    warnings: list[str] = []
