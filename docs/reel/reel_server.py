"""Backend used to record the demo reel (no OpenAI key needed).

REAL: the FastAPI app, ingestion, chunking, vector search, relevance threshold, refusal gates,
      citation + number validation, history, feedback, analytics.
STAND-IN: the language model is an extractive picker (copies the best-matching sentence from the
          retrieved text and cites it) and embeddings are offline word-matching. Not a real LLM.
Run (from this folder):
  CHROMA_PERSIST_DIRECTORY=/tmp/x/chroma DATABASE_URL=sqlite:////tmp/x/db.sqlite \
  ../../backend/.venv/bin/uvicorn reel_server:app --port 8000
"""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "evaluation"))

import evaluate  # noqa: E402
from app.api import deps  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.embeddings.embedder import build_embedder  # noqa: E402
from app.services.rag.pipeline import RagPipeline  # noqa: E402
from app.services.retrieval.retriever import Retriever  # noqa: E402

_DOC = re.compile(r'<document id="(S\d+)"[^>]*>\n(.*?)\n</document>', re.S)
_STOP = set("what which does with that this have from your about when where there their would should could the and for are you how can".split())


class ExtractiveStandInLLM:
    """Picks the retrieved sentence that shares the most words with the question. Not a language model."""

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        q = user.rsplit("Student question:", 1)[-1].split("\n")[0]
        if system.startswith("Rewrite"):
            return user.rsplit("Latest question:", 1)[-1].strip()
        qwords = {w for w in re.findall(r"[a-z0-9\-]+", q.lower()) if len(w) > 3 and w not in _STOP}
        best, best_score = None, 0
        for sid, body in _DOC.findall(user):
            for s in re.split(r"(?<=[.!?])\s+|\n", body):
                s = re.sub(r"^\d+\.\s+", "", s.strip())
                if len(s) < 25 or s.startswith(("[SYNTHETIC", "(This notice", "[SNAPSHOT")):
                    continue
                score = len(qwords & set(re.findall(r"[a-z0-9\-]+", s.lower())))
                if score > best_score:
                    best, best_score = (sid, s), score
        if not best:
            text, cites = "I couldn't verify this from the available official university documents.", []
        else:
            text, cites = f"**Direct Answer** {best[1]} [{best[0]}]", [best[0]]
        return json.dumps({"answerable": bool(cites), "confidence": "low", "contradiction": False,
                           "citations": cites, "answer": text}) if json_mode else text


settings = Settings(chroma_persist_directory=tempfile.mkdtemp(prefix="reel-chroma-"), database_url="sqlite://",
                    embedding_backend="hash", relevance_threshold=0.25, admin_username="admin",
                    admin_password="demo-pass-123", _env_file=None)
_embedder = build_embedder(settings)
_db, _store, _ = evaluate.build_corpus(settings, _embedder)
_llm = ExtractiveStandInLLM()
_pipe = RagPipeline(settings, Retriever(_embedder, _store, settings.top_k, settings.relevance_threshold), _llm)

app = create_app()
app.dependency_overrides[get_db] = lambda: _db
app.dependency_overrides[get_settings] = lambda: settings
app.dependency_overrides[deps.get_services] = lambda: deps.Services(_embedder, _store, _llm, _pipe)
app.dependency_overrides[deps._store] = lambda: _store
