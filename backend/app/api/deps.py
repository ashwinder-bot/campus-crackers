import threading
from dataclasses import dataclass

from fastapi import Depends, HTTPException

from app.core.config import Settings, get_settings
from app import demo
from app.services.embeddings.embedder import Embedder, HashEmbedder, build_embedder
from app.services.generation.llm import LLM, build_llm
from app.services.rag.pipeline import RagPipeline
from app.services.retrieval.retriever import Retriever
from app.services.retrieval.vectorstore import VectorStore


@dataclass
class Services:
    embedder: Embedder
    store: VectorStore
    llm: LLM | None
    pipeline: RagPipeline | None


# Chroma's client cannot be created twice concurrently for one path (the loser raises
# "Could not connect to tenant default_tenant"), and sync endpoints run in a thread pool,
# so creation is serialised. main.py also builds the store eagerly at startup.
_lock = threading.Lock()
_store_instance: VectorStore | None = None
_services_instance: Services | None = None


def _store() -> VectorStore:
    global _store_instance
    with _lock:
        if _store_instance is None:
            _store_instance = VectorStore(get_settings().chroma_persist_directory)
        return _store_instance


def _reset_for_tests() -> None:
    global _store_instance, _services_instance
    with _lock:
        _store_instance = _services_instance = None


def get_services() -> Services:
    global _services_instance
    with _lock:
        if _services_instance is not None:
            return _services_instance
    svc = _build_services()
    with _lock:
        if _services_instance is None:
            _services_instance = svc
        return _services_instance


def _build_services() -> Services:
    s = get_settings()
    if demo.demo_active(s):  # offline demo: stand-in answer picker, no OpenAI key needed
        s = demo.demo_settings(s)
        embedder, store, llm = HashEmbedder(), _store(), demo.ExtractiveStandInLLM()
        return Services(embedder, store, llm, RagPipeline(s, Retriever(embedder, store, s.top_k, s.relevance_threshold), llm))
    try:
        embedder = build_embedder(s)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    store = _store()
    llm = None
    pipeline = None
    if s.openai_api_key:
        llm = build_llm(s)
        pipeline = RagPipeline(s, Retriever(embedder, store, s.top_k, s.relevance_threshold), llm)
    return Services(embedder, store, llm, pipeline)
