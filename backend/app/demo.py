"""Offline demo mode (DEMO_MODE=on): lets the whole app run with no OpenAI key.

REAL: ingestion, chunking, vector search, thresholds, refusal gates, citation + number validation,
      history, feedback, analytics, admin.
STAND-IN: the "language model" is an extractive picker (copies the best-matching sentence from the
          retrieved text and cites it) and embeddings are offline word-matching. Not an LLM.
The UI shows a banner whenever demo mode is active.
"""
import json
import logging
import re
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.db import Document
from app.services.embeddings.embedder import HashEmbedder
from app.services.ingestion import loaders
from app.services.ingestion.pipeline import index_document
from app.services.retrieval.vectorstore import VectorStore

log = logging.getLogger(__name__)
DEMO_THRESHOLD = 0.20  # chosen by evaluate.py sweep: highest recall with zero false-accepts for the offline embedder (not comparable with 0.35 for real embeddings)

_DOC = re.compile(r'<document id="(S\d+)"[^>]*>\n(.*?)\n</document>', re.S)
_STOP = set("what which does with that this have from your about when where there their would should could the and for are you how can".split())


def demo_active(settings: Settings) -> bool:
    mode = settings.demo_mode.strip().lower()
    if mode == "auto":  # offline demo only when no API key is configured; with a key, run for real
        return not settings.api_key
    return mode in ("on", "true", "1", "yes")


def auto_real_mode(settings: Settings) -> bool:
    """DEMO_MODE=auto with a key set: real model, but seed the sample corpus so a fresh deploy isn't empty."""
    return settings.demo_mode.strip().lower() == "auto" and bool(settings.api_key)


def demo_settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"embedding_backend": "hash", "relevance_threshold": DEMO_THRESHOLD})


class ExtractiveStandInLLM:
    """Picks the retrieved sentence that shares the most words with the question. Not a language model."""

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        q = user.rsplit("Student question:", 1)[-1].split("\n")[0]
        if system.startswith("Rewrite"):
            return user.rsplit("Latest question:", 1)[-1].strip()
        qwords = {w for w in re.findall(r"[a-z0-9\-]+", q.lower()) if len(w) > 3 and w not in _STOP}
        best, best_score = None, 0
        for sid, body in _DOC.findall(user):
            for sent in re.split(r"(?<=[.!?])\s+|\n", body):
                sent = re.sub(r"^\d+\.\s+", "", sent.strip())
                if len(sent) < 25 or sent.startswith(("[SYNTHETIC", "(This notice", "[SNAPSHOT")):
                    continue
                score = len(qwords & set(re.findall(r"[a-z0-9\-]+", sent.lower())))
                if score > best_score:
                    best, best_score = (sid, sent), score
        if not best:
            text, cites = "I couldn't verify this from the available official university documents.", []
        else:
            text, cites = f"**Direct Answer** {best[1]} [{best[0]}]", [best[0]]
        if json_mode:
            return json.dumps({"answerable": bool(cites), "confidence": "low", "contradiction": False,
                               "citations": cites, "answer": text})
        return text


def seed_demo_corpus(db: Session, store: VectorStore, settings: Settings, embedder=None) -> int:
    """Index the labelled sample corpus (2 real page snapshots + synthetic documents). Idempotent."""
    if (db.scalar(select(func.count()).select_from(Document)) or 0) > 0 and store.count() > 0:
        return 0
    root = Path(settings.demo_corpus_dir)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise RuntimeError(f"DEMO_MODE=on but the sample corpus was not found at {root} (set DEMO_CORPUS_DIR).")
    embedder, n = embedder or HashEmbedder(), 0
    for key, m in json.loads(manifest_path.read_text()).items():
        doc = index_document(
            db, embedder, store, settings, title=m["title"], pages=loaders.load_txt((root / m["file"]).read_bytes()),
            doc_type="webpage" if m["kind"] == "real" else "txt", source_url=m.get("source_url"),
            filename=None if m.get("source_url") else m["file"], department=m["department"],
            publication_date=m.get("publication_date"),
        )
        n += doc.status == "indexed"
        if doc.status != "indexed":
            log.error("demo corpus: %s failed: %s", key, doc.error)
    log.info("demo corpus seeded: %d documents", n)
    return n
