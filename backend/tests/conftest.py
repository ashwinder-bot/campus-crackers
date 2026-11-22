import io
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import deps
from app.core.config import Settings, get_settings
from app.database.session import Base, get_db
from app.main import create_app
from app.services.embeddings.embedder import HashEmbedder
from app.services.rag.pipeline import RagPipeline
from app.services.retrieval.retriever import Retriever
from app.services.retrieval.vectorstore import VectorStore


class FakeLLM:
    """Scripted LLM. `reply` is a string or callable(system, user) -> str."""

    def __init__(self, reply="Answer [S1]."):
        self.reply, self.calls = reply, []

    def complete(self, system, user, json_mode=False):
        self.calls.append({"system": system, "user": user, "json": json_mode})
        return self.reply(system, user) if callable(self.reply) else self.reply


@pytest.fixture
def settings(tmp_path):
    return Settings(chroma_persist_directory=str(tmp_path / "chroma"), database_url="sqlite://",
                    embedding_backend="hash", relevance_threshold=0.2, top_k=4, chunk_size=300, chunk_overlap=50,
                    admin_username="admin", admin_password="s3cret", openai_api_key="", _env_file=None)


@pytest.fixture
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    from app.models import db as _m  # noqa
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    yield s
    s.close()


@pytest.fixture
def embedder():
    return HashEmbedder()


@pytest.fixture
def store(settings):
    return VectorStore(settings.chroma_persist_directory)


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def pipeline(settings, embedder, store, llm):
    return RagPipeline(settings, Retriever(embedder, store, settings.top_k, settings.relevance_threshold), llm)


ATTENDANCE = (b"Minimum Attendance Criteria. Students must maintain a minimum of 75% attendance in each course "
              b"to appear in the End Semester Examination. Students below this requirement are detained.")
HOSTEL = (b"Hostel Rules. Hostel residents must return to the hostel by 10 PM. Visitors are not allowed in "
          b"hostel rooms. The warden manages hostel allotment and discipline.")


@pytest.fixture
def seeded(db, embedder, store, settings):
    from app.services.ingestion import pipeline as ing
    a = ing.ingest_file(db, embedder, store, settings, filename="attendance.txt", data=ATTENDANCE,
                        title="Attendance Notice", department="Registrar Office")
    h = ing.ingest_file(db, embedder, store, settings, filename="hostel.txt", data=HOSTEL,
                        title="Hostel Rules", department="Hostel Office")
    return a, h


@pytest.fixture
def client(db, settings, embedder, store, llm):
    app = create_app()
    pipe = RagPipeline(settings, Retriever(embedder, store, settings.top_k, settings.relevance_threshold), llm)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[deps.get_services] = lambda: deps.Services(embedder, store, llm, pipe)
    app.dependency_overrides[deps._store] = lambda: store
    return TestClient(app)


def make_pdf(pages: list[str]) -> bytes:
    """Minimal valid multi-page text PDF (no external libs)."""
    objs, kids = [], []
    n = 3 + 2 * len(pages)
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    for i in range(len(pages)):
        kids.append(f"{4 + 2 * i} 0 R")
    objs.append(f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>".encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode()
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {5 + 2 * i} 0 R "
                    f"/Resources << /Font << /F1 3 0 R >> >> >>".encode())
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
    for off in offsets:
        out.write(f"{off:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()


def json_reply(answer, citations=("S1",), answerable=True, contradiction=False):
    return json.dumps({"answerable": answerable, "confidence": "high", "contradiction": contradiction,
                       "citations": list(citations), "answer": answer})
