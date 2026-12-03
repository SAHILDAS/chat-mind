# System architecture

ChatMind is a local, single-user modular monolith. React renders the workbench. FastAPI owns conversation state, memory selection, provider calls, and evaluation. SQLAlchemy and Alembic keep the persistence layer portable between SQLite and PostgreSQL.

```mermaid
flowchart LR
    Browser["React dashboard"] --> Proxy["nginx or Vite proxy"]
    Proxy --> API["FastAPI REST and SSE"]
    API --> Chat["Conversation operations"]
    API --> Evaluation["Comparison and synthetic evaluation"]
    Chat --> Context["Context builder"]
    Evaluation --> Context
    Context --> Embedding["Hashed words or local MiniLM"]
    Context --> Store[("SQLite or PostgreSQL + pgvector")]
    Chat --> Provider["Mock or Ollama"]
    Chat --> Store
    Evaluation --> Store
```

## Request lifecycle

1. The API validates the request, locks the conversation, and loads its settings.
2. The context builder reserves output space, gives instructions and the current question priority, and fits eligible context around them. Strategy selection determines whether those candidates come from recent history, a summary, or saved memories.
3. The provider adapter receives the ordered message list. Mock supports a deterministic programming-language recall prompt. Ollama runs a configured local model with a timeout and a single active generation slot per worker process.
4. The backend persists the user message, assistant reply, and context snapshot in the same transaction. A failed request rolls back the turn. A regenerated reply replaces the latest pair atomically.
5. The inspector resolves saved memory references when the snapshot is read. If a referenced record was deleted, the API returns HTTP 410 for that snapshot.

The Mock streaming endpoint sends deltas over SSE and commits the pair before the completion event. If a client disconnects before commitment, the transaction rolls back. A stop that arrives after commitment leaves the finished turn available. The Mock adapter computes its reply before streaming the chunks. Ollama currently uses synchronous requests.

A comparison reads a consistent database snapshot, applies two strategies to equivalent inputs, and returns both reports without writing chat turns or summary versions. The benchmark uses an isolated in-memory database for fixtures and stores only the resulting report in the workspace database.

## Data model

```mermaid
erDiagram
    CONVERSATIONS ||--o{ MESSAGES : contains
    CONVERSATIONS ||--o{ MEMORIES : originates
    CONVERSATIONS ||--o{ CONVERSATION_SUMMARIES : derives
    MESSAGES ||--o| CONTEXT_SNAPSHOTS : records

    CONVERSATIONS {
        uuid id PK
        string title
        string memory_strategy
        boolean shared_memory_enabled
        string provider
        datetime updated_at
    }
    MESSAGES {
        uuid id PK
        uuid conversation_id FK
        int sequence
        string role
        text content
    }
    MEMORIES {
        uuid id PK
        uuid conversation_id FK
        text content
        datetime shared_at
        json embedding
        string embedding_model
    }
    CONVERSATION_SUMMARIES {
        uuid id PK
        uuid conversation_id FK
        int end_sequence
        int version
        json sources
    }
    CONTEXT_SNAPSHOTS {
        uuid message_id PK
        json report
    }
    EVALUATION_RUNS {
        uuid id PK
        string dataset_version
        string dataset_digest
        json report
    }
```

Message sequence is unique within a conversation. Foreign keys cascade when a conversation is deleted. Evaluation runs are independent of chat data. Timestamps are stored or normalized to UTC. Snapshots retain assembly metadata and resolve immutable saved-memory text on read.

## Design decisions

| Decision | Reason and trade-off |
|---|---|
| Provider and embedding interfaces | Mock and real backends share call sites, and tests can inject deterministic substitutes. Model-specific capabilities still need explicit handling. |
| Central context builder | Live chat, comparison, and evaluation use the same budget and selection logic. This makes results comparable and puts budgeting changes in one place. |
| JSON vectors and two scoring engines | A single schema supports both databases. PostgreSQL casts eligible rows for exact pgvector ranking. SQLite uses Python cosine similarity. Large corpora would need benchmarked indexes and a reindexing plan. |
| Transactional turn writes | A chat never exposes a partial committed turn. The current synchronous provider path can hold a conversation write lock during generation. |
| Local same-origin proxy | The browser uses the same API path in dev and Compose. The service is intended for local single-user use. |

The versioned API covers conversations, settings, messages, provider capabilities, saved memories, context snapshots, comparison, analytics, and evaluations. See the [running guide](RUNNING_INSTRUCTIONS.md) for commands and native OpenAPI access. See the [memory design](MEMORY_ARCHITECTURE.md) and [security review](SECURITY_REVIEW.md) for data lifecycle details.
