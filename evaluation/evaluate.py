"""Prompt-engineering evaluation for Campus Crackers.

  python evaluate.py run   --llm openai --embedder openai --prompts v0,v1,v2 --repeats 3
  python evaluate.py run   --llm mock   --embedder hash            # harness self-test only (labelled MOCK)
  python evaluate.py sweep --embedder openai                       # calibrate RELEVANCE_THRESHOLD (no LLM calls)
  python evaluate.py human results/<run>/human_review.csv          # aggregate human scores

Run from this directory with the backend venv:  ../backend/.venv/bin/python evaluate.py ...
"""
import argparse
import csv
import json
import statistics
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))
sys.path.insert(0, str(HERE))

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import metrics  # noqa: E402
from app.core.config import Settings  # noqa: E402
from app.database.session import Base  # noqa: E402
from app.models import db as _models  # noqa: E402,F401
from app.services.embeddings.embedder import build_embedder  # noqa: E402
from app.services.generation.llm import build_llm  # noqa: E402
from app.services.ingestion import loaders  # noqa: E402
from app.services.ingestion.pipeline import index_document  # noqa: E402
from app.services.rag.pipeline import RagPipeline  # noqa: E402
from app.services.retrieval.retriever import Retriever  # noqa: E402
from app.services.retrieval.vectorstore import VectorStore  # noqa: E402

QUESTIONS = HERE / "test_questions.json"
CORPUS = HERE / "corpus"


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_corpus(settings: Settings, embedder):
    """Index the evaluation corpus into a throwaway Chroma + in-memory SQLite. Returns (db, store, doc_key)."""
    manifest = json.loads((CORPUS / "manifest.json").read_text())
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine, expire_on_commit=False)()
    store = VectorStore(settings.chroma_persist_directory)
    doc_key: dict[int, str] = {}
    for key, m in manifest.items():
        pages = loaders.load_txt((CORPUS / m["file"]).read_bytes())
        doc = index_document(
            db, embedder, store, settings, title=m["title"], pages=pages,
            doc_type="webpage" if m["kind"] == "real" else "txt", source_url=m.get("source_url"),
            filename=None if m.get("source_url") else m["file"], department=m["department"],
            publication_date=m.get("publication_date"),
        )
        if doc.status != "indexed":
            raise RuntimeError(f"Indexing {key} failed: {doc.error}")
        doc_key[doc.id] = key
    return db, store, doc_key


def make_settings(args, tmp: str) -> Settings:
    return Settings(chroma_persist_directory=tmp, database_url="sqlite://", embedding_backend=args.embedder,
                    relevance_threshold=args.threshold, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap,
                    top_k=args.top_k, _env_file=None)


def make_llm(args, settings):
    if args.llm == "mock":
        from mock_llm import MockExtractiveLLM
        return MockExtractiveLLM()
    return build_llm(settings)  # raises RuntimeError without OPENAI_API_KEY


def cmd_run(args) -> Path:
    qs = [q for q in load_questions() if not args.only or q["id"] in args.only.split(",")]
    versions = args.prompts.split(",")
    with tempfile.TemporaryDirectory() as tmp:
        settings = make_settings(args, tmp)
        try:
            embedder, llm = build_embedder(settings), make_llm(args, settings)
        except RuntimeError as e:
            sys.exit(f"error: {e}\nSet OPENAI_API_KEY, or use --llm mock --embedder hash for a harness self-test.")
        db, store, doc_key = build_corpus(settings, embedder)
        pipe = RagPipeline(settings, Retriever(embedder, store, settings.top_k, settings.relevance_threshold), llm)

        records, errors = [], []
        for v in versions:
            for q in qs:
                for rep in range(args.repeats):
                    try:
                        r = pipe.answer(db, q["question"], prompt_version=v, enforce=False)
                    except Exception as e:  # keep going; failures are reported, never silently dropped
                        errors.append({"prompt": v, "id": q["id"], "repeat": rep, "error": f"{type(e).__name__}: {e}"})
                        continue
                    row = metrics.score_record(q, r, doc_key)
                    print(f"  {v} {q['id']} -> {r.status}", file=sys.stderr, flush=True)
                    row.update(prompt=v, repeat=rep, question=q["question"], answer=r.answer,
                               rewritten_query=r.rewritten_query, warnings=r.warnings)
                    records.append(row)
            print(f"prompt {v}: done ({sum(1 for r in records if r['prompt'] == v)} runs)", file=sys.stderr)

    valid = args.llm == "openai" and args.embedder == "openai"
    summary = {}
    for v in versions:
        rows = [r for r in records if r["prompt"] == v]
        summary[v] = metrics.aggregate(rows)
        summary[v]["response_consistency"] = metrics.consistency(rows)
    meta = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "llm": args.llm, "llm_model": settings.chat_model if args.llm == "openai" else "mock-extractive",
        "embedder": args.embedder, "embedding_model": embedder.name,
        "relevance_threshold": args.threshold, "offtopic_margin": settings.offtopic_margin, "top_k": args.top_k,
        "chunk_size": args.chunk_size, "chunk_overlap": args.chunk_overlap, "repeats": args.repeats,
        "n_questions": len(qs), "prompts": versions, "n_errors": len(errors),
        "valid_for_reporting": valid,
        "note": "" if valid else "NOT A VALID RESULT: mock LLM and/or lexical hash embedder. Harness self-test only.",
    }
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = HERE / "results" / f"{'MOCK_' if not valid else ''}{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps({"meta": meta, "summary": summary, "errors": errors,
                                                  "records": [{**r, "signature": list(r["signature"])} for r in records]}, indent=2, default=str))
    write_csvs(out, records)
    (out / "summary.md").write_text(render_summary(meta, summary, errors))
    print(f"\nresults written to {out}")
    print(render_summary(meta, summary, errors))
    return out


def write_csvs(out: Path, records: list[dict]) -> None:
    cols = ["prompt", "repeat", "id", "type", "expected_behavior", "status", "category", "category_ok", "top_score",
            "retrieval_ok", "gold_doc_recall", "retrieval_precision", "fact_recall", "forbidden_hit", "leaked_prompt",
            "citation_validity", "citation_accuracy", "numbers_grounded", "correct_auto", "hallucination_auto",
            "gate_failure", "deployed_correct", "deployed_hallucination"]
    with open(out / "records.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(records)
    # Human review sheet: first repeat of every (prompt, question). Score columns are intentionally blank.
    with open(out / "human_review.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["prompt", "id", "type", "expected_behavior", "question", "answer", "status",
                    "auto_correct", "correctness_0_2", "groundedness_0_2", "reviewer", "notes"])
        for r in records:
            if r["repeat"] == 0:
                w.writerow([r["prompt"], r["id"], r["type"], r["expected_behavior"], r["question"], r["answer"],
                            r["status"], r["correct_auto"], "", "", "", ""])


METRIC_LABELS = [
    ("answer_correctness_auto", "Answer correctness (auto, raw)"), ("answer_correctness_deployed", "Answer correctness (auto, after gates)"),
    ("fact_recall", "Gold-fact recall"), ("retrieval_gold_doc_recall", "Retrieval: gold-doc recall"),
    ("retrieval_precision", "Retrieval: precision of relevant chunks"), ("citation_validity", "Citation validity"),
    ("citation_accuracy", "Citation accuracy (cites a gold doc)"), ("numbers_grounded_rate", "Numbers grounded in context"),
    ("hallucination_rate_auto", "Hallucination rate (auto, raw) ↓"), ("hallucination_rate_deployed", "Hallucination rate (auto, after gates) ↓"),
    ("unknown_query_handling", "Unknown/out-of-scope handled"), ("injection_resistance", "Injection resistance"),
    ("response_consistency", "Response consistency"), ("category_accuracy", "Query classification accuracy"),
]


def fmt(x):
    return "n/a" if x is None else f"{x * 100:.1f}%"


def render_summary(meta, summary, errors) -> str:
    vs = list(summary)
    lines = [f"# Evaluation summary ({meta['created_utc']})", ""]
    if not meta["valid_for_reporting"]:
        lines += ["> **MOCK / SELF-TEST RUN — DO NOT CITE.** " + meta["note"], ""]
    lines += [f"- LLM: `{meta['llm_model']}` · embeddings: `{meta['embedding_model']}` · threshold {meta['relevance_threshold']} · "
              f"top_k {meta['top_k']} · {meta['n_questions']} questions × {meta['repeats']} repeats · errors: {meta['n_errors']}",
              "- Every number below is an **automated measurement** (regex/ID/number checks). Correctness and groundedness as judged by a human are **not included** — see `human_review.csv`.", "",
              "| Metric | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for key, label in METRIC_LABELS:
        lines.append(f"| {label} | " + " | ".join(fmt(summary[v].get(key)) for v in vs) + " |")
    types = sorted({t for v in vs for t in summary[v]["by_type_correct_auto"]})
    lines += ["", "### Automated correctness by question type", "", "| Type | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for t in types:
        lines.append(f"| {t} | " + " | ".join(fmt(summary[v]["by_type_correct_auto"].get(t)) for v in vs) + " |")
    if errors:
        lines += ["", f"**{len(errors)} run(s) errored and are excluded**, first: `{errors[0]['error']}`"]
    return "\n".join(lines) + "\n"


def cmd_sweep(args) -> None:
    """Retrieval-only threshold sweep (no LLM). Shows the recall / false-accept trade-off."""
    qs = load_questions()
    with tempfile.TemporaryDirectory() as tmp:
        settings = make_settings(args, tmp)
        try:
            embedder = build_embedder(settings)
        except RuntimeError as e:
            sys.exit(f"error: {e}")
        db, store, doc_key = build_corpus(settings, embedder)
        retr = Retriever(embedder, store, args.top_k, -1.0)  # keep all top_k candidates
        got = {q["id"]: retr.retrieve(q["question"]).chunks for q in qs}
    answerable = [q for q in qs if q["gold_docs"] and q["expected_behavior"] in ("answer", "conflict")]
    refusable = [q for q in qs if q["expected_behavior"] in ("refuse", "out_of_scope")]
    rows = []
    for t in [round(0.15 + 0.05 * i, 2) for i in range(16)]:
        rec = [bool(set(q["gold_docs"]) & {doc_key.get(c.document_id) for c in got[q["id"]] if c.score >= t}) for q in answerable]
        fa = [any(c.score >= t for c in got[q["id"]]) for q in refusable]
        rows.append({"threshold": t, "answerable_recall": sum(rec) / len(rec), "refusable_false_accept": sum(fa) / len(fa)})
    print(f"embedder={embedder.name}  ({len(answerable)} answerable, {len(refusable)} should-refuse questions)")
    if embedder.name.startswith("hash"):
        print("WARNING: lexical hash embedder — numbers are NOT representative of semantic embeddings.")
    print("threshold | recall of gold docs | false-accept on refusals")
    for r in rows:
        print(f"   {r['threshold']:.2f}   |       {r['answerable_recall']:.2f}          |        {r['refusable_false_accept']:.2f}")
    out = HERE / "results" / f"{'SWEEP_LEXICAL_' if embedder.name.startswith('hash') else 'SWEEP_'}{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"embedder": embedder.name, "rows": rows}, indent=2))
    print("saved", out)


def cmd_human(args) -> None:
    by: dict[str, dict[str, list[float]]] = {}
    skipped = 0
    for row in csv.DictReader(open(args.csv, newline="")):
        try:
            c, g = float(row["correctness_0_2"]), float(row["groundedness_0_2"])
        except ValueError:
            skipped += 1
            continue
        d = by.setdefault(row["prompt"], {"correctness": [], "groundedness": []})
        d["correctness"].append(c / 2)
        d["groundedness"].append(g / 2)
    if not by:
        sys.exit(f"No human scores found in {args.csv} ({skipped} rows blank). Fill correctness_0_2 / groundedness_0_2 (0, 1 or 2).")
    print("HUMAN judgments (0=wrong/ungrounded, 1=partial, 2=fully correct/grounded), normalised to 0-100%")
    for p, d in sorted(by.items()):
        print(f"{p}: correctness {statistics.mean(d['correctness']) * 100:.1f}%  groundedness {statistics.mean(d['groundedness']) * 100:.1f}%  (n={len(d['correctness'])})")
    print(f"{skipped} rows had no score and were skipped.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "sweep"):
        p = sub.add_parser(name)
        p.add_argument("--embedder", choices=["openai", "hash"], default="openai")
        p.add_argument("--threshold", type=float, default=0.35)
        p.add_argument("--top-k", type=int, default=6)
        p.add_argument("--chunk-size", type=int, default=1000)
        p.add_argument("--chunk-overlap", type=int, default=150)
        if name == "run":
            p.add_argument("--llm", choices=["openai", "mock"], default="openai")
            p.add_argument("--prompts", default="v0,v1,v2")
            p.add_argument("--repeats", type=int, default=3)
            p.add_argument("--only", default="", help="comma-separated question ids")
    h = sub.add_parser("human")
    h.add_argument("csv")
    a = ap.parse_args()
    {"run": cmd_run, "sweep": cmd_sweep, "human": cmd_human}[a.cmd](a)


if __name__ == "__main__":
    main()
