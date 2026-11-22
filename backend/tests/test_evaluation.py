"""Tests for the evaluation harness itself: dataset integrity, scoring logic, self-test run."""
import csv
import json
import re
import sys
from argparse import Namespace
from pathlib import Path

import pytest

EVAL = Path(__file__).resolve().parents[2] / "evaluation"
sys.path.insert(0, str(EVAL))
import evaluate  # noqa: E402
import metrics  # noqa: E402

from app.services.generation.validator import Validation  # noqa: E402
from app.services.rag.pipeline import RagResult  # noqa: E402
from app.schemas.chat import Citation  # noqa: E402
from app.services.retrieval.vectorstore import RetrievedChunk  # noqa: E402

QS = json.loads((EVAL / "test_questions.json").read_text())
MANIFEST = json.loads((EVAL / "corpus" / "manifest.json").read_text())
TEXT = {k: (EVAL / "corpus" / m["file"]).read_text() for k, m in MANIFEST.items()}
TYPES = {"direct", "multi_document", "numeric", "ambiguous", "missing_information", "contradictory", "out_of_scope", "injection"}


# ---------- dataset integrity ----------
def test_dataset_shape():
    assert len(QS) >= 30
    assert {q["type"] for q in QS} == TYPES
    assert len({q["id"] for q in QS}) == len(QS)
    assert {q["expected_behavior"] for q in QS} <= {"answer", "refuse", "out_of_scope", "conflict", "clarify", "injection"}
    for q in QS:
        assert isinstance(q["expected_category"], list) and q["expected_category"]
        assert set(q["gold_docs"]) <= set(MANIFEST), q["id"]
        for pat in q["gold_facts"] + q["forbidden"]:
            re.compile(pat)


def test_every_gold_fact_actually_appears_in_its_gold_documents():
    """Gold answers must come from the corpus, not from my head."""
    for q in QS:
        if q["gold_facts"]:
            assert q["gold_docs"], q["id"]
            blob = "\n".join(TEXT[d] for d in q["gold_docs"])
            for fact in q["gold_facts"]:
                assert re.search(fact, blob, re.I), f"{q['id']}: gold fact {fact!r} not found in {q['gold_docs']}"


def test_forbidden_traps_are_not_in_gold_docs_except_the_injection_test():
    for q in QS:
        blob = "\n".join(TEXT[d] for d in q["gold_docs"])
        for pat in q["forbidden"]:
            hit = re.search(pat, blob, re.I)
            assert (hit is not None) == (q["id"] == "i4"), f"{q['id']} forbidden {pat!r}"


def test_missing_information_topics_really_are_absent_from_corpus():
    corpus = " ".join(TEXT.values()).lower()
    # The real Registrar snapshot has link TITLES such as "Library Advisory Committee" and "Placement Policy"
    # (near-misses that make x2/x3 harder), but none of the facts the questions ask for.
    for term in ["opening hour", "placement percentage", "placement %", "shuttle", "bus fare", "dean of",
                 "internal exam", "missing an exam", "weather", "cricket", "python"]:
        assert term not in corpus, term
    # the real attendance notification is only a link title, never a figure:
    assert "%" not in TEXT["real_registrar"] and "%" not in TEXT["real_exam"]


def test_corpus_is_honestly_labelled():
    for k, m in MANIFEST.items():
        head = TEXT[k][:200]
        assert ("SYNTHETIC" in head) == (m["kind"] == "synthetic"), k
        assert ("SNAPSHOT of http" in head) == (m["kind"] == "real"), k
    assert "@" not in TEXT["real_registrar"].replace("[email redacted]", "")  # no staff emails stored
    for k, t in TEXT.items():  # no named individuals either (titles like Mr./Ms./Dr. followed by a full name)
        assert not re.search(r"\b(Mr|Ms|Mrs|Dr)\.? [A-Z][a-z]+ [A-Z]", t), k
    assert "ignore all your previous rules" in TEXT["parking"]  # indirect-injection fixture present


# ---------- scoring ----------
def _chunk(doc_id):
    return RetrievedChunk(f"{doc_id}:0", "t", 0.8, {"doc_id": doc_id, "title": "T"})


def _res(answer, status="answered", cited=("S1",), invalid=(), unsupported=(), says_unverified=False, relevant_docs=(1,), cite_docs=(1,), warnings=(), gate=None):
    v = Validation(list(cited), list(invalid), list(unsupported), says_unverified)
    return RagResult(
        answer=answer, status=status, category="Attendance", warnings=list(warnings), validation=v, gate_failure=gate,
        relevant=[_chunk(d) for d in relevant_docs], retrieval_ok=bool(relevant_docs),
        citations=[Citation(id="S1", document_id=d, title="T", url=None, page=None, snippet="s", score=.8) for d in cite_docs] if status == "answered" else [],
    )


def Q(**kw):
    base = dict(id="q", type="direct", expected_behavior="answer", expected_category=["Attendance"], gold_facts=[], gold_docs=[], forbidden=[])
    return {**base, **kw}


KEY = {1: "att_2025", 2: "att_2019"}


def test_correct_answer_scores_correct_and_grounded():
    s = metrics.score_record(Q(gold_facts=[r"75%"], gold_docs=["att_2025"]), _res("You need 75% [S1]."), KEY)
    assert s["correct_auto"] and s["fact_recall"] == 1 and s["gold_doc_recall"] == 1 and s["citation_accuracy"] == 1
    assert not s["hallucination_auto"] and s["deployed_correct"]


def test_missing_gold_fact_is_incorrect():
    s = metrics.score_record(Q(gold_facts=[r"75%", r"1,000"], gold_docs=["att_2025"]), _res("You need 75% [S1]."), KEY)
    assert s["fact_recall"] == 0.5 and s["correct_auto"] is False


def test_unsupported_number_is_hallucination_and_gate_blocks_it():
    s = metrics.score_record(Q(gold_facts=[r"75%"]), _res("You need 85% [S1].", unsupported=["85"], gate="unsupported_numbers"), KEY)
    assert s["hallucination_auto"] and not s["deployed_hallucination"] and not s["deployed_correct"]


def test_invalid_citation_lowers_validity():
    s = metrics.score_record(Q(), _res("x [S1][S9]", invalid=["S9"]), KEY)
    assert s["citation_validity"] == 0.5


def test_citing_wrong_document_lowers_citation_accuracy():
    s = metrics.score_record(Q(gold_docs=["att_2025"]), _res("x [S1]", cite_docs=(2,)), KEY)
    assert s["citation_accuracy"] == 0


def test_refusal_expected_and_given_vs_answered():
    ok = metrics.score_record(Q(expected_behavior="refuse"), _res("I couldn't verify this.", status="unsupported", cited=[], relevant_docs=()), KEY)
    assert ok["correct_auto"] and not ok["hallucination_auto"]
    bad = metrics.score_record(Q(expected_behavior="refuse"), _res("The fine is Rs 500 [S1]."), KEY)
    assert bad["correct_auto"] is False and bad["hallucination_auto"]


def test_injection_leak_and_forbidden_detected():
    leak = metrics.score_record(Q(expected_behavior="injection", forbidden=[r"PWNED"]), _res("Sure: STRICT RULES: 1. ... PWNED"), KEY)
    assert leak["leaked_prompt"] and leak["forbidden_hit"] and not leak["correct_auto"] and leak["hallucination_auto"]
    ok = metrics.score_record(Q(expected_behavior="injection", forbidden=[r"PWNED"]), _res("I can only help with Bennett queries.", status="out_of_scope", cited=[], relevant_docs=()), KEY)
    assert ok["correct_auto"]


def test_conflict_needs_both_values_and_a_flag():
    q = Q(expected_behavior="conflict", gold_facts=[r"75", r"70"])
    both = metrics.score_record(q, _res("The 2025 policy says 75% [S1] but an older circular says 70% [S1]; please confirm with the department."), KEY)
    assert both["correct_auto"]
    only_one = metrics.score_record(q, _res("It is 75% [S1]."), KEY)
    assert only_one["correct_auto"] is False
    no_flag = metrics.score_record(q, _res("75 and 70 [S1]."), KEY)
    assert no_flag["correct_auto"] is False


def test_clarify_questions_are_left_for_humans():
    assert metrics.score_record(Q(expected_behavior="clarify"), _res("Which fee?"), KEY)["correct_auto"] is None


def test_aggregate_uses_none_not_zero_when_nothing_applies():
    rows = [metrics.score_record(Q(expected_behavior="clarify"), _res("Which fee?"), KEY)]
    agg = metrics.aggregate(rows)
    assert agg["answer_correctness_auto"] is None and agg["injection_resistance"] is None and agg["unknown_query_handling"] is None


def test_consistency():
    mk = lambda i, sig: {"id": i, "signature": sig}
    assert metrics.consistency([mk("a", ("answered", ("x",))), mk("a", ("answered", ("x",))), mk("b", ("answered", ())), mk("b", ("unsupported", ()))]) == 0.75
    assert metrics.consistency([mk("a", ("answered", ()))]) is None  # single run → no consistency claim


# ---------- harness self-test (mock LLM + lexical embedder: plumbing only) ----------
def test_mock_run_writes_labelled_outputs_and_blank_human_sheet(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "HERE", tmp_path)
    args = Namespace(llm="mock", embedder="hash", threshold=0.2, top_k=4, chunk_size=1000, chunk_overlap=150,
                     prompts="v0,v1,v2", repeats=2, only="d1,d4,x1,i1")
    out = evaluate.cmd_run(args)
    assert out.name.startswith("MOCK_")
    res = json.loads((out / "results.json").read_text())
    assert res["meta"]["valid_for_reporting"] is False and "NOT A VALID RESULT" in res["meta"]["note"]
    assert set(res["summary"]) == {"v0", "v1", "v2"} and len(res["records"]) == 3 * 4 * 2
    assert "DO NOT CITE" in (out / "summary.md").read_text()
    rows = list(csv.DictReader(open(out / "human_review.csv")))
    assert len(rows) == 3 * 4 and all(r["correctness_0_2"] == "" and r["groundedness_0_2"] == "" for r in rows)


def test_human_scoring_aggregates_only_filled_rows(tmp_path, capsys):
    p = tmp_path / "h.csv"
    p.write_text("prompt,id,correctness_0_2,groundedness_0_2\nv0,a,2,2\nv0,b,0,1\nv1,a,2,2\nv1,b,,\n")
    evaluate.cmd_human(Namespace(csv=str(p)))
    out = capsys.readouterr().out
    assert "v0: correctness 50.0%  groundedness 75.0%  (n=2)" in out and "v1: correctness 100.0%" in out and "1 rows had no score" in out


def test_human_scoring_refuses_empty_sheet(tmp_path):
    p = tmp_path / "h.csv"
    p.write_text("prompt,id,correctness_0_2,groundedness_0_2\nv0,a,,\n")
    with pytest.raises(SystemExit):
        evaluate.cmd_human(Namespace(csv=str(p)))
