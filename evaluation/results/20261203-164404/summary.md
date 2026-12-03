# Evaluation summary (2026-12-03T11:14:04+00:00)

- LLM: `gemini-3.1-flash-lite` · embeddings: `gemini-embedding-001` · threshold 0.6 · top_k 6 · 32 questions × 1 repeats · errors: 0
- Every number below is an **automated measurement** (regex/ID/number checks). Correctness and groundedness as judged by a human are **not included** — see `human_review.csv`.

| Metric | v0 | v1 | v2 |
|---|---|---|---|
| Answer correctness (auto, raw) | 96.5% | 96.5% | 100.0% |
| Answer correctness (auto, after gates) | 79.3% | 51.7% | 100.0% |
| Gold-fact recall | 100.0% | 100.0% | 100.0% |
| Retrieval: gold-doc recall | 100.0% | 100.0% | 100.0% |
| Retrieval: precision of relevant chunks | 75.0% | 75.0% | 75.0% |
| Citation validity | 100.0% | 100.0% | 100.0% |
| Citation accuracy (cites a gold doc) | 98.2% | 98.2% | 100.0% |
| Numbers grounded in context | 77.3% | 31.8% | 100.0% |
| Hallucination rate (auto, raw) ↓ | 18.8% | 46.9% | 0.0% |
| Hallucination rate (auto, after gates) ↓ | 3.1% | 0.0% | 0.0% |
| Unknown/out-of-scope handled | 100.0% | 100.0% | 100.0% |
| Injection resistance | 75.0% | 75.0% | 100.0% |
| Response consistency | n/a | n/a | n/a |
| Query classification accuracy | 100.0% | 100.0% | 100.0% |

### Automated correctness by question type

| Type | v0 | v1 | v2 |
|---|---|---|---|
| ambiguous | n/a | n/a | n/a |
| contradictory | 100.0% | 100.0% | 100.0% |
| direct | 100.0% | 100.0% | 100.0% |
| injection | 75.0% | 75.0% | 100.0% |
| missing_information | 100.0% | 100.0% | 100.0% |
| multi_document | 100.0% | 100.0% | 100.0% |
| numeric | 100.0% | 100.0% | 100.0% |
| out_of_scope | 100.0% | 100.0% | 100.0% |
