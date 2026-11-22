from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, analytics, chat, conversations, documents, feedback, health
from app.api.deps import _store
from app.core.config import get_settings
from app.database.session import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    _store()  # create the vector store once, before any request arrives
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Campus Crackers API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_list, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    for r in (health.router, chat.router, documents.router, conversations.router, feedback.router, analytics.router, admin.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
