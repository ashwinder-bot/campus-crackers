import base64

from app.models.db import Conversation, Document, Message
from tests.conftest import ATTENDANCE

ADMIN = {"Authorization": "Basic " + base64.b64encode(b"admin:s3cret").decode()}


def _msg(db, conv, **kw):
    m = Message(conversation_id=conv.id, role="assistant", content="a", **kw)
    db.add(m); db.commit()
    return m


def _conv(db):
    c = Conversation(title="t"); db.add(c); db.commit(); return c


def test_admin_verify(client):
    assert client.get("/api/admin/verify").status_code == 401
    assert client.get("/api/admin/verify", headers={"Authorization": "Basic " + base64.b64encode(b"admin:x").decode()}).status_code == 401
    assert client.get("/api/admin/verify", headers=ADMIN).json() == {"ok": True, "user": "admin"}


def test_feedback_roundtrip_and_replace(client, db):
    m = _msg(db, _conv(db), status="answered")
    assert client.post("/api/feedback", json={"message_id": m.id, "helpful": True}).json() == {"message_id": m.id, "helpful": True}
    client.post("/api/feedback", json={"message_id": m.id, "helpful": False, "comment": "wrong"})
    a = client.get("/api/analytics", headers=ADMIN).json()
    assert (a["feedback_total"], a["feedback_helpful"], a["feedback_not_helpful"], a["helpful_rate"]) == (1, 0, 1, 0.0)  # replaced, not doubled


def test_feedback_rejects_unknown_or_user_messages(client, db):
    c = _conv(db)
    u = Message(conversation_id=c.id, role="user", content="q"); db.add(u); db.commit()
    assert client.post("/api/feedback", json={"message_id": 999, "helpful": True}).status_code == 404
    assert client.post("/api/feedback", json={"message_id": u.id, "helpful": True}).status_code == 404
    assert client.post("/api/feedback", json={"message_id": u.id, "helpful": "maybe"}).status_code == 422
    assert client.post("/api/feedback", json={"message_id": u.id, "helpful": True, "comment": "x" * 501}).status_code == 422


def test_feedback_visible_when_reopening_conversation(client, db):
    c = _conv(db)
    m = _msg(db, c, status="answered")
    client.post("/api/feedback", json={"message_id": m.id, "helpful": True})
    assert client.get(f"/api/conversations/{c.id}").json()["messages"][0]["helpful"] is True


def test_analytics_requires_admin(client):
    assert client.get("/api/analytics").status_code == 401


def test_analytics_empty_gives_none_not_zero(client):
    a = client.get("/api/analytics", headers=ADMIN).json()
    assert a["total_questions"] == 0 and a["retrieval_success_rate"] is None and a["citation_coverage"] is None
    assert a["unsupported_rate"] is None and a["helpful_rate"] is None


def test_analytics_computed_from_real_rows(client, db):
    c = _conv(db)
    _msg(db, c, category="Attendance", status="answered", retrieval_ok=True, has_valid_citation=True)
    _msg(db, c, category="Attendance", status="answered", retrieval_ok=True, has_valid_citation=False)
    _msg(db, c, category="Hostel", status="unsupported", retrieval_ok=False, has_valid_citation=False)
    _msg(db, c, category="General", status="out_of_scope", retrieval_ok=False, has_valid_citation=False)
    db.add(Document(title="d", doc_type="txt", status="indexed")); db.add(Document(title="e", doc_type="txt", status="failed")); db.commit()
    a = client.get("/api/analytics", headers=ADMIN).json()
    assert a["total_questions"] == 4
    assert a["by_category"] == {"Attendance": 2, "Hostel": 1, "General": 1}
    assert a["by_status"] == {"answered": 2, "unsupported": 1, "out_of_scope": 1}
    assert a["retrieval_success_rate"] == 0.5 and a["unsupported_rate"] == 0.25 and a["out_of_scope_rate"] == 0.25
    assert a["citation_coverage"] == 0.5
    assert (a["documents_indexed"], a["documents_failed"]) == (1, 1)


def test_chat_records_retrieval_ok_end_to_end(client, seeded, llm):
    llm.reply = "Minimum 75% attendance is required [S1]."
    client.post("/api/chat", json={"question": "What is the minimum attendance percentage?", "prompt_version": "v1"})
    client.post("/api/chat", json={"question": "What is the exact fine for missing an internal exam?"})
    a = client.get("/api/analytics", headers=ADMIN).json()
    assert a["total_questions"] == 2 and a["retrieval_success_rate"] == 0.5 and a["unsupported_rate"] == 0.5
    assert a["citation_coverage"] == 1.0


def test_reindex_url_doc_requires_source_and_upload_cannot_be_reindexed(client):
    d = client.post("/api/documents/upload", headers=ADMIN, files={"file": ("a.txt", ATTENDANCE, "text/plain")}).json()
    r = client.post(f"/api/documents/{d['id']}/reindex", headers=ADMIN)
    assert r.status_code == 400 and "delete and upload" in r.json()["detail"]
    assert client.post("/api/documents/999/reindex", headers=ADMIN).status_code == 404
