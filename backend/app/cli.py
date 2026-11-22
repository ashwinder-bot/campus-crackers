"""Admin CLI:  python -m app.cli ingest <url> [--pdfs N]   |   python -m app.cli search "<question>" """
import argparse

from app.core.config import get_settings
from app.database.session import _factory, init_db
from app.services.embeddings.embedder import build_embedder
from app.services.ingestion import pipeline
from app.services.retrieval.classifier import classify
from app.services.retrieval.retriever import Retriever
from app.services.retrieval.vectorstore import VectorStore


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("ingest")
    i.add_argument("urls", nargs="+")
    i.add_argument("--pdfs", type=int, default=0, help="follow up to N PDF links per page")
    s = sub.add_parser("search")
    s.add_argument("question")
    a = ap.parse_args()

    st = get_settings()
    init_db()
    emb, store = build_embedder(st), VectorStore(st.chroma_persist_directory)
    db = _factory()()
    if a.cmd == "ingest":
        for url in a.urls:
            docs, errs = pipeline.ingest_url(db, emb, store, st, url=url, follow_pdfs=a.pdfs > 0, max_pdfs=a.pdfs)
            for d in docs:
                print(f"[{d.status}] {d.doc_type:7} {d.chunk_count:3} chunks  {d.department:24} {d.title[:60]}")
                if d.error:
                    print("    error:", d.error)
            for e in errs:
                print("  ingest error:", e)
    else:
        cat = classify(a.question)
        r = Retriever(emb, store, st.top_k, st.relevance_threshold).retrieve(a.question, cat)
        print(f"category={cat} threshold={st.relevance_threshold} embedder={emb.name}")
        for c in r.chunks:
            flag = "REL" if c in r.relevant else "   "
            print(f"{flag} {c.score:.3f} p{c.metadata.get('page', '-')} {c.metadata.get('title', '')[:50]} :: {c.text[:90]!r}")


if __name__ == "__main__":
    main()
