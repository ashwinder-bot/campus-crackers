from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    source_url: str | None
    filename: str | None
    department: str
    doc_type: str
    publication_date: str | None
    status: str
    error: str | None
    chunk_count: int
    page_count: int | None
    last_indexed: datetime | None
    created_at: datetime


class IngestRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=20)
    follow_pdfs: bool = False
    max_pdfs: int = Field(default=10, ge=0, le=50)
    department: str | None = None
    force: bool = False


class IngestResult(BaseModel):
    documents: list[DocumentOut]
    errors: list[str]
