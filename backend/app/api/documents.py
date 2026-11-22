from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import Services, get_services
from app.core.config import Settings, get_settings
from app.core.security import require_admin
from app.database.session import get_db
from app.models.db import Document
from app.schemas.documents import DocumentOut, IngestRequest, IngestResult
from app.services.ingestion import loaders, pipeline
from app.services.ingestion.loaders import IngestError

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def list_documents(db: Session = Depends(get_db)):
    """Public (read-only) so students can browse the Knowledge Base."""
    return db.scalars(select(Document).order_by(Document.created_at.desc())).all()


@router.post("/upload", response_model=DocumentOut, dependencies=[Depends(require_admin)])
async def upload(file: UploadFile = File(...), title: str | None = Form(None), department: str | None = Form(None),
                 db: Session = Depends(get_db), svc: Services = Depends(get_services),
                 settings: Settings = Depends(get_settings)):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    try:
        return pipeline.ingest_file(db, svc.embedder, svc.store, settings, filename=file.filename or "upload",
                                    data=data, title=title, department=department)
    except IngestError as e:
        raise HTTPException(400, str(e))


@router.post("/ingest", response_model=IngestResult, dependencies=[Depends(require_admin)])
def ingest(req: IngestRequest, db: Session = Depends(get_db), svc: Services = Depends(get_services),
           settings: Settings = Depends(get_settings)):
    docs, errors = [], []
    for url in req.urls:
        try:
            d, e = pipeline.ingest_url(db, svc.embedder, svc.store, settings, url=url, follow_pdfs=req.follow_pdfs,
                                       max_pdfs=req.max_pdfs, department=req.department, force=req.force)
            docs += d
            errors += e
        except IngestError as e:
            errors.append(f"{url}: {e}")
    return IngestResult(documents=docs, errors=errors)


@router.post("/{document_id}/reindex", response_model=DocumentOut, dependencies=[Depends(require_admin)])
def reindex(document_id: int, db: Session = Depends(get_db), svc: Services = Depends(get_services),
            settings: Settings = Depends(get_settings)):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    if not doc.source_url:
        raise HTTPException(400, "Uploaded files can't be re-fetched; delete and upload the updated file instead.")
    try:
        docs, _ = pipeline.ingest_url(db, svc.embedder, svc.store, settings, url=doc.source_url, force=True,
                                      department=doc.department)
    except IngestError as e:
        doc.status, doc.error = "failed", str(e)[:1000]
        db.commit()
        return doc
    return docs[0]


@router.delete("/{document_id}", status_code=204, dependencies=[Depends(require_admin)])
def delete(document_id: int, db: Session = Depends(get_db), svc: Services = Depends(get_services)):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Document not found")
    pipeline.delete_document(db, svc.store, doc)
