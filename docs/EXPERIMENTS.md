# Experiment notes

## Which retrieval method worked best?

The original comparison uses 74 positive and 12 unsupported questions. Recall@1 measures the first returned document before scope filtering. The rule-based and semantic filters have separate measurements.

| Method | Recall@1 | Recall@5 | MRR@10 |
|---|---:|---:|---:|
| BM25 | 90.54% | 100% | 0.9482 |
| E5 | 67.57% | 77.03% | 0.7223 |
| Reciprocal rank fusion | 77.03% | 98.65% | 0.8552 |
| Weighted reranking | 90.54% | 100% | 0.9437 |
| Cross-encoder on the fused shortlist | 63.51% | 98.65% | 0.7775 |

BM25 retained the best reciprocal rank. Exact vocabulary and identifiers matter in this small corpus. The expanded development set has 133 supported and 17 unsupported questions. On this set, BM25 Recall@1 is 88.72% and Recall@5 is 100%. The change in the evaluation population precludes treating the two figures as a model regression.

## What did each intervention change?

| Intervention | What stayed fixed | Observed trade-off |
|---|---|---|
| Compact evidence vs supporting context | Qwen3 1.7B sentence selection on 40 supported queries | Compact F1 70.33%, 29 complete answers with correct retrieval. Restoring context reduced F1 to 59.32% but raised complete answers to 36. |
| Scope policy with cross-encoder, vocabulary checks and verifier | BM25 corpus and 110 question texts | 15 additional correct rejections, one additional false rejection. This combines several changes. |
| Deterministic extraction, cache and coalescing | 110 unique requests, same CPU model, no cache hits | 31 fewer generation calls, identical answers and sources. Replacing only direct-route timings leaves P95 unchanged. |
| Duplicate request coalescing | Two batches of four requests with four distinct questions in total | 8 to 4 generation calls and 28.75 to 15.14 seconds. This is a duplicate-heavy workload. |

See [evidence selection](../experiments/scope_v2/comparison.json), [scope policy](../experiments/semantic/final_summary.json), [inference](../experiments/inference/summary.json) and [instrumented results](../experiments/monitoring/summary.json).

## Failure analysis

- **Unsupported details.** A question about loyalty points for paying a water bill can retrieve the water bill article even though it contains no rewards policy. A relevant passage alone is insufficient evidence.
- **False rejection.** An unaccented question about reopening the OTP screen had a low semantic score and an unfamiliar word. Future evaluation should separate accent variants by intent.
- **Judge disagreement.** The judge accepted a fee-related answer to a minimum-deposit question. Both statements may be grounded while only one addresses the requested field. The review queue is available for manual adjudication.
- **Latency.** Two consecutive calls reread similar context. In the six slowest optimized requests, prompt processing consumed 71.74% of elapsed time. A future combined refusal and selection schema needs a controlled comparison of false rejections, evidence coverage and P95.

The corpus is fictional. No benchmark includes real wallet transactions, account access or a production traffic sample.
