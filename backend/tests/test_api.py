import base64

from tests.conftest import ATTENDANCE, json_reply

ADMIN = {"Authorization": "Basic " + base64.b64encode(b"admin:s3cret").decode()}
BAD = {"Authorization": "Basic " + base64.b64encode(b"admin:wrong").decode()}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_admin_endpoints_require_auth(client, seeded):
    a, _ = seeded
    files = {"file": ("x.txt", b"hello world", "text/plain")}
    assert client.post("/api/documents/upload", files=files).status_code == 401
    assert client.post("/api/documents/upload", files=files, headers=BAD).status_code == 401
    assert client.delete(f"/api/documents/{a.id}").status_code == 401
    assert client.post("/api/documents/ingest", json={"urls": ["https://www.bennett.edu.in/"]}).status_code == 401
    assert client.post(f"/api/documents/{a.id}/reindex").status_code == 401


def test_admin_disabled_without_password(client, settings):
    settings.admin_password = ""
    assert client.delete("/api/documents/1", headers=ADMIN).status_code == 503


def test_upload_list_delete_flow(client):
    r = client.post("/api/documents/upload", headers=ADMIN, data={"title": "Att", "department": "Registrar Office"},
                    files={"file": ("att.txt", ATTENDANCE, "text/plain")})
    assert r.status_code == 200 and r.json()["status"] == "indexed"
    docs = client.get("/api/documents").json()  # public read
    assert len(docs) == 1 and docs[0]["title"] == "Att"
    assert client.delete(f"/api/documents/{docs[0]['id']}", headers=ADMIN).status_code == 204
    assert client.get("/api/documents").json() == []
    assert client.delete("/api/documents/999", headers=ADMIN).status_code == 404


def test_upload_rejects_bad_file(client):
    r = client.post("/api/documents/upload", headers=ADMIN, files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400


def test_ingest_blocks_disallowed_host(client):
    r = client.post("/api/documents/ingest", headers=ADMIN, json={"urls": ["https://evil.example/a"]})
    assert r.status_code == 200 and r.json()["documents"] == [] and "ALLOWED_INGEST_HOSTS" in r.json()["errors"][0]


def test_chat_answered_and_persisted(client, seeded, llm):
    llm.reply = "Minimum 75% attendance is required [S1]."
    r = client.post("/api/chat", json={"question": "What is the minimum attendance percentage?", "prompt_version": "v1"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "answered" and body["citations"][0]["title"] == "Attendance Notice"
    conv = client.get(f"/api/conversations/{body['conversation_id']}").json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert client.get("/api/conversations").json()[0]["id"] == body["conversation_id"]
    r2 = client.post("/api/chat", json={"question": "What about hostel?", "conversation_id": body["conversation_id"]})
    assert r2.status_code == 200 and r2.json()["conversation_id"] == body["conversation_id"]
    assert client.delete(f"/api/conversations/{body['conversation_id']}").status_code == 204
    assert client.get(f"/api/conversations/{body['conversation_id']}").status_code == 404


def test_chat_refuses_when_no_official_info(client, seeded, llm):
    r = client.post("/api/chat", json={"question": "What is the exact fine for missing an internal exam?"})
    assert r.status_code == 200 and r.json()["status"] == "unsupported" and r.json()["citations"] == []
    assert llm.calls == []


def test_chat_validation(client):
    assert client.post("/api/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/chat", json={"question": "x" * 1001}).status_code == 422
    assert client.post("/api/chat", json={"question": "hi", "conversation_id": 999}).status_code == 404
    assert client.post("/api/chat", json={"question": "hi", "prompt_version": "v9"}).status_code == 422


def test_vector_store_creation_is_threadsafe(tmp_path, monkeypatch):
    """Regression: concurrent first requests used to race inside Chroma ("Could not connect to tenant")."""
    import threading
    from app.api import deps
    from app.core.config import Settings

    monkeypatch.setattr(deps, "get_settings", lambda: Settings(chroma_persist_directory=str(tmp_path / "c"), _env_file=None))
    deps._reset_for_tests()
    barrier, results, errors = threading.Barrier(16), [], []

    def go():
        barrier.wait()
        try:
            results.append(deps._store())
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=go) for _ in range(16)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    deps._reset_for_tests()
    assert not errors and len(results) == 16 and len({id(r) for r in results}) == 1
