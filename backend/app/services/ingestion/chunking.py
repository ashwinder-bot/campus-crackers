from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.ingestion.cleaning import clean_text


@dataclass
class PageText:
    text: str
    page: int | None = None


@dataclass
class Chunk:
    text: str
    index: int
    page: int | None


def chunk_pages(pages: list[PageText], chunk_size: int = 1000, overlap: int = 150) -> list[Chunk]:
    """Split each page separately so every chunk keeps an accurate page number."""
    if overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=overlap, separators=["\n\n", "\n", ". ", " ", ""]
    )
    chunks: list[Chunk] = []
    for page in pages:
        text = clean_text(page.text)
        if not text:
            continue
        for piece in splitter.split_text(text):
            if piece.strip():
                chunks.append(Chunk(piece.strip(), len(chunks), page.page))
    return chunks
