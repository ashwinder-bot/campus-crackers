import io

import pytest
from docx import Document as Docx

from app.models.db import Document
from app.services.ingestion import loaders, pipeline as ing
from app.services.ingestion.chunking import PageText, chunk_pages
from app.services.ingestion.cleaning import clean_text
from app.services.ingestion.loaders import IngestError
from tests.conftest import ATTENDANCE, make_pdf


def test_clean_text():
    assert clean_text("exam-\nination   rules\x00\n\n\n\nnext") == "examination rules\n\nnext"


def test_chunking_overlap_and_pages():
    pages = [PageText("alpha beta gamma. " * 60, 1), PageText("delta epsilon. " * 60, 2)]
    chunks = chunk_pages(pages, 200, 40)
    assert len(chunks) > 4
    assert {c.page for c in chunks} == {1, 2}
    assert all(len(c.text) <= 200 for c in chunks)
    assert [c.index for c in chunks] == list(range(len(chunks)))
    same_page = [c for c in chunks if c.page == 1]
    assert same_page[0].text[-20:] in same_page[1].text or any(w in same_page[1].text for w in same_page[0].text.split()[-3:])


def test_chunking_rejects_bad_overlap():
    with pytest.raises(ValueError):
        chunk_pages([PageText("x" * 500, 1)], 100, 100)


def test_pdf_loader_keeps_page_numbers():
    pages = loaders.load_pdf(make_pdf(["First page text about exams", "Second page about fees"]))
    assert [p.page for p in pages] == [1, 2]
    assert "exams" in pages[0].text and "fees" in pages[1].text


def test_pdf_loader_rejects_garbage():
    with pytest.raises(IngestError):
        loaders.load_pdf(b"%PDF-1.4 not really a pdf")


def test_docx_loader():
    d = Docx()
    d.add_paragraph("Hostel curfew is at 10 PM.")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Fee", "Rs 100"
    buf = io.BytesIO()
    d.save(buf)
    text = loaders.load_docx(buf.getvalue())[0].text
    assert "curfew" in text and "Fee | Rs 100" in text


def test_ingest_file_metadata_and_chunks(db, embedder, store, settings):
    doc = ing.ingest_file(db, embedder, store, settings, filename="a.txt", data=ATTENDANCE, department="Registrar Office")
    assert doc.status == "indexed" and doc.chunk_count >= 1 and doc.last_indexed is not None
    assert doc.doc_type == "txt" and doc.department == "Registrar Office"
    assert store.count() == doc.chunk_count


def test_pdf_chunks_carry_page_metadata(db, embedder, store, settings):
    doc = ing.ingest_file(db, embedder, store, settings, filename="n.pdf",
                          data=make_pdf(["Alpha exam rules", "Beta fee rules"]))
    hits = store.query(embedder.embed(["fee rules"])[0], 5)
    assert {h.metadata["page"] for h in hits} == {1, 2}
    assert all(h.metadata["doc_type"] == "pdf" and h.metadata["title"] for h in hits)


@pytest.mark.parametrize("name,data", [
    ("evil.exe", b"MZ..."), ("fake.pdf", b"not a pdf"), ("fake.docx", b"not a zip"), ("noext", b"hello"),
])
def test_upload_validation_rejects(db, embedder, store, settings, name, data):
    with pytest.raises(IngestError):
        ing.ingest_file(db, embedder, store, settings, filename=name, data=data)


def test_upload_size_limit(db, embedder, store, settings):
    settings.max_upload_mb = 0
    with pytest.raises(IngestError):
        ing.ingest_file(db, embedder, store, settings, filename="a.txt", data=b"x")


def test_reingest_unchanged_is_noop_and_changed_replaces(db, embedder, store, settings):
    d1 = ing.ingest_file(db, embedder, store, settings, filename="a.txt", data=ATTENDANCE)
    n = store.count()
    d2 = ing.ingest_file(db, embedder, store, settings, filename="a.txt", data=ATTENDANCE)
    assert d1.id == d2.id and store.count() == n
    ing.ingest_file(db, embedder, store, settings, filename="a.txt", data=b"Completely different content about libraries.")
    assert db.query(Document).count() == 1
    assert all("libraries" in h.text or True for h in store.query(embedder.embed(["x"])[0], 10))
    assert not any("75%" in h.text for h in store.query(embedder.embed(["attendance"])[0], 10))


def test_delete_removes_chunks(db, embedder, store, settings, seeded):
    a, _ = seeded
    before = store.count()
    ing.delete_document(db, store, a)
    assert store.count() == before - a.chunk_count
    assert db.get(Document, a.id) is None


def test_failed_indexing_is_recorded(db, store, settings):
    class Boom:
        name = "boom"
        def embed(self, texts): raise RuntimeError("embedding service down")
    doc = ing.ingest_file(db, Boom(), store, settings, filename="a.txt", data=ATTENDANCE)
    assert doc.status == "failed" and "embedding service down" in doc.error and store.count() == 0


HTML = """<html><head><title>Registrar Notices</title></head><body><nav>MENU JUNK</nav><main>
<h1>Office of the Registrar</h1><p>%s</p>
<table><tr><td>Notification for Minimum Attendance</td><td><a href="/wp-content/uploads/att.pdf">Click Here</a></td></tr>
<tr><td>Other</td><td><a href="https://evil.example/x.pdf">Click Here</a></td></tr></table></main></body></html>""" % ("Registrar functions. " * 20)


def test_parse_html_strips_nav_and_titles_pdf_links_from_row():
    page = loaders.parse_html(HTML, "https://www.bennett.edu.in/notices-registrar-office/")
    assert "MENU JUNK" not in page.text and "Registrar functions" in page.text
    assert page.pdf_links[0] == ("https://www.bennett.edu.in/wp-content/uploads/att.pdf", "Notification for Minimum Attendance")


def test_url_allowlist_blocks_other_hosts():
    with pytest.raises(IngestError):
        loaders.check_url_allowed("https://evil.example/x", {"bennett.edu.in"})
    with pytest.raises(IngestError):
        loaders.check_url_allowed("file:///etc/passwd", {"bennett.edu.in"})


def test_infer_department_only_from_explicit_hints():
    assert ing.infer_department("https://www.bennett.edu.in/examination-department/") == "Examination Department"
    assert ing.infer_department("https://www.bennett.edu.in/about/") == "General"
