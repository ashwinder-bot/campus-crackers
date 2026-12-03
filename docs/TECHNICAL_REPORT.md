# Campus Crackers — Technical Report

**Project:** AI-powered Bennett University helpdesk (RAG) · **Category:** Prompt Engineering / Generative AI
**Deliverable type:** App with code · **Date:** 22 November 2026

> **Status in one paragraph.** The application, its tests and an evaluation harness are built and working, and a real prompt comparison has been run with Google Gemini (`gemini-3.1-flash-lite` chat, `gemini-embedding-001` embeddings, free tier) on 3 December 2026 (section 5.4). OpenAI itself was not used (no key), though the code supports it. Results are automated metrics only, from one repeat of 32 questions; no human-judged scores exist yet. Nothing in this report was estimated or invented.

## 1. Problem

Bennett University information (examination rules and date sheets, fees, hostel policy, attendance, registrar notices, department contacts) is spread over webpages and PDFs. A general chatbot is dangerous here: an invented fee, date or rule can cost a student money or an exam. The system must answer **only** from official documents, cite them, and say "I couldn't verify this" otherwise.

## 2. Architecture

<!--ARCH_DIAGRAM-->

**Flow of one question.**

1. *Classify* the question (rule-based: Academics, Examination, Fees & Finance, Hostel, Attendance, University Policies, Registrar, IT Support, General). Detect prompt-injection patterns.
2. *Rewrite* follow-ups into standalone queries (using earlier student questions only, never earlier answers).
3. *Retrieve* top-k chunks from ChromaDB by cosine similarity, keep those above a configurable threshold. A question with no university wording needs a higher score (+0.15).
4. **Gate 1 (no model call):** nothing relevant → fixed "couldn't verify" message (plus a pointer to an indexed department page if one exists), or a scope message for off-topic and injection attempts.
5. *Generate* with the selected prompt. Retrieved text is fenced as data and cannot forge the fence tags.
6. **Gate 2:** the model says it cannot verify → returned as unsupported with no citations.
7. **Gate 3 (plain code, not the model):** each cited id must map to a retrieved chunk (invalid ids are removed); every number in the answer must appear in the retrieved text; at least one valid citation is required. Failures return a safe message.
8. A heuristic flags different percentages across documents (possible contradiction) and tells the model and the user.

Ingestion accepts PDF, DOCX, TXT (validated by extension *and* content, size-limited) and public pages on an allow-list of hosts. Every document stores title, source URL, department, type, page numbers (PDFs), publication date (only if supplied) and last-indexed time.

## 3. Tools and models

| Layer | Choice |
|---|---|
| Answer model | Google `gemini-3.1-flash-lite` (used for the real run; free tier) or OpenAI `gpt-4o-mini` (supported, not run); temperature 0; switch with `LLM_PROVIDER` |
| Embeddings | Google `gemini-embedding-001` (used for the real run) or OpenAI `text-embedding-3-small` (supported, not run) |
| Vector DB | ChromaDB (persistent, cosine) |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2 (SQLite; PostgreSQL by changing `DATABASE_URL`) |
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS 4, Lucide, react-markdown |
| Text processing | pypdf, python-docx, BeautifulSoup, LangChain text splitter (splitting only) |
| Testing | pytest, Vitest + Testing Library, FastAPI TestClient |
| Deployment | Single Docker image (FastAPI serves the API and the exported Next.js site) + docker-compose + Render blueprint; offline `DEMO_MODE` for use without an API key |

Development assistant: the code was written with Claude Code (Claude Sonnet 5.5).

## 4. Prompt design

Three system prompts are kept side by side; the user-message scaffolding (fenced `<retrieved_context>` with `[S#]` ids, earlier *questions* only, topic hint) is identical so that only the system prompt differs.

| Version | Design |
|---|---|
| **v0 baseline** | The original brief prompt, frozen verbatim (a test fails if it changes): ten strict rules and a four-part answer format. |
| **v1 structured** | Adds a machine-checkable citation protocol (`[S#]` after every factual sentence), "copy numbers verbatim, never compute", exact refusal wording, a partial-answer rule, a conflict rule, an injection rule, "only mention contacts that appear in the context", and a response template. |
| **v2 advanced** | Adds the classified topic, a silent grounding checklist, explicit decision rules (fully / partly / un- supported, conflicting) and strict JSON output (`answerable`, `confidence`, `contradiction`, `citations`, `answer`) so code can validate it. |

A fourth, small prompt rewrites follow-up questions into standalone search queries.

**Why these changes.** The baseline asks for citations but gives code no way to check them; it forbids invented numbers but nothing verifies that. v1 and v2 were designed to make those claims checkable. **They were designed from known failure modes of the baseline, not from observed failures of a live model; the live comparison in section 5.4 was run afterwards and did not change them.** The reasoning behind each version is recorded in the iteration log (Milestone 2, section 3).

## 5. Test results

### 5.1 Automated test suites (all executed)
* Backend: **95 tests pass** (on both Python 3.12 and 3.14). They cover ingestion, chunking, PDF/DOCX/TXT loaders, retrieval and thresholds, classification, the refusal gates, citation-to-chunk mapping, prompt-injection handling, auth, feedback, analytics arithmetic, a thread-safety regression, citation-snippet selection, demo mode and static serving, and the integrity of the evaluation dataset (every gold fact must exist in its source document).
* Frontend: **25 tests pass** (chat, citations, errors/retry, history, feedback, Knowledge Base filters, admin flows); ESLint, TypeScript and the production build are clean.
* These use a scripted fake LLM and an offline word-matching embedder. **They prove the plumbing and gates; they do not measure answer quality.**

### 5.2 Test table (23 inputs, actually run)
Normal, edge and invalid inputs were sent to the real app; outputs were recorded by script, not by hand (`docs/TEST_TABLE.md`). Configuration: offline lexical embedder + extractive mock model (not a real model).

**Two runs, both reported.**
* *Run 1* (basic word-matching embedder, threshold 0.25 chosen in advance): **19 passed, 4 failed** — one retrieval miss (hostel gate times) and three should-refuse questions (exact fine for missing an internal exam, library opening hours, current Dean of the School of Law) that scored above the threshold because common words counted as evidence.
* Between runs the offline embedder was **improved generically** (stop-word removal and light plural stemming, no question-specific tuning) and its threshold was re-chosen with the calibration sweep by a fixed rule (highest recall with zero false-accepts on the 32-question set: 0.20). This was done so the offline demo deployment gives sensible results without an API key.
* *Run 2* (final, in the table): **21 passed, 2 failed.**
  * Row 1 (hostel gate times): retrieval miss, the system refuses instead of answering.
  * Row 8 (library opening hours): the real Registrar snapshot contains the link title "Library Advisory Committee", a near-miss that passes the threshold, so the extractive stand-in answered. A real model following the prompt's refusal rule would be expected to refuse, but that has not been tested.

*Interpretation:* these results describe the offline stand-in, not the real system. The threshold is only as reliable as the embedder, so it must be calibrated with the real embedding model before trusting refusals (`evaluate.py sweep`). The table was effectively tuned once on the same question set it reports, so treat run 2 as a plumbing check, not a held-out result.

### 5.3 Real-source ingestion check (executed)
Two real Bennett pages (Examination Department, Registrar Office) and the first six PDF links on each were fetched and indexed: **8 documents** (2 pages, 6 PDFs, 54 chunks). **6 of the 12 PDFs had no text layer (scanned images)** and were rejected, including the minimum-attendance notification, the exam General Instructions and the even-semester date sheet. The assistant therefore cannot currently answer from those documents.

### 5.4 Prompt comparison (real run, Gemini)
A 32-question evaluation (direct, numeric, multi-document, ambiguous, missing-information, contradictory, out-of-scope, injection including a poisoned document) over a corpus of two real page snapshots and seven clearly labelled synthetic documents is implemented (`evaluation/`). It measures correctness, retrieval, citation validity/accuracy, number grounding, hallucination, unknown-query handling, injection resistance and consistency for v0/v1/v2, and writes a blank human-review sheet. It was run on all three prompts (96 runs, 0 errors).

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

## 6. Limitations
* **Real run used Gemini, not OpenAI**, with automated metrics only, 1 repeat and 32 questions; human-judged quality is unmeasured. The 0.60 threshold is specific to Gemini embeddings and was tuned on the evaluation questions.
* **No OCR:** scanned PDFs are skipped (6 of 12 on the real pages).
* The number validator can wrongly reject a correct answer that writes a number in words or does arithmetic (deliberate: accuracy over coverage).
* Publication dates are not extracted, so conflicts are reported, not resolved.
* Single admin account over HTTP Basic; no database migrations; English only; no rate limiting.
* The rule-based classifier was tuned while looking at the evaluation questions, so its 32/32 accuracy is optimistic, not held-out.
* The evaluation set is small (32) and its policy documents are synthetic, so it will overstate real-world accuracy.
* The UI was verified by component tests and HTTP checks but has not been visually inspected in a browser.
* A student project, not an official Bennett University service.
