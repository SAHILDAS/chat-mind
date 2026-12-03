# ChatMind

**Project 02/25 · 90-Day AI Engineering Challenge · AI Fundamentals**

ChatMind is a local conversational AI workbench for understanding how applications provide memory to a model. The same question can produce different answers depending on which turns, summaries, or saved facts fit into the request. ChatMind makes those choices visible.

![ChatMind dashboard with workspace metrics and memory strategies](docs/screenshots/overview.png)

## What you can do

- Keep persistent conversations and switch between **No memory**, **Sliding window**, **Summary**, and **Semantic memory**.
- Save a fact or preference and approve whether other conversations can retrieve it.
- Inspect the ordered model request, retrieved records, similarity scores, exclusions, and estimated token usage.
- Compare two strategies on the same conversation and run a reproducible 24-case benchmark.
- Follow the in-app Learning Center and six standalone experiments before trying a live local model.

## Run locally

Docker Compose starts the dashboard, FastAPI, and an isolated PostgreSQL database with pgvector.

```bash
docker compose up --build --wait
```

Open <http://127.0.0.1:8080>. The default Mock provider needs no API keys or model downloads. Stop the stack with `docker compose down` to retain the database volume. The [running guide](docs/RUNNING_INSTRUCTIONS.md) covers native SQLite, Node, environment variables, Ollama, MiniLM, migrations, and test commands.

### Try a recall experiment

1. Create a chat and send “My preferred programming language is Python.”
2. Ask “What is my preferred programming language?” under **No memory**, then enable **Sliding window** and ask again.
3. Choose **Inspect context** on each reply to see where the difference came from.
4. Save the preference in **Memory Manager** and use **Memory Comparison** to compare a history-based strategy with saved-memory retrieval.

![A chat and its inspector showing a retrieved preference](docs/screenshots/context-inspector.png)

## Architecture

```mermaid
flowchart LR
    UI["React workbench"] --> API["FastAPI"]
    API --> Memory["Strategy and context builder"]
    Memory --> DB[("SQLite or PostgreSQL + pgvector")]
    Memory --> Encoder["Hashed words or MiniLM"]
    API --> Model["Mock or local Ollama"]
    API --> Benchmark["Comparison and evaluation"]
    Benchmark --> Memory
```

React, TypeScript, and Vite serve the dashboard. Python, FastAPI, SQLAlchemy, and Alembic handle API and persistence. Docker Compose packages the stack, and GitHub Actions runs the test suites and verifies restart persistence.

## Evaluation

The fixture produced 96 scenario-strategy results. Saved-memory retrieval found 9 of 11 relevant records with the default hashed-word encoder. All four strategies stayed within the estimated input budget and returned no forbidden records. [Evaluation report](docs/EVALUATION_REPORT.md)

![Analytics with benchmark recall, retrieval precision and token counts](docs/screenshots/evaluation.png)

## Read further

| Guide | Contents |
|---|---|
| [Running instructions](docs/RUNNING_INSTRUCTIONS.md) | Docker and native setup, examples, tests, and troubleshooting |
| [Architecture](docs/ARCHITECTURE.md) | API lifecycle, streaming, data model, and design decisions |
| [Memory architecture](docs/MEMORY_ARCHITECTURE.md) | Memory selection, budgeting, scope, and deletion |
| [AI concepts](docs/AI_CONCEPTS.md) and [learning notes](docs/LEARNING_NOTES.md) | Theory, worked experiments, and results |
| [Interview questions](docs/INTERVIEW_QUESTIONS.md) | 44 questions and answers from fundamentals to system design |
| [Security review](docs/SECURITY_REVIEW.md) | Local network, memory privacy, and remaining deployment boundaries |

### Current limits and future work

ChatMind is a local, single-user app. Token counts are estimates. Mock benchmark results describe application behavior, and the default lexical encoder can miss paraphrases. An installed Ollama model has been tested with a synthetic preference. MiniLM quality, larger dataset performance, and multi-user isolation require separate verification.

Potential extensions include hybrid memory, approval-based memory extraction, indexed retrieval at larger scale, provider-reported token usage, and multi-user access.
