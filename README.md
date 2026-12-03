# Campus Crackers

An AI-powered helpdesk for **Bennett University** students (Prompt Engineering / Generative AI / RAG course project).
Students ask questions in natural language and get short answers **grounded in official university documents**, with clickable citations. When the documents don't contain the answer, the assistant says so instead of guessing.

> **Project status.** The application, tests and evaluation harness are complete and have now been **run against a real model**: a 32-question prompt comparison using Google Gemini (`gemini-3.1-flash-lite` + `gemini-embedding-001`, free tier) is in `evaluation/results/20261203-164404/` and summarised in [Evaluation results](#evaluation-results). Limits: automated metrics only (the human-review sheet is blank), 1 repeat, 32 questions, mostly synthetic corpus. **OpenAI itself has not been run**, though the code supports it (`LLM_PROVIDER=openai`). The unit tests still use a fake LLM and word-matching embedder.

## Problem statement

University information is scattered across webpages and PDFs: examination rules and date sheets, fees, hostel policies, attendance requirements, registrar notices and department contacts. Students search several sources or contact several offices. A generic chatbot is worse than useless here, because an invented fee, date or rule can cost a student real money or an exam.

## Solution

1. Official pages and documents are fetched, cleaned, chunked and embedded into a vector database.
2. A question is classified, rewritten if it is a follow-up, embedded, and matched against the chunks.
3. **Only if relevant chunks clear a similarity threshold** is the language model called, and it may use only those chunks.
4. The answer is checked by code (not by the model): citations must map to retrieved chunks and every number must appear in the sources. Otherwise the answer is replaced by a safe message.

### Architecture

```mermaid
flowchart LR
  subgraph FE[Next.js frontend]
    UI[Chat UI / Knowledge Base / Admin]
  end
  subgraph BE[FastAPI backend]
    API[REST API]
    CLS[Query classifier + injection / scope heuristics]
    RET[Retriever: rewrite, embed, search, threshold]
    GATE{Relevant chunks?}
    FB[Fixed refusal + department pointer]
    GEN[LLM generation: prompt v0 / v1 / v2]
    VAL[Validator: citation ids, number grounding, conflicts]
    ING[Ingestion: web, PDF, DOCX, TXT]
  end
  UI -->|REST| API --> CLS --> RET --> GATE
  GATE -- no --> FB --> API
  GATE -- yes --> GEN --> VAL --> API
  ING --> CH[Clean and chunk] --> EMB[OpenAI embeddings] --> VDB[(ChromaDB)]
  RET <--> VDB
  RET --> EMB
  API <--> SQL[(SQLite: chats, documents, feedback, analytics)]
  GEN --> OAI[OpenAI chat API]
```

## Technology stack

| Layer | Tools |
|---|---|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind CSS 4, shadcn-style components (hand-written), Lucide icons, react-markdown, Vitest + Testing Library |
| Backend | Python, FastAPI, Pydantic v2, SQLAlchemy 2 |
| AI / RAG | OpenAI chat + embeddings, ChromaDB (cosine), LangChain text splitters (splitting only) |
| Storage | SQLite (swap `DATABASE_URL` for PostgreSQL), ChromaDB on disk |

Retrieval and generation are written directly (not through LangChain chains) so every prompt experiment is easy to inspect.

## Repository layout

```
backend/    FastAPI app (app/), tests/, requirements.txt
frontend/   Next.js app (app/, components/, hooks/, lib/, types/, tests/)
evaluation/ corpus/, test_questions.json, evaluate.py, metrics.py, README.md, results/
Dockerfile  docker-compose.yml  render.yaml  .env.example
```

## Installation

Requirements: Python 3.12+ (tested on 3.12 and 3.14), Node 22+, an OpenAI API key.

```bash
cp .env.example .env            # then edit: OPENAI_API_KEY and ADMIN_PASSWORD at minimum

# backend
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt

# frontend
cd ../frontend
npm install
```

### Environment variables (`.env`, never committed)

| Variable | Purpose | Default |
|---|---|---|
| `OPENAI_API_KEY` | Embeddings and answers. Without it `/api/chat` returns 503 | — |
| `OPENAI_MODEL`, `EMBEDDING_MODEL` | Models | `gpt-4o-mini`, `text-embedding-3-small` |
| `EMBEDDING_BACKEND` | `openai`, or `hash` (offline word-matching, **smoke tests only, not semantic**) | `openai` |
| `CHROMA_PERSIST_DIRECTORY`, `DATABASE_URL` | Storage | `./data/chroma`, `sqlite:///./data/campus.db` |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Admin login. **Admin endpoints are disabled while the password is empty** | `admin`, empty |
| `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K` | Chunking and retrieval | 1000, 150, 6 |
| `RELEVANCE_THRESHOLD` | Minimum cosine similarity. **Calibrate it** (see evaluation) | 0.35 |
| `PROMPT_VERSION` | `v0`, `v1` or `v2` | `v2` |
| `ALLOWED_INGEST_HOSTS` | Hosts the ingester may fetch | bennett.edu.in + its CDN |
| `MAX_UPLOAD_MB`, `CORS_ORIGINS` | Upload limit, allowed browser origins | 15, `http://localhost:3000` |
| `DEMO_MODE` | `on` = offline demo (stand-in answers, sample corpus, no key needed). Opt-in | `off` |
| `DEMO_CORPUS_DIR`, `STATIC_DIR` | Sample corpus folder; exported frontend folder to serve (set by the Dockerfile) | `../evaluation/corpus`, empty |

## Running

```bash
# 1. index the official sources (needs OPENAI_API_KEY; fetches public pages and up to 6 linked PDFs each)
cd backend
.venv/bin/python -m app.cli ingest \
  https://www.bennett.edu.in/examination-department/ \
  https://www.bennett.edu.in/notices-registrar-office/ --pdfs 6

# 2. backend  (http://localhost:8000, interactive docs at /docs)
.venv/bin/uvicorn app.main:app --port 8000

# 3. frontend (http://localhost:3000)
cd ../frontend && npm run dev
```

Or with Docker (one container serves the API and the web app on http://localhost:8000):
`docker compose up --build` (reads `.env`; data persists in a volume). Ingest inside the container with
`docker compose exec app python -m app.cli ingest <url> --pdfs 6`, or use the Admin page.
**No OpenAI key?** `DEMO_MODE=on docker compose up --build` runs the offline demo described under [Deployment](#deployment).

Check what was indexed: `python -m app.cli search "How can I contact the Registrar?"` prints ranked chunks with scores.

### Document ingestion notes
* Accepts PDF, DOCX, TXT (validated by extension **and** content, size-limited) and public pages on allow-listed hosts.
* Every document stores title, source URL, department, type, page numbers (PDF), publication date (only if supplied; never guessed) and last-indexed time. Department is inferred only from explicit URL keywords, otherwise "General".
* **Scanned PDFs are rejected** (no OCR). When this was tried on the real Bennett pages, 6 of the 12 linked PDFs tried (the first six links on each of two pages) had no text layer, including the minimum-attendance notification, the exam General Instructions and the even-semester date sheet. Until OCR is added, the assistant cannot answer from those documents and will say it couldn't verify.

## How the RAG pipeline works

1. **Classify** the question into Academics, Examination, Fees & Finance, Hostel, Attendance, University Policies, Registrar, IT Support or General (rule-based; deterministic). The category gives a small score boost to matching departments (a soft preference, never a hard filter) and feeds analytics.
2. **Rewrite** follow-ups into standalone queries (LLM when history exists, otherwise a conservative heuristic). Only earlier *questions* are used, never earlier answers.
3. **Retrieve** the top-k chunks from ChromaDB by cosine similarity and keep those above `RELEVANCE_THRESHOLD`. A question with no university-related wording needs `OFFTOPIC_MARGIN` (+0.15) more.
4. **Gate 1 (no LLM call):** nothing relevant → a fixed "I couldn't verify this…" message (plus a pointer to an indexed department page if one exists), or a scope message for off-topic questions and prompt-injection attempts.
5. **Generate** with the selected prompt. Retrieved text is fenced as data, and the fence tags can't be forged by document text.
6. **Gate 2:** the model says it can't verify → unsupported, no citations shown.
7. **Gate 3 (code, not model):** citation ids must exist in the retrieved set (invalid ones are removed); every number in the answer must appear in the retrieved text; at least one valid citation is required. Failures return a safe message.
8. **Conflicts:** a heuristic flags different percentages across documents and tells the model; the UI shows a "sources may disagree" banner.

Known cost of Gate 3: it can wrongly reject a correct answer that spells a number out in words or does arithmetic. That is deliberate ("accuracy is more important than answering").

## Prompt-engineering methodology

Three system prompts are kept side by side in `backend/app/prompts/`; the user-message scaffolding is identical so only the system prompt varies.

* **v0 — baseline:** your original prompt, frozen verbatim (a test fails if it changes).
* **v1 — structured:** explicit source-of-truth rule, `[S#]` citation protocol, "copy numbers verbatim", exact refusal wording, partial-answer, conflict and injection rules, response template.
* **v2 — advanced:** adds the classified topic, a silent grounding checklist, decision rules (full / partial / unsupported / conflicting) and strict JSON output so code can validate it.

`evaluation/` compares them on 32 questions (direct, numeric, multi-document, ambiguous, missing-information, contradictory, out-of-scope, injection including a poisoned document) over a corpus of two real page snapshots and seven clearly-labelled **synthetic** documents. Automated metrics and human judgments are reported separately. Methodology, metric definitions and disclosures are in [`evaluation/README.md`](evaluation/README.md).

## API

All under `/api`. Interactive docs: `http://localhost:8000/docs`. 🔒 = admin HTTP Basic auth.

| Method & path | Purpose |
|---|---|
| `GET /health` | Status, whether OpenAI/admin are configured, chunk count |
| `POST /chat` | `{question, conversation_id?, category?, prompt_version?}` → answer, citations, category, status (`answered` / `unsupported` / `out_of_scope` / `validation_failed`), warnings |
| `GET /conversations`, `GET /conversations/{id}`, `DELETE /conversations/{id}` | History |
| `POST /feedback` | `{message_id, helpful, comment?}`; one vote per answer, re-voting replaces |
| `GET /documents` | Indexed documents (public, read-only) |
| `POST /documents/upload` 🔒 | Multipart PDF/DOCX/TXT |
| `POST /documents/ingest` 🔒 | `{urls[], follow_pdfs, max_pdfs}` |
| `POST /documents/{id}/reindex` 🔒 | Re-fetch a URL document |
| `DELETE /documents/{id}` 🔒 | Remove document and its chunks |
| `GET /analytics` 🔒 | Totals, by category/status, retrieval success, unsupported rate, citation coverage, feedback; rates are `null` (not 0) when there is no data |
| `GET /admin/verify` 🔒 | Credential check used by the admin page |

## Deployment

The `Dockerfile` builds the frontend as static files and serves them from the FastAPI app, so **one container hosts the whole product** (`/` = web app, `/api` = API, no CORS or separate frontend host).

**Offline demo mode (`DEMO_MODE=on`, default in `render.yaml`).** For when there is no OpenAI key. The sample corpus (two snapshots of real Bennett pages + seven clearly labelled *synthetic* documents) is indexed at start-up, embeddings are offline word-matching, and the "model" is an **extractive stand-in** that copies the best-matching retrieved sentence and cites it. Retrieval, citations, refusals, injection blocking, feedback, analytics and admin are the real code. The UI shows a banner whenever demo mode is on. It is **not** evidence of real-model answer quality.

**What to expect in demo mode (tested against the built container).** Works well, citing the right synthetic document: *"What is the re-evaluation fee per course?"*, *"What is the late payment fine per week?"*, *"How much is the hostel caution deposit?"*, *"What is the name of the campus Wi-Fi network?"*, *"What happens if a student uses unfair means in an exam?"*. *"What is the minimum attendance required?"* shows the **possible-conflict banner**, because the two attendance documents disagree. Refusals are real too (off-topic and prompt-injection questions never reach the model). **Known weaknesses of the stand-in:** generic questions can be refused (e.g. *"Where can I find the fee structure?"* and *"How can I contact the Registrar?"* rank the right document first but score below the offline threshold), and it can pick a wrong sentence from the right document (e.g. *"How do I reset my ERP password?"* returns the Wi-Fi sentence). A real LLM with real embeddings is expected to behave differently; that is untested.

**Deploy on Render (free)** — needs your Render account, I could not do this step for you:
1. Render dashboard → *New* → *Blueprint* → connect GitHub → pick this repository → *Apply*. `render.yaml` does the rest.
2. After the first build, open the service URL (Render shows `https://<name>.onrender.com`). Admin login: user `admin`, password = the generated `ADMIN_PASSWORD` under *Environment*.
3. Free-plan limits: the service sleeps after ~15 min idle (first request is slow), and its disk is ephemeral, so uploads/chats reset on restart; demo mode re-seeds itself.

**Real mode** (needs an OpenAI key and ideally a persistent disk): set `DEMO_MODE=off`, `OPENAI_API_KEY`, then ingest from the Admin page. On an ephemeral disk you must re-ingest after every restart.

Any Docker host works the same way: `docker run -p 8000:8000 -e DEMO_MODE=on -e ADMIN_PASSWORD=... campus-crackers`.

## Evaluation results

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

Prompt v2 (strict JSON, category-aware, decision rules) was best on every automated metric in this run; v0 let numbers through that the validator then had to catch; v1 produced a format the number validator mishandles (see caveats). Relevance threshold 0.60 was calibrated for Gemini embeddings.

**How to read this.** Real run on 3 Dec 2026: chat model `gemini-3.1-flash-lite` and embeddings `gemini-embedding-001` (Google free tier, via its OpenAI-compatible endpoint), relevance threshold 0.60 (calibrated by `evaluate.py sweep`: highest threshold with 100% gold-document recall; at 0.35 nothing would ever be refused), 32 questions, **1 repeat**, 0 errors. Raw output is in `evaluation/results/20261203-164404/`.
* All numbers are **automated regex/ID/number checks**. The human-review sheet is still blank, so there is no human-judged correctness score. Consistency across repeats was not measured (1 repeat).
* 32 questions is small: a difference of one question is about 3 points. Treat the ranking v2 > v0 > v1 as indicative, not statistically established. The corpus is mostly synthetic, so real-world accuracy will be lower.
* **v1's low "after gates" and "numbers grounded" scores are largely a checker artefact.** v1's template prints a bare `Sources — S1`; the validator strips `[S1]` markers but not a bare `S1`, so it counts the "1" as an unsupported number and replaces otherwise-correct answers with a refusal. v2 returns JSON and is not affected. This is a real interaction between prompt format and validator, but it means v1's score understates its answer quality. The validator was not changed after seeing the results.
* The threshold was chosen on the same 25 questions it is reported on, so retrieval numbers are optimistic.

## Testing

```bash
cd backend  && .venv/bin/python -m pytest                      # 95 tests
cd frontend && npm test && npm run lint && npx tsc --noEmit    # 25 tests
```

Backend tests cover ingestion, chunking, loaders (PDF/DOCX/TXT), retrieval and thresholds, classification, the refusal gates, citation↔chunk mapping, prompt-injection handling, auth, feedback, analytics arithmetic, and the evaluation dataset's integrity. They use a scripted fake LLM and a lexical embedder; **embedding generation is not covered by unit tests** (it was exercised only by the real evaluation run). Frontend tests mock `fetch` and exercise the real components (chat, citations, errors, history, feedback, Knowledge Base, admin).

## What has and hasn't been verified

| Verified | Not verified |
|---|---|
| 95 backend tests (Python 3.12 and 3.14), 25 frontend tests, lint, typecheck, production build, Docker image build and run | Any call to OpenAI itself (Gemini was used for the real run) |
| Real fetching/parsing of two Bennett pages and linked PDFs; 8 documents indexed | Human-judged answer quality; more than 1 repeat; held-out threshold |
| Live HTTP: chat, CORS, admin auth, uploads, feedback, analytics (scripted LLM). Real Gemini run: 32 questions × 3 prompts, 0 errors | Statistical significance of the prompt comparison (n=32) |
| Evaluation harness end to end with a mock LLM | How the UI looks in a browser (layout checked by tests only) |

## Limitations and future scope

* **No OCR:** scanned PDFs are skipped (see above). Adding OCR (e.g. a vision model or Tesseract) is the most valuable next step for real coverage.
* **No publication dates** are extracted automatically, so "newer vs older" can't be decided by the system; conflicts are reported, not resolved.
* Single admin account via HTTP Basic; credentials are held in browser memory only. Use HTTPS and a real identity provider before any public deployment.
* SQLite schema is created with `create_all`; there are no migrations yet (needed before changing columns on a live database).
* Rule-based classifier and regex-based evaluation are simple; a learned classifier and LLM-assisted grading are possible extensions.
* Only English; no streaming responses; no rate limiting.
* Student questions are stored in the database for history and analytics. Don't enter personal or financial details.
* This is a student project, not an official Bennett University service.
