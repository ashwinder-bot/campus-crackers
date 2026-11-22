from dataclasses import dataclass, field
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.services.ingestion.chunking import Chunk


@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float  # cosine similarity in [-1, 1]; higher is better
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def document_id(self) -> int | None:
        v = self.metadata.get("doc_id")
        return int(v) if v is not None else None


class VectorStore:
    def __init__(self, persist_directory: str, collection: str = "campus_docs"):
        self._client = chromadb.PersistentClient(
            path=persist_directory, settings=ChromaSettings(anonymized_telemetry=False)
        )
        self._col = self._client.get_or_create_collection(collection, metadata={"hnsw:space": "cosine"})

    def count(self) -> int:
        return self._col.count()

    def add_chunks(self, doc_id: int, chunks: list[Chunk], embeddings: list[list[float]], meta: dict) -> None:
        if not chunks:
            return
        base = {k: v for k, v in meta.items() if v is not None}  # Chroma rejects None
        self._col.add(
            ids=[f"{doc_id}:{c.index}" for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=embeddings,
            metadatas=[{**base, "doc_id": doc_id, "chunk_index": c.index, **({"page": c.page} if c.page else {})} for c in chunks],
        )

    def delete_document(self, doc_id: int) -> None:
        self._col.delete(where={"doc_id": doc_id})

    def query(self, embedding: list[float], n: int, where: dict | None = None) -> list[RetrievedChunk]:
        if self._col.count() == 0:
            return []
        res = self._col.query(
            query_embeddings=[embedding],
            n_results=min(n, self._col.count()),
            where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        return [
            RetrievedChunk(id=i, text=d, score=1.0 - dist, metadata=m or {})
            for i, d, m, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]
