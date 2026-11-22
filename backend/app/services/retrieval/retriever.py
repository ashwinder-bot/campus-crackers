import re
from dataclasses import dataclass, field

from app.services.embeddings.embedder import Embedder
from app.services.retrieval.vectorstore import RetrievedChunk, VectorStore

# Soft preference (score boost), never a hard filter: pages can be mis-departmented.
CATEGORY_DEPARTMENTS = {
    "Examination": {"Examination Department"},
    "Registrar": {"Registrar Office"},
    "Attendance": {"Registrar Office", "Examination Department"},
    "Academics": {"Registrar Office"},
    "University Policies": {"Registrar Office"},
    "Hostel": {"Hostel Office"},
    "Fees & Finance": {"Finance Office"},
}
DEPT_BOOST = 0.03

_FOLLOWUP = re.compile(r"^(and |what about |how about |but |also |is it|does it|can i|what if|why)|\b(it|that|this|they|those|them)\b", re.I)


@dataclass
class RetrievalResult:
    query: str
    chunks: list[RetrievedChunk] = field(default_factory=list)  # ranked, ALL candidates
    relevant: list[RetrievedChunk] = field(default_factory=list)  # passed threshold

    @property
    def best_score(self) -> float | None:
        return self.chunks[0].score if self.chunks else None


def rewrite_query(question: str, history: list[str], llm=None) -> str:
    """Make follow-ups standalone. Uses the LLM when available, else a conservative heuristic."""
    if not history:
        return question
    if llm is not None:
        try:
            out = llm.complete(
                "Rewrite the student's latest question as one standalone search query for a university "
                "document search. Use the earlier questions only to resolve references. Output the query only; "
                "do not answer it and do not add facts.",
                "Earlier questions:\n" + "\n".join(f"- {h}" for h in history[-3:]) + f"\n\nLatest question: {question}",
            ).strip()
            if 3 <= len(out) <= 300:
                return out
        except Exception:
            pass
    if len(question.split()) < 7 and _FOLLOWUP.search(question):
        return f"{history[-1]} {question}"
    return question


class Retriever:
    def __init__(self, embedder: Embedder, store: VectorStore, top_k: int, threshold: float):
        self.embedder, self.store, self.top_k, self.threshold = embedder, store, top_k, threshold

    def retrieve(self, query: str, category: str | None = None, where: dict | None = None) -> RetrievalResult:
        vec = self.embedder.embed([query])[0]
        raw = self.store.query(vec, self.top_k * 2, where)
        depts = CATEGORY_DEPARTMENTS.get(category or "", set())
        for c in raw:
            if c.metadata.get("department") in depts:
                c.score += DEPT_BOOST
        raw.sort(key=lambda c: c.score, reverse=True)
        top = raw[: self.top_k]
        return RetrievalResult(query=query, chunks=top, relevant=[c for c in top if c.score >= self.threshold])
