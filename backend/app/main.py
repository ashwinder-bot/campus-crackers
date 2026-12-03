import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import demo
from app.api import admin, analytics, chat, conversations, documents, feedback, health
from app.api.deps import _store
from app.core.config import get_settings
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    store = _store()  # create the vector store once, before any request arrives
    settings = get_settings()
    if demo.demo_active(settings):
        from app.database.session import _factory

        with _factory()() as db:
            demo.seed_demo_corpus(db, store, demo.demo_settings(settings))
    elif demo.auto_real_mode(settings):  # real Gemini/OpenAI mode on a fresh deploy: seed the labelled sample corpus
        from app.database.session import _factory
        from app.services.embeddings.embedder import build_embedder

        try:
            with _factory()() as db:
                demo.seed_demo_corpus(db, store, settings, build_embedder(settings))
        except Exception:  # never block startup; documents can still be added from the Admin page
            logging.getLogger(__name__).exception("seeding the sample corpus failed")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Campus Crackers API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_list, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (health.router, chat.router, documents.router, conversations.router, feedback.router, analytics.router, admin.router):
        app.include_router(r, prefix="/api")
    static = get_settings().static_dir
    if static and Path(static).is_dir():  # must come after the API routes
        app.mount("/", StaticFiles(directory=static, html=True), name="web")
    return app


app = create_app()
