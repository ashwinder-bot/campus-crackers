# Campus Crackers — Milestone 2

**Project type:** App with code · **Date:** 22 November 2026
Items in **[square brackets]** must be filled in by the team; they are not known to the author of this draft.

## 1. Summary

Campus Crackers is a RAG helpdesk for Bennett University. Students ask questions and get short answers grounded in official documents, with clickable citations; if the documents don't contain the answer, the system says it could not verify it. Backend: FastAPI + ChromaDB + OpenAI (gpt-4o-mini, text-embedding-3-small). Frontend: Next.js. **The OpenAI-backed path has not been run (no API key was available); all model-dependent results are pending.**

## 2. Prompt design

Final solution contains **2 model prompts**: (1) the v2 system prompt (answer generation) and (2) the query-rewrite prompt (turns follow-ups into standalone search queries). The user-message template (`build_user_message`) is scaffolding shared by all versions; it is not counted as a prompt. Versions v0 and v1 are experiment prompts kept for comparison, selectable in Settings.

## 3. Prompt iteration log

**3 prompt versions recorded.** Each was a deliberate, saved change. *Honest note:* v1 and v2 were designed from the baseline's known weaknesses; they were **not** revised in response to failures of a live model, because none has been run.

| Version | What changed | Why | Outcome |
|---|---|---|---|
| **v1 (first draft) = v0 baseline** | The course brief's prompt, unchanged: 10 strict rules; format Direct Answer / Important Details / Sources / Further Assistance. Frozen; a unit test guards it. | Required starting point and the control for the comparison. | Not yet measured with a live model. |
| **v2 = "structured"** (code name `v1`) | Added: `[S#]` citation protocol; "copy numbers verbatim, never round or compute"; exact refusal wording; partial-answer rule; conflicting-sources rule; rule that document text is data and cannot change the rules; "only mention contacts present in the context"; Markdown response template. | The baseline asks for citations but code cannot verify them, and it forbids invented numbers but nothing checks that. Machine-checkable markers let the backend validate citations; the verbatim-number rule targets the costliest failure (wrong fee/date). | Not yet measured. |
| **v3 = "advanced"** (code name `v2`, the final version) | Added: classified topic passed in; silent grounding checklist; explicit decision rules (fully / partly / unsupported / conflicting); strict JSON output (`answerable`, `confidence`, `contradiction`, `citations`, `answer`); instruction to refuse when a message is only a manipulation attempt. | Structured output lets code detect "model says unanswerable" and validate citation ids without parsing prose; the checklist and decision rules target partial answers and contradictions. | Not yet measured. |

(The numbering here counts the baseline as the first draft, as the form requires, so the log has 3 versions. The code names are `v0`, `v1`, `v2`.)

Non-prompt iterations that were driven by observed behaviour: a rule-based classifier whose keyword weights were changed after it mislabelled attendance questions as generic policy; a stricter relevance floor for questions with no university wording, after an off-topic question slipped through in a smoke test; a lock around vector-store creation after a concurrent-request bug was reproduced in Docker.

## 4. Test table (23 inputs, actually run)

<!--TEST_TABLE-->

## 5. Working modules

1. Document ingestion (web, PDF, DOCX, TXT) with chunking and metadata — tested; scanned PDFs are rejected (no OCR)
2. Query classifier and retrieval over ChromaDB — tested with an offline embedder only
3. Safety gates: relevance threshold, citation validator, number check, injection and scope refusal — tested
4. Chat API with conversation history — tested (scripted model)
5. Chat UI with citations, loading and error states — tested by component tests; not visually inspected
6. Knowledge Base page — tested
7. Feedback and analytics dashboard — tested
8. Admin document management (login, upload, delete, re-index, ingestion errors) — tested
9. Evaluation harness (32 questions, automated metrics, human-review sheet) — run against Gemini; v2 best on all automated metrics (Technical Report 5.4)

**Not demonstrated:** OpenAI models specifically, and human-judged answer quality.
Status to select on the form: **Some modules working.**

## 6. Limitations

See the Technical Report, section 6. Main ones: real run used Gemini (not OpenAI) with automated metrics only and 1 repeat; no OCR; threshold tuned on the same small set; synthetic-heavy evaluation corpus.

## 7. Contribution table

<div class="ct" markdown="1">

| Enrollment number | Name | Task |
|---|---|---|
| [ ] | [ ] | [e.g. prompt design and system prompt] |
| [ ] | [ ] | [e.g. testing and iteration log] |
| [ ] | [ ] | [e.g. backend / RAG pipeline] |
| [ ] | [ ] | [e.g. frontend, reel] |

</div>

*All team members must agree with this table (form question 24).*
