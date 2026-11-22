# Campus Crackers — Technical Report

**Project:** AI-powered Bennett University helpdesk (RAG) · **Category:** Prompt Engineering / Generative AI
**Deliverable type:** App with code · **Date:** 22 November 2026

> **Status in one paragraph.** The application, its tests and an evaluation harness are built and working. **No call to the OpenAI API has been made**, because no API key was available during development. Everything below that depends on a real language model or real embeddings (answer quality, the prompt comparison, the retrieval threshold) is therefore **unmeasured**, and is marked as such. Nothing in this report was estimated or invented.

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
| Answer model | OpenAI `gpt-4o-mini` (default, configurable), temperature 0 — **not yet run** |
| Embeddings | OpenAI `text-embedding-3-small` (default, configurable) — **not yet run** |
| Vector DB | ChromaDB (persistent, cosine) |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2 (SQLite; PostgreSQL by changing `DATABASE_URL`) |
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS 4, Lucide, react-markdown |
| Text processing | pypdf, python-docx, BeautifulSoup, LangChain text splitter (splitting only) |
| Testing | pytest, Vitest + Testing Library, FastAPI TestClient |
| Deployment files | Dockerfiles + docker-compose (images build and start; verified separately) |

Development assistant: the code was written with Claude Code (Claude Sonnet 5.5).

## 4. Prompt design

Three system prompts are kept side by side; the user-message scaffolding (fenced `<retrieved_context>` with `[S#]` ids, earlier *questions* only, topic hint) is identical so that only the system prompt differs.

| Version | Design |
|---|---|
| **v0 baseline** | The original brief prompt, frozen verbatim (a test fails if it changes): ten strict rules and a four-part answer format. |
| **v1 structured** | Adds a machine-checkable citation protocol (`[S#]` after every factual sentence), "copy numbers verbatim, never compute", exact refusal wording, a partial-answer rule, a conflict rule, an injection rule, "only mention contacts that appear in the context", and a response template. |
| **v2 advanced** | Adds the classified topic, a silent grounding checklist, explicit decision rules (fully / partly / un- supported, conflicting) and strict JSON output (`answerable`, `confidence`, `contradiction`, `citations`, `answer`) so code can validate it. |

A fourth, small prompt rewrites follow-up questions into standalone search queries.

**Why these changes.** The baseline asks for citations but gives code no way to check them; it forbids invented numbers but nothing verifies that. v1 and v2 were designed to make those claims checkable. **They were designed from known failure modes of the baseline, not from observed failures of a live model — no live comparison has been run yet.** The reasoning behind each version is recorded in the iteration log (Milestone 2, section 3).

## 5. Test results

### 5.1 Automated test suites (all executed)
* Backend: **87 tests pass** (on both Python 3.12 and 3.14). They cover ingestion, chunking, PDF/DOCX/TXT loaders, retrieval and thresholds, classification, the refusal gates, citation-to-chunk mapping, prompt-injection handling, auth, feedback, analytics arithmetic, a thread-safety regression, citation-snippet selection, and the integrity of the evaluation dataset (every gold fact must exist in its source document).
* Frontend: **23 tests pass** (chat, citations, errors/retry, history, feedback, Knowledge Base filters, admin flows); ESLint, TypeScript and the production build are clean.
* These use a scripted fake LLM and an offline word-matching embedder. **They prove the plumbing and gates; they do not measure answer quality.**

### 5.2 Test table (23 inputs, actually run)
Normal, edge and invalid inputs were sent to the real app; outputs were recorded by script, not by hand (`docs/TEST_TABLE.md`). Configuration: offline lexical embedder + extractive mock model, threshold 0.25 (chosen before running).

**19 passed, 4 failed.** All 4 failures come from the offline embedder, not from a real one:
* 1 retrieval miss (hostel gate times were not retrieved, so the system refused).
* 3 questions that should be refused ("exact fine for missing an internal exam", "library opening hours", "current Dean of the School of Law") scored just above the threshold because the word-matching embedder is influenced by common words, so a chunk was passed to the model.

*Interpretation:* the relevance threshold is only as reliable as the embedder, so a threshold must be calibrated with the real embedding model before trusting refusals (`evaluate.py sweep`). With a real model, a second line of defence (the prompt's refusal rule and the validator) also applies, which this offline configuration cannot show.

### 5.3 Real-source ingestion check (executed)
Two real Bennett pages (Examination Department, Registrar Office) and the first six PDF links on each were fetched and indexed: **8 documents** (2 pages, 6 PDFs, 54 chunks). **6 of the 12 PDFs had no text layer (scanned images)** and were rejected, including the minimum-attendance notification, the exam General Instructions and the even-semester date sheet. The assistant therefore cannot currently answer from those documents.

### 5.4 Prompt comparison (NOT RUN)
A 32-question evaluation (direct, numeric, multi-document, ambiguous, missing-information, contradictory, out-of-scope, injection including a poisoned document) over a corpus of two real page snapshots and seven clearly labelled synthetic documents is implemented (`evaluation/`). It measures correctness, retrieval, citation validity/accuracy, number grounding, hallucination, unknown-query handling, injection resistance and consistency for v0/v1/v2, and writes a blank human-review sheet. **It has not been run against a real model, so this report contains no comparison numbers.**

## 6. Limitations
* **Never run against OpenAI.** Answer quality, retrieval quality and the 0.35 default threshold are unverified.
* **No OCR:** scanned PDFs are skipped (6 of 12 on the real pages).
* The number validator can wrongly reject a correct answer that writes a number in words or does arithmetic (deliberate: accuracy over coverage).
* Publication dates are not extracted, so conflicts are reported, not resolved.
* Single admin account over HTTP Basic; no database migrations; English only; no rate limiting.
* The rule-based classifier was tuned while looking at the evaluation questions, so its 32/32 accuracy is optimistic, not held-out.
* The evaluation set is small (32) and its policy documents are synthetic, so it will overstate real-world accuracy.
* The UI was verified by component tests and HTTP checks but has not been visually inspected in a browser.
* A student project, not an official Bennett University service.
