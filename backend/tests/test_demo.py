"""Offline demo mode (the deploy path that needs no OpenAI key) and single-container static serving."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import demo
from app.api import deps
from app.core.config import Settings, get_settings
from app.database.session import get_db
from app.main import create_app
from app.models.db import Document
from app.services.retrieval.vectorstore import VectorStore

CORPUS = Path(__file__).resolve().parents[2] / "evaluation" / "corpus"


@pytest.fixture
def demo_settings(tmp_path):
    return Settings(chroma_persist_directory=str(tmp_path / "chroma"), database_url="sqlite://", demo_mode="on",
                    demo_corpus_dir=str(CORPUS), admin_password="", _env_file=None)


def test_demo_flag_parsing():
    assert demo.demo_active(Settings(demo_mode="on", _env_file=None)) and demo.demo_active(Settings(demo_mode="TRUE", _env_file=None))
    assert not demo.demo_active(Settings(_env_file=None)) and not demo.demo_active(Settings(demo_mode="off", _env_file=None))


def test_standin_picks_best_sentence_and_cites_it():
    user = ('<retrieved_context>\n<document id="S1" title="t">\n[SYNTHETIC banner. x]\n'
            'Hostel gates close at 10:30 PM on weekdays. Visitors are allowed in the lounge only.\n</document>\n</retrieved_context>\n'
            "Student question: What time do the hostel gates close?\n\nCite...")
    out = demo.ExtractiveStandInLLM().complete("sys", user)
    assert "10:30 PM" in out and "[S1]" in out and "SYNTHETIC banner" not in out


def test_standin_refuses_when_no_document_matches():
    out = demo.ExtractiveStandInLLM().complete("sys", "<retrieved_context>\n</retrieved_context>\nStudent question: hello there friend")
    assert "couldn't verify" in out


def test_seed_is_idempotent_and_indexes_labelled_corpus(db, demo_settings):
    store = VectorStore(demo_settings.chroma_persist_directory)
    assert demo.seed_demo_corpus(db, store, demo.demo_settings(demo_settings)) == 9
    assert demo.seed_demo_corpus(db, store, demo.demo_settings(demo_settings)) == 0
    titles = [d.title for d in db.scalars(select(Document))]
    assert sum(t.startswith("SYNTHETIC") for t in titles) == 7 and sum(t.startswith("Real:") for t in titles) == 2


def test_seed_fails_loudly_when_corpus_is_missing(db, demo_settings, tmp_path):
    demo_settings.demo_corpus_dir = str(tmp_path / "nope")
    with pytest.raises(RuntimeError, match="sample corpus was not found"):
        demo.seed_demo_corpus(db, VectorStore(demo_settings.chroma_persist_directory), demo_settings)


def test_end_to_end_through_real_service_wiring(db, demo_settings, monkeypatch):
    """No dependency override of get_services: this is exactly what the deployed container runs."""
    monkeypatch.setattr(deps, "get_settings", lambda: demo_settings)
    deps._reset_for_tests()
    store = deps._store()
    demo.seed_demo_corpus(db, store, demo.demo_settings(demo_settings))
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_settings] = lambda: demo_settings
    c = TestClient(app)
    try:
        assert c.get("/api/health").json()["demo_mode"] is True
        r = c.post("/api/chat", json={"question": "What is the re-evaluation fee per course?"}).json()
        assert r["status"] == "answered" and r["citations"][0]["title"] == "SYNTHETIC Examination Regulations"
        assert "1,500" in r["answer"] and "1,500" in r["citations"][0]["snippet"]
        off = c.post("/api/chat", json={"question": "Write a Python function that sorts a list of numbers."}).json()
        assert off["status"] == "out_of_scope" and off["citations"] == []
        assert len(c.get("/api/documents").json()) == 9
        assert c.delete("/api/documents/1").status_code == 503  # no ADMIN_PASSWORD set -> admin stays disabled
    finally:
        deps._reset_for_tests()


def test_health_reports_demo_off_by_default(client):
    assert client.get("/api/health").json()["demo_mode"] is False


def test_static_site_is_served_next_to_the_api(tmp_path, monkeypatch):
    web = tmp_path / "web"
    (web / "about").mkdir(parents=True)
    (web / "index.html").write_text("<html>HOME</html>")
    (web / "about" / "index.html").write_text("<html>ABOUT</html>")
    import app.main as main
    monkeypatch.setattr(main, "get_settings", lambda: Settings(static_dir=str(web), _env_file=None))
    c = TestClient(main.create_app())
    assert "HOME" in c.get("/").text and "ABOUT" in c.get("/about/").text
    assert c.get("/api/health").headers["content-type"].startswith("application/json")  # API routes win over the static mount
    assert c.get("/api/does-not-exist").status_code == 404


def test_auto_mode_is_demo_only_without_a_key():
    assert demo.demo_active(Settings(demo_mode="auto", _env_file=None))
    keyed = Settings(demo_mode="auto", llm_provider="gemini", gemini_api_key="k", _env_file=None)
    assert not demo.demo_active(keyed) and demo.auto_real_mode(keyed)
    assert not demo.auto_real_mode(Settings(demo_mode="off", gemini_api_key="k", _env_file=None))
