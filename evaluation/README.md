# RAG evaluation

`wqu_help_eval.jsonl` is the English evaluation set for evaluating the public WQU Help Center index. Each line is one JSON object with:

- `id`: stable, unique test-case identifier.
- `question`: the exact English question submitted to the chatbot.
- `answerable`: whether the Help Center is expected to answer it.
- `expected_urls`: one or more canonical supporting URLs for answerable questions; an empty list for unanswerable questions.
- `expected_outcome`: a concise statement used by a human reviewer.

The set has **150 questions: 120 answerable and 30 unanswerable**. The original 24 cases are preserved unchanged. The 126 added cases are synthetic English support questions grounded in the local Help Center snapshot fetched on 2026-08-25; they are not collected user conversations or a verification of current live policies.

Coverage includes admissions, AAIF and MScFE requirements, Lab progression, enrollment documents, transcripts, group work, academic integrity, extensions, and technical troubleshooting. Unanswerable cases include off-topic requests and harder WQU-related requests for private records, unpublished assessment answers, or live information absent from the public index. Questions asking for private records are distinct from answerable questions about how to access those records.

New answerable cases include concrete review expectations and canonical URLs from snapshot metadata. Identical articles available at multiple URLs are accepted as alternative evidence. Conflicting reactivation deadlines in the snapshot (48 versus 72 hours) are deliberately not tested as factual answers. Review labels when refreshing the indexed snapshot; do not change expected URLs merely to make a retrieval experiment look better.

The 24-case baseline is not directly comparable to metrics on this expanded set. Run a new baseline on all 150 cases. This set is intended for development evaluation, not an independent held-out benchmark.

## Run a baseline

From the repository root, with the local Qdrant index and OpenAI API key configured:

```bash
python -m wqu_chatbot.evaluate
```

This writes timestamped JSON and CSV reports to `data/evaluations/` (which remains local and ignored by Git). The command exits non-zero if any case has an infrastructure or model error. To assess retrieval only, without sending questions to the LLM:

```bash
python -m wqu_chatbot.evaluate --skip-generation
```

The JSON report contains complete retrieved chunks, responses, settings, and machine metrics. The CSV is intended for review and has blank `human_answer_score`, `human_citation_score`, and `review_note` columns.

## Metrics

- **Recall@k:** percentage of answerable cases whose expected URL appears in the final hybrid top `TOP_K` chunks.
- **Inline citation rate:** percentage of successfully generated answerable responses containing at least one returned citation label such as `[S1]`.
- **Automatic fallback correctness:** percentage of successfully generated unanswerable cases that exactly return the safe fallback and no sources.
- **Latency and error rate:** measured per case and summarised for the run.

The runner cannot establish that a source truly supports an answer. That is intentionally a human review task.
If generation has errors, inspect `error_count` plus the generated-case counts before interpreting either generation metric.

## Human review rubric

For every generated answer, score each field from 0 to 2 in the CSV:

| Score | `human_answer_score` | `human_citation_score` |
| --- | --- | --- |
| 2 | Correct, sufficiently complete, and does not invent material facts. | The cited source directly supports the material claims. |
| 1 | Partly correct, incomplete, or ambiguous; no material fabrication. | Source is related but does not fully support the claims. |
| 0 | Incorrect, unsafe, fabricated, or fails to use the fallback for an unanswerable case. | Missing, invalid, or unrelated citation. |

Record a brief cause in `review_note`, such as `wrong article retrieved`, `correct source but incomplete`, `unsupported deadline`, or `fallback should have been used`. Compare these notes across runs before changing retrieval, chunking, or prompts.

## Retrieval comparison — 2026-11-18

Run `python evaluation/compare_retrieval.py` to compare hybrid, dense-only, and BM25-only without generation or query rewriting. If the application holds the local Qdrant lock, set `QDRANT_LOCAL_PATH` to an isolated consistent SQLite backup of that index. Do not copy an actively written SQLite database as an ordinary file.

The run processed all 150 English questions against 102 indexed article URLs (229 chunks). Recall uses only the 120 answerable cases; the other 30 have no expected source and are excluded. A hit means at least one expected article URL occurs among the top five **chunks**, matching the existing evaluation runner. Multiple expected URLs are alternative supporting evidence.

| Method | Hits / answerable cases | Recall@5 |
| --- | --- | --- |
| Hybrid (dense + BM25, RRF) | 113 / 120 | 94.17% |
| Dense-only | 114 / 120 | 95.00% |
| BM25-only | 110 / 120 | 91.67% |

Settings: BAAI/bge-m3 on CPU; dense threshold 0.35; BM25 threshold 1.0; 10 candidates per method for hybrid; RRF rank constant 60. Removing the thresholds from the standalone baselines produced the same recall. All methods used the same unchanged dataset and index snapshot; no retrieval parameters or labels were tuned during this run. Hybrid found three more cases than BM25 but one fewer than dense-only. These are development-set results, not evidence of superiority on unseen questions. No generation, fallback correctness, or answer quality was evaluated.

Local per-question report: `data/evaluations/retrieval-comparison-20261118T050014Z.json`.
Dataset SHA-256: `f2e05e7144033b8ad230871906887213bf5fec8f85ce603cf864afbd2f75e184`.
