# ChatMind memory evaluation

The Phase 5 run evaluated 24 synthetic cases across four strategies for 96 scenario-strategy executions. It used Python 3.14.4, SQLite, the Mock provider, and the `hashed-words-v1` encoder on an AMD Ryzen 5 7430U. The fixture is [memory-v1.json](../backend/app/datasets/memory-v1.json), version `1.0.0`, SHA-256 `af96679b73f434c2d1df4c064099e7cff3b5cf98d8bb941eb08bfe1104bdfc2e`.

## Method

- The benchmark uses the same context builder as chat. Each case starts with its own transcript and records in a temporary in-memory database. The API saves the report in the project database. Its fixtures never enter workspace conversations.
- Exact recall compares the Mock recall answer to a labeled answer in 18 cases. Fact inclusion checks whether the expected value appears as a whole term in the reply. The remaining cases exercise behaviors such as paraphrase retrieval, input rejection, or delimiting stored instructions.
- Precision and recall are micro-averaged over saved-memory records supplied in context after threshold, Top-K, deduplication, and budget filters. Most cases use K=3 and the conflicting-record case uses K=1. Precision is undefined for strategies returning zero records.
- The estimated input-token average excludes the one required budget rejection per strategy. The baseline is No memory on the same cases. Generation timing measures the Mock reply function, without context building, database writes, or streaming delays.

## Observed results

| Strategy | Exact recall | Precision@K | Recall@K | Avg. estimated input tokens | Input vs. no memory | Avg. Mock generation |
|---|---:|---:|---:|---:|---:|---:|
| No memory | 4/18 (22.2%) | — | 0.0% | 76.43 | Baseline | 0.0026 ms |
| Sliding window | 9/18 (50.0%) | — | 0.0% | 87.48 | +14.4% | 0.0036 ms |
| Summary | 11/18 (61.1%) | — | 0.0% | 90.78 | +18.8% | 0.0036 ms |
| Semantic | 11/18 (61.1%) | 9/9 (100.0%) | 9/11 (81.8%) | 88.17 | +15.4% | 0.0039 ms |

Fact inclusion matched exact recall for this run. Every strategy rejected the oversized required input. The run found zero budget, scope, and deletion violations. The semantic strategy missed the language and database paraphrases, which exposed the default encoder's reliance on word overlap.

The stored-instruction checks verify that a retrieved fixture appears as delimited user data and that a private fixture remains outside the receiving context. Those cases measure application behavior only. The dataset is small and synthetic, token counts are estimated, Mock timings vary between runs, and live-model response quality and prompt-injection resistance require separate evaluation.

## Reproduce

With the dashboard and backend running, select **Analytics** and click **Run benchmark**. Open an individual case to see which records were expected and selected. From the backend directory, the following command runs the same benchmark without storing an API report.

```bash
uv run --locked python -c 'import json; from app.evaluation import run_benchmark; print(json.dumps(run_benchmark()["metrics"], indent=2))'
```
