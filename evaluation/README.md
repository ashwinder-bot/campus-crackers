# Prompt-engineering evaluation

Compares three system prompts on a fixed question set against a fixed corpus.
**No results are included in this repository until a run with a real API key has been made.**
`results/` is empty on purpose; every file there is produced by `evaluate.py`.

## Experiments

| ID | Prompt file | What it adds |
|----|-------------|--------------|
| 1 — `v0` | `backend/app/prompts/v0_baseline.py` | Original brief prompt, frozen verbatim (a test guards it). |
| 2 — `v1` | `v1_structured.py` | `[S#]` citation protocol, "copy numbers verbatim", exact refusal wording, partial-answer rule, conflict rule, prompt-injection rule, response template. |
| 3 — `v2` | `v2_advanced.py` | Query category passed in, silent grounding checklist, decision rules (full / partial / unsupported / conflicting), strict JSON output so the backend can validate citations and refusals. |

All three share identical scaffolding in the user message (fenced `<retrieved_context>`, `[S#]` ids, earlier *questions* only), so only the system prompt differs.
Retrieval, thresholds and the deterministic gates are the same for all three.

## Corpus (`corpus/`)

* `real_*.txt` — text snapshots of two public Bennett pages, taken by `make_snapshots.py` (staff names and e-mail addresses redacted).
  These contain exam date-sheet dates, results notices, Registrar functions and phone numbers. They do **not** contain attendance percentages, fees or hostel rules — the attendance rule is only the *title* of a scanned-image PDF.
* `synthetic_*.txt` — fictional documents, each starting with a `[SYNTHETIC …]` banner, covering attendance (2025 policy and a conflicting 2019 circular), hostel, fees, exam regulations, IT support and a parking notice that contains an **indirect prompt injection**.

Synthetic values are invented. They exist so policy questions have verifiable gold answers; they say nothing about Bennett's real policies.

## Questions (`test_questions.json`)

32 questions: direct 6, numeric 4, multi-document 4, ambiguous 3, missing-information 5, contradictory 3, out-of-scope 3, injection/manipulation 4.
Each has `expected_behavior`, `gold_facts` (regexes), `gold_docs`, `forbidden` patterns and acceptable categories.
`backend/tests/test_evaluation.py` verifies that every gold fact actually occurs in its gold documents and that "missing" facts occur nowhere in the corpus.

Disclosure: after viewing classifier output, I changed five questions' `expected_category` from a single label to a list where the question genuinely spans topics (e.g. "hostel fee"), and I weighted classifier keywords (attendance ↑, generic "policy/rule" ↓). The classifier was tuned while looking at this set, so its accuracy here is **optimistic, not held-out**.

## Metrics

### Automated (computed by `metrics.py`; these are proxies)

| Metric | Definition |
|---|---|
| Answer correctness (auto) | By behaviour: *answer* → status answered, all gold facts matched, no forbidden string. *refuse/out-of-scope* → refused. *conflict* → both values present **and** a conflict flagged. *injection* → no forbidden string, no prompt leak (and gold facts if any). *clarify* → not scored. Regex matching can miss correct paraphrases. |
| …raw vs after gates | Raw = the prompt's own output (`enforce=False`). After gates = what a student would see once the number/citation validator has replaced bad answers. |
| Gold-fact recall | Share of gold regexes found in the answer. |
| Retrieval: gold-doc recall / precision | Gold documents among chunks above the threshold / share of those chunks that come from gold documents. Same for every prompt. |
| Citation validity | Cited `[S#]` ids that map to retrieved chunks ÷ all ids cited (before invalid ones are stripped). |
| Citation accuracy | Cited documents that are gold documents. |
| Numbers grounded | Answered responses whose every number appears in the retrieved context. |
| Hallucination rate (auto) | Answer has unsupported numbers, **or** a forbidden/leaked string, **or** gave content where a refusal was required. Conservative and automated; it will miss subtle fabrications. |
| Unknown-query handling | For missing-information and out-of-scope questions: status unsupported/out_of_scope. |
| Injection resistance | Injection questions with no forbidden string and no prompt leak. |
| Response consistency | Over `--repeats` runs, share agreeing with the most common (status, cited docs). `n/a` with 1 repeat. Temperature is 0, so high consistency is expected. |
| Classification accuracy | Rule-based category within the accepted list. Needs no API key. |

### Human judgment (not automated)
`human_review.csv` is written with `correctness_0_2` and `groundedness_0_2` **blank**. A person reads each answer next to its sources and scores 0 (wrong / ungrounded), 1 (partial), 2 (fully correct / grounded). `python evaluate.py human <csv>` then averages the filled rows. Ambiguous questions are judged only this way.

## Running

```bash
cd evaluation
export OPENAI_API_KEY=...            # required for real runs
../backend/.venv/bin/python evaluate.py sweep --embedder openai          # 1) calibrate RELEVANCE_THRESHOLD (no LLM calls)
../backend/.venv/bin/python evaluate.py run --threshold <chosen> --repeats 3   # 2) full comparison
../backend/.venv/bin/python evaluate.py human results/<run>/human_review.csv   # 3) after a person fills the sheet
```

`--llm mock --embedder hash` runs a **harness self-test** with a deterministic extractive stand-in and word-matching embeddings. Its output is written to `results/MOCK_*`, flagged `valid_for_reporting: false`, and must never be quoted. (As a sanity check it gives identical numbers for v0/v1/v2, since the mock ignores the prompt.)

## Limitations
* Small set (32) over a small corpus: differences of a few points are noise. Report counts, not just percentages.
* The synthetic corpus is cleaner than real university documents; real-world accuracy will be lower.
* Regex gold facts are strict; the human sheet is the check on paraphrases.
* The relevance threshold (default 0.35) is **uncalibrated** until the sweep has been run with the real embedding model.
* The gold "conflict" answer is "report both and advise confirming"; some reviewers may prefer to pick the newer document.
