from fastapi import APIRouter, Depends

from app import demo

from app.core.config import Settings, get_settings
from app.services.retrieval.vectorstore import VectorStore
from app.api.deps import _store

router = APIRouter()


@router.get("/health")
def health(settings: Settings = Depends(get_settings), store: VectorStore = Depends(_store)):
    return {
        "status": "ok",
        "openai_configured": bool(settings.openai_api_key),
        "embedding_backend": "hash (demo)" if demo.demo_active(settings) else settings.embedding_backend,
        "indexed_chunks": store.count(),
        "admin_enabled": bool(settings.admin_password),
        "prompt_version": settings.prompt_version,
        "demo_mode": demo.demo_active(settings),
    }
