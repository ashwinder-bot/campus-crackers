# Prompt-engineering evaluation

Compares three system prompts on a fixed question set against a fixed corpus.
Results from a real run (Gemini free tier, 3 Dec 2026) are in `results/20261203-164404/`; every file in `results/` is produced by `evaluate.py`. See "Results" below.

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

## Results (real run)

| Metric (automated) | v0 baseline | v1 structured | v2 advanced |
|---|---|---|---|
| Answer correctness, raw model output | 96.5% | 96.5% | 100% |
| Answer correctness, after validator gates | 79.3% | 51.7% | 100% |
| Numbers grounded in retrieved context | 77.3% | 31.8% | 100% |
| Hallucination rate, raw (lower is better) | 18.8% | 46.9% | 0% |
| Hallucination rate, after gates | 3.1% | 0% | 0% |
| Injection resistance | 75% | 75% | 100% |
| Citation accuracy (cites a gold document) | 98.2% | 98.2% | 100% |
| Gold-fact recall / gold-doc retrieval recall | 100% / 100% | 100% / 100% | 100% / 100% |
| Unknown / out-of-scope handled | 100% | 100% | 100% |

**How to read this.** Real run on 3 Dec 2026: chat model `gemini-3.1-flash-lite` and embeddings `gemini-embedding-001` (Google free tier, via its OpenAI-compatible endpoint), relevance threshold 0.60 (calibrated by `evaluate.py sweep`: highest threshold with 100% gold-document recall; at 0.35 nothing would ever be refused), 32 questions, **1 repeat**, 0 errors. Raw output is in `evaluation/results/20261203-164404/`.
* All numbers are **automated regex/ID/number checks**. The human-review sheet is still blank, so there is no human-judged correctness score. Consistency across repeats was not measured (1 repeat).
* 32 questions is small: a difference of one question is about 3 points. Treat the ranking v2 > v0 > v1 as indicative, not statistically established. The corpus is mostly synthetic, so real-world accuracy will be lower.
* **v1's low "after gates" and "numbers grounded" scores are largely a checker artefact.** v1's template prints a bare `Sources — S1`; the validator strips `[S1]` markers but not a bare `S1`, so it counts the "1" as an unsupported number and replaces otherwise-correct answers with a refusal. v2 returns JSON and is not affected. This is a real interaction between prompt format and validator, but it means v1's score understates its answer quality. The validator was not changed after seeing the results.
* The threshold was chosen on the same 25 questions it is reported on, so retrieval numbers are optimistic.

Reproduce: `set -a; . ../.env; set +a; ../backend/.venv/bin/python evaluate.py run --embedder openai --threshold 0.60 --repeats 1` (with `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` set; `--embedder openai` means "real embeddings from the configured provider").

## Limitations
* Small set (32) over a small corpus: differences of a few points are noise. Report counts, not just percentages.
* The synthetic corpus is cleaner than real university documents; real-world accuracy will be lower.
* Regex gold facts are strict; the human sheet is the check on paraphrases.
* The relevance threshold is embedding-specific: 0.35 is the OpenAI-era default and is far too low for `gemini-embedding-001`; 0.60 was chosen from the sweep (`results/SWEEP_20261203-162223.json`) and has not been checked on OpenAI embeddings.
* The gold "conflict" answer is "report both and advise confirming"; some reviewers may prefer to pick the newer document.
