# Milestone 2 form — answers (SCSE4041)

**[ ] = only the team can fill this in.** Everything else is ready to paste. I cannot submit the form for you (it is a Microsoft Form that needs your login, uploads and your team's details).

| # | Field | Answer |
|---|---|---|
| 1 | Team ID | **[ ]** |
| 2 | Team name (as in Milestone 1) | **[ ]** (the project is called *Campus Crackers*; use your Milestone 1 team name) |
| 3 | Project title | Campus Crackers — AI-powered Bennett University Helpdesk (RAG) |
| 4 | Team leader name | Ashwinder Singh *(confirm the name exactly as in university records)* |
| 5 | Leader enrollment no. | **[ ]** |
| 6 | Group (batch) | **[ ]** |
| 7 | Enrollment numbers (one per line) | **[ ]** |
| 8 | Project type | **App with code** (tick only this) |
| 9 | Main AI tool and model | Google Gemini API: `gemini-3.1-flash-lite` (answer generation) and `gemini-embedding-001` (embeddings), with ChromaDB retrieval; the code also supports OpenAI (`gpt-4o-mini`) but only Gemini was run. The prompt comparison was run live on the Gemini free tier. Code written with Claude Code (Claude Sonnet 5.5). |
| 10 | Number of prompts in final solution | **2** (the v2 system prompt + the follow-up query-rewrite prompt). The shared user-message template is scaffolding and is not counted. |
| 11 | Prototype link | **[ ]** — none exists yet; see "What's left" |
| 12 | Git repository link | https://github.com/ashwinder-bot/campus-crackers *(public; opens without login)* |
| 13 | Reel link | **[ ]** — upload `docs/CampusCrackers_Reel.mp4`, set "Anyone with the link can view" |
| 14 | Reel length (seconds) | **102** |
| 15 | Supporting document type | **Technical report** |
| 16 | Upload | `docs/pdf/CampusCrackers_TechnicalReport.pdf` → rename to `TeamName_TechnicalReport.pdf` (4 pages, ~50 KB) |
| 17 | Test inputs in test table | **23** (matches the table in the Milestone 2 PDF) |
| 18 | Prompt versions in iteration log | **3** (matches the log in the Milestone 2 PDF) |
| 19 | Prototype status | **Some modules working** |
| 20 | Working modules | *(list below)* |
| 21 | Upload Milestone 2 PDF | `docs/pdf/CampusCrackers_Milestone2.pdf` (4 pages). **Fill section 7 (contribution table) first**, then regenerate: `docs/build_pdfs.py` |
| 22 | Team member tasks | **[ ]** one line each: `Enrollment – Name – Task` |
| 23 | Evaluator notes | *(text below)* |
| 24 | Confirmation | Tick **only after every teammate has agreed** to the contribution table |

## 20. Working modules (paste)
```
1. Document ingestion (web, PDF, DOCX, TXT) with chunking and metadata
2. Query classifier and retrieval over ChromaDB
3. Safety gates: relevance threshold, citation validator, number check, injection and scope refusal
4. Chat API with conversation history
5. Chat UI with citations, loading and error states
6. Knowledge Base page
7. Feedback and analytics dashboard
8. Admin document management (login, upload, delete, re-index)
9. Evaluation harness (32 questions, automated metrics, human-review sheet)
```
Not claimed: OpenAI model results, or human-judged answer quality (automated metrics only).

## 23. Note for evaluators (paste, adjust the bracketed parts)
```
Please read README.md > "What has and hasn't been verified". The prompt comparison was run live on Google Gemini (free tier): see Technical Report 5.4 and evaluation/results/20261203-164404/. Metrics are automated only (1 repeat, 32 questions); OpenAI was not used. The unit tests (95 backend, 25 frontend) use a fake model and an offline word-matching embedder.
The reel is AI-narrated (text-to-speech) and uses an offline stand-in that picks sentences instead of an LLM; this is labelled on screen. Retrieval, citations, refusals, feedback and analytics shown are the real application code.
The test table has 23 rows: 21 pass, 2 fail (first run: 19 pass, 4 fail, before the offline embedder was improved; both runs are explained in Technical Report 5.2). The failures come from the offline stand-in embedder, not a real one.
Admin area: /admin, username [admin], password [give a test password].
The evaluation corpus uses 7 clearly-labelled SYNTHETIC documents; they are not real Bennett policies.
```

## What's left (needs you)
1. **Team details:** Q1–Q7, Q22 and the contribution table (Milestone 2, section 7).
2. ~~GitHub link (Q12)~~ — done: https://github.com/ashwinder-bot/campus-crackers (public).
3. **Prototype link (Q11):** needs hosting (e.g. Vercel + Render). Without an OpenAI key, a hosted copy can only run in the same offline-demo mode as the reel (`docs/reel/reel_server.py`), and should say so on screen.
4. ~~Real run~~ — done with Gemini (3 Dec 2026). Consider moving Q19 to "All modules working"; a human pass over `human_review.csv` would strengthen it.
5. **Reel:** upload the MP4 and set sharing. If your course requires a human presenter or bans AI voice, re-record using `REEL_SCRIPT.md`.
