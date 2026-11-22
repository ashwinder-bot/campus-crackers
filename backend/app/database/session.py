import os
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine():
    url = get_settings().database_url
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        path = url.replace("sqlite:///", "", 1)
        if path and path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    return create_engine(url, **kwargs)


@lru_cache
def _factory():
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def init_db() -> None:
    from app.models import db  # noqa: F401  (register models)

    Base.metadata.create_all(get_engine())


def get_db() -> Iterator[Session]:
    session = _factory()()
    try:
        yield session
    finally:
        session.close()
