import io
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.services.ingestion.chunking import PageText

USER_AGENT = "CampusCrackersIngest/1.0 (university helpdesk indexer)"
MAX_FETCH_BYTES = 15 * 1024 * 1024


class IngestError(Exception):
    pass


@dataclass
class WebPage:
    url: str
    title: str
    text: str
    pdf_links: list[tuple[str, str]] = field(default_factory=list)  # (url, title)


def load_pdf(data: bytes) -> list[PageText]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise IngestError("PDF is encrypted.")
        pages = [PageText(p.extract_text() or "", i + 1) for i, p in enumerate(reader.pages)]
    except IngestError:
        raise
    except Exception as e:  # pypdf raises many types on malformed input
        raise IngestError(f"Could not read PDF: {e}") from e
    if not any(p.text.strip() for p in pages):
        raise IngestError("PDF contains no extractable text (scanned image? OCR not supported).")
    return pages


def load_docx(data: bytes) -> list[PageText]:
    from docx import Document

    try:
        doc = Document(io.BytesIO(data))
    except Exception as e:
        raise IngestError(f"Could not read DOCX: {e}") from e
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    text = "\n".join(parts)
    if not text.strip():
        raise IngestError("DOCX contains no text.")
    return [PageText(text, None)]


def load_txt(data: bytes) -> list[PageText]:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = data.decode("latin-1")
        except Exception as e:
            raise IngestError("Could not decode text file.") from e
    if not text.strip():
        raise IngestError("Text file is empty.")
    return [PageText(text, None)]


def check_url_allowed(url: str, allowed_hosts: set[str]) -> None:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise IngestError(f"Unsupported URL: {url}")
    if p.hostname.lower() not in allowed_hosts:
        raise IngestError(f"Host not in ALLOWED_INGEST_HOSTS: {p.hostname}")


def fetch(url: str, allowed_hosts: set[str], client: httpx.Client | None = None) -> tuple[bytes, str]:
    check_url_allowed(url, allowed_hosts)
    own = client is None
    client = client or httpx.Client(follow_redirects=True, timeout=30, headers={"User-Agent": USER_AGENT})
    try:
        with client.stream("GET", url) as r:
            r.raise_for_status()
            check_url_allowed(str(r.url), allowed_hosts)  # re-check after redirects
            buf = bytearray()
            for part in r.iter_bytes():
                buf.extend(part)
                if len(buf) > MAX_FETCH_BYTES:
                    raise IngestError("Remote file exceeds size limit.")
            return bytes(buf), r.headers.get("content-type", "")
    except httpx.HTTPError as e:
        raise IngestError(f"Fetch failed for {url}: {e}") from e
    finally:
        if own:
            client.close()


_GENERIC_LINK = re.compile(r"^\s*(click here|here|download|view|read more|open|link)\s*$", re.I)


def _link_title(a) -> str:
    text = " ".join(a.get_text(" ", strip=True).split())
    if text and not _GENERIC_LINK.match(text):
        return text[:300]
    row = a.find_parent("tr")
    if row:
        cell = row.find(["td", "th"])
        if cell:
            t = " ".join(cell.get_text(" ", strip=True).split())
            if t:
                return t[:300]
    return urlparse(a["href"]).path.rsplit("/", 1)[-1] or "Linked document"


def parse_html(html: str, url: str) -> WebPage:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript", "svg", "iframe", "form"]):
        t.decompose()
    title = " ".join((soup.title.get_text() if soup.title else url).split())
    main = soup.find("main") or soup.find(id="content") or soup.body or soup
    pdfs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for a in main.find_all("a", href=True):
        href = urljoin(url, a["href"])
        if urlparse(href).path.lower().endswith(".pdf") and href not in seen:
            seen.add(href)
            pdfs.append((href, _link_title(a)))
    # keep table rows on separate lines so "Description | Action" rows stay readable
    for br in main.find_all(["br", "tr", "li", "p", "h1", "h2", "h3", "h4"]):
        br.append("\n")
    text = main.get_text(" ")
    if len(text.strip()) < 100:
        raise IngestError("Page has almost no extractable text (JavaScript-rendered?).")
    return WebPage(url=url, title=title, text=text, pdf_links=pdfs)
