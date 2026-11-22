import hashlib
import logging
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.db import Document
from app.services.embeddings.embedder import Embedder
from app.services.ingestion import loaders
from app.services.ingestion.chunking import PageText, chunk_pages
from app.services.ingestion.loaders import IngestError
from app.services.retrieval.vectorstore import VectorStore

log = logging.getLogger(__name__)

# Department is inferred ONLY from explicit URL keywords; otherwise "General" (never guessed).
_DEPT_HINTS = [
    ("examination", "Examination Department"),
    ("registrar", "Registrar Office"),
    ("hostel", "Hostel Office"),
    ("fee", "Finance Office"),
    ("admission", "Admissions"),
]


def infer_department(url: str | None, title: str = "") -> str:
    hay = f"{url or ''} {title}".lower()
    for key, dept in _DEPT_HINTS:
        if key in hay:
            return dept
    return "General"


def _hash(pages: list[PageText]) -> str:
    return hashlib.sha256("\n".join(p.text for p in pages).encode()).hexdigest()


def index_document(
    db: Session, embedder: Embedder, store: VectorStore, settings: Settings, *,
    title: str, pages: list[PageText], doc_type: str, source_url: str | None = None,
    filename: str | None = None, department: str | None = None,
    publication_date: str | None = None, force: bool = False,
) -> Document:
    """Create or update a Document row and (re)index its chunks in Chroma."""
    doc = None
    if source_url:
        doc = db.scalar(select(Document).where(Document.source_url == source_url))
    elif filename:
        doc = db.scalar(select(Document).where(Document.filename == filename, Document.source_url.is_(None)))
    new_hash = _hash(pages)
    if doc and doc.status == "indexed" and doc.content_hash == new_hash and not force:
        return doc  # unchanged
    if doc is None:
        doc = Document(title=title, doc_type=doc_type)
        db.add(doc)
    doc.title, doc.doc_type, doc.source_url, doc.filename = title, doc_type, source_url, filename
    doc.department = department or infer_department(source_url, title)
    doc.publication_date = publication_date
    doc.status, doc.error = "pending", None
    db.flush()
    try:
        store.delete_document(doc.id)
        chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            raise IngestError("No text chunks produced.")
        now = datetime.now(timezone.utc)
        vectors = embedder.embed([c.text for c in chunks])
        store.add_chunks(doc.id, chunks, vectors, {
            "title": title, "source_url": source_url, "filename": filename,
            "department": doc.department, "doc_type": doc_type,
            "publication_date": publication_date, "last_indexed": now.isoformat(),
        })
        doc.content_hash, doc.chunk_count, doc.last_indexed = new_hash, len(chunks), now
        doc.page_count = len([p for p in pages if p.page]) or None
        doc.status = "indexed"
    except Exception as e:
        log.exception("Indexing failed for %s", title)
        store.delete_document(doc.id)
        doc.status, doc.error, doc.chunk_count = "failed", str(e)[:1000], 0
    db.commit()
    return doc


def detect_type(filename: str, data: bytes) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext == "pdf" and data[:5] == b"%PDF-":
        return "pdf"
    if ext == "docx" and data[:2] == b"PK":
        return "docx"
    if ext == "txt" and b"\x00" not in data[:4096]:
        return "txt"
    raise IngestError("Only valid PDF, DOCX and TXT files are accepted.")


def ingest_file(db, embedder, store, settings, *, filename: str, data: bytes,
                title: str | None = None, department: str | None = None) -> Document:
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise IngestError(f"File exceeds {settings.max_upload_mb} MB limit.")
    kind = detect_type(filename, data)
    pages = {"pdf": loaders.load_pdf, "docx": loaders.load_docx, "txt": loaders.load_txt}[kind](data)
    safe = re.sub(r"[^\w.\- ]", "_", filename)[:200]
    return index_document(db, embedder, store, settings, title=title or safe.rsplit(".", 1)[0],
                          pages=pages, doc_type=kind, filename=safe, department=department)


def ingest_url(db, embedder, store, settings, *, url: str, follow_pdfs: bool = False,
               max_pdfs: int = 10, department: str | None = None, force: bool = False,
               client=None) -> tuple[list[Document], list[str]]:
    docs: list[Document] = []
    errors: list[str] = []
    data, ctype = loaders.fetch(url, settings.allowed_hosts, client)
    if urlparse(url).path.lower().endswith(".pdf") or "pdf" in ctype.lower():
        pages = loaders.load_pdf(data)
        title = urlparse(url).path.rsplit("/", 1)[-1]
        docs.append(index_document(db, embedder, store, settings, title=title, pages=pages,
                                   doc_type="pdf", source_url=url, department=department, force=force))
        return docs, errors
    page = loaders.parse_html(data.decode("utf-8", errors="replace"), url)
    docs.append(index_document(db, embedder, store, settings, title=page.title,
                               pages=[PageText(page.text, None)], doc_type="webpage",
                               source_url=url, department=department, force=force))
    if follow_pdfs:
        parent_dept = department or docs[0].department
        for pdf_url, pdf_title in page.pdf_links[:max_pdfs]:
            try:
                pdata, _ = loaders.fetch(pdf_url, settings.allowed_hosts, client)
                docs.append(index_document(db, embedder, store, settings, title=pdf_title,
                                           pages=loaders.load_pdf(pdata), doc_type="pdf",
                                           source_url=pdf_url, department=parent_dept, force=force))
            except IngestError as e:
                errors.append(f"{pdf_url}: {e}")
    return docs, errors


def delete_document(db: Session, store: VectorStore, doc: Document) -> None:
    store.delete_document(doc.id)
    db.delete(doc)
    db.commit()
