# RAG Chatbot · Vietnamese wallet support

[Tiếng Việt](README.vi.md) · [Watch the demo](docs/demo.webm) · [Evaluation](#evaluation) · [Trace analysis](experiments/monitoring/README.md)

FinMate is a Vietnamese support chatbot for a fictional digital wallet. It answers questions about transfers, refunds, QR payments and account verification using versioned documents. Each answer links to its source. No real customer data or account access is required.

![Vietnamese chat with an expandable source and request timings](docs/chat.png)

## Try it locally

The lightweight Docker demo runs lexical retrieval and verbatim extraction on CPU. It includes the recorded Qwen benchmark dashboard and requires no model download.

```sh
docker compose up --build -d --wait
```

Open [chat](http://127.0.0.1:8018/), [monitoring](http://127.0.0.1:8018/monitor) or [API docs](http://127.0.0.1:8018/docs). Use `docker compose down` to stop the demo. For live monitoring through Docker, set a private `FINMATE_MONITOR_KEY` before starting Compose. Without a key, the dashboard can display the public synthetic benchmark.

| Try asking | What to inspect |
|---|---|
| Phí chuyển tiền liên ngân hàng là bao nhiêu? | Expand the source to check both fee tiers. |
| Còn hạn mức thì sao? | The preceding source supplies the transfer topic. |
| Phí và hạn mức chuyển tiền? | Inspect the citations for each part. |
| Dự báo giá vàng tuần sau được không? | The chatbot declines an unsupported request. |

## Design

```mermaid
flowchart LR
    A[Versioned HTML and FAQ] --> B[Validate and split by section]
    B --> C[BM25]
    B --> D[Multilingual E5 and Qdrant]
    C --> E[Retrieval policy]
    D --> E
    E --> F[Optional RRF and reranking]
    F --> G[Scope and answerability checks]
    G --> H[Abstain or select evidence]
    H --> I[Answer with citations]
    I --> J[Trace and feedback store]
    J --> K[Human review]
```

- **Corpus.** The [ingestion pipeline](ingestion/pipeline.py) selects effective versions, rejects duplicates and preserves table headers. The index contains 36 FAQs and 43 sections from ten retained articles.
- **Retrieval.** [Search](retrieval/hybrid_retriever.py) supports BM25, multilingual E5 with in-memory Qdrant, reciprocal rank fusion, weighted reranking and a multilingual cross-encoder. BM25 is the default based on the retrieval experiment below.
- **Answerability.** An optional [cross-encoder and verifier](retrieval/answerability.py) check uncertain matches. Weak relevance and missing terminology can trigger abstention. Known limitations include ambiguous paraphrases and unaccented Vietnamese.
- **Generation.** In evidence mode, Qwen selects sentence IDs through structured output. Python restores supporting conditions, orders quotes and retains citations. The [runtime](core/inference.py) skips generation when every valid selection renders identically. Concurrent duplicate requests share a task. Each worker owns bounded TTL caches.
- **Evaluation.** The [judge](evaluation/llm_judge.py) evaluates grounding and relevance offline. The [dashboard](frontend/monitor.html) shows stage latency, token counts, cache behavior, fallbacks and user feedback.

## Run with Python and Ollama

Use Python 3.12. The following examples use PowerShell from this directory.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-benchmark.txt
python -m ingestion.pipeline
python -m pytest -q
python -m uvicorn api.main:app --host 127.0.0.1 --port 8017
```

To enable the evaluated configuration, install the optional models and start a local Ollama server. Set these variables before starting Uvicorn.

```powershell
python -m pip install -r requirements-ai.txt
python download_model.py --cross
ollama pull qwen3:1.7b
$env:FINMATE_MODEL = "qwen3:1.7b"
$env:FINMATE_ANSWER_MODE = "evidence"
$env:FINMATE_SEMANTIC = "1"
$env:FINMATE_OLLAMA_PORT = "11434"
python -m uvicorn api.main:app --host 127.0.0.1 --port 8017
```

Inspect `GET /health` for active configuration. Set `FINMATE_SEARCH` to `bm25`, `hybrid`, `rerank` or `cross`. Model weights are excluded from this repository. See [runtime configuration](experiments/inference/README.md) and [monitoring controls](experiments/monitoring/METHOD.md).

### Request lifecycle

```mermaid
sequenceDiagram
    participant UI as Browser
    participant API as FastAPI
    participant R as LangGraph
    participant M as Ollama
    participant DB as SQLite
    UI->>API: Question and optional previous source
    alt Cached answer
        API->>API: Reuse answer for identical context
    else Cache miss
        API->>R: Rewrite short follow-up and retrieve
        R-->>UI: Stage events via API
        opt Uncertain match
            R->>M: Verify evidence
        end
        opt Supported and selection needed
            R->>M: Select sentence IDs
        end
        R-->>API: Checked answer or abstention
    end
    API->>DB: Request trace
    API-->>UI: Checked text, citations and request ID
    UI->>DB: Feedback via API
```

`POST /api/chat` returns JSON. `POST /api/chat/stream` streams progress as server-sent events and then emits verified text and a final result. The browser retains up to 20 turns in session storage. Only the last source ID is used for limited follow-up rewriting. The operator interface accepts human verdicts. Question and answer logging is off by default. The demo is intended for local use with synthetic content.

## Evaluation

The project has 260 authored Vietnamese queries across development and evaluation sets. Separate judge controls contain 24 labeled answer examples. Some cases informed policy changes. These are small synthetic experiments on a shared CPU, not production estimates.

| Experiment | Result | Evidence |
|---|---|---|
| Retrieval on the original 74 supported development queries | BM25 Recall@1 90.54%, hybrid 77.03%, cross-encoder reranking 63.51% | [Retrieval comparison](benchmark-hybrid.json) |
| Scope detection on 110 queries | Correct abstentions rose from 18/40 to 33/40, with one false rejection among 70 supported queries | [Scope evaluation](experiments/semantic/README.md) |
| Qwen3 1.7B judge | Both labels matched in 20/24 controls versus 16/24 before | [Judge results](experiments/semantic/judge_summary.json) |
| Inference on 110 distinct requests | Generation calls fell from 76 to 45. Elapsed time fell from 377 to 295 seconds with identical text and source IDs | [First run](experiments/inference/README.md) |
| Instrumented replication | 332 to 250 seconds. P95 stayed near 9.36 seconds. The six slowest optimized requests each made two model calls | [Paired traces](experiments/monitoring/paired.csv) |

The end-to-end evidence criterion passed 66 of 74 labeled cases. The remaining 36 requests only have scope labels. The original 50-question set has been used for error analysis. The 16 latest questions were written after the final scope policy was fixed. [Failure cases and trade-offs](docs/EXPERIMENTS.md) explain what the results measure.

![Dashboard with tail latency and stage timings](experiments/monitoring/dashboard.png)

## Reproduce and inspect

```powershell
python evaluate.py --expanded
python -m evaluation.inference_report
python -m evaluation.trace_report
```

These commands run retrieval or recompute reports from stored measurements. To repeat live inference, follow [the benchmark protocol](experiments/monitoring/METHOD.md). [CI](.github/workflows/ci.yml) runs CPU-only tests, recomputes the trace report, builds the Docker image and checks the service. It does not publish images or deploy externally.
