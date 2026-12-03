# Memory architecture

| Strategy | Supplies to the provider | Useful when |
|---|---|---|
| None | System instructions and current question | Establishing a baseline for recall |
| Sliding window | Complete recent turns in chronological order | Continuing a discussion about recent events |
| Summary | Recent turns plus a rolling extractive summary | Keeping a bounded representation of earlier messages |
| Semantic | Top-K scoped saved memories above a similarity threshold | Finding older saved facts relevant to the current question |

The summary stores its version, covered sequence boundary, source message IDs, and creation timestamp. It reuses an existing summary at the same boundary and extends the latest earlier summary when the boundary moves forward. It selects excerpts from user messages and may drop or truncate older details. Transcript rows remain available.

Memory creation computes an embedding once. Retrieval filters by conversation, sharing approval, and encoder revision before cosine ranking. The default hashed word encoder measures lexical overlap and can miss paraphrases. The optional MiniLM encoder uses the supplied local model and revision. Both databases store vectors in JSON so existing records work with either backend. On PostgreSQL with pgvector installed, retrieval casts vectors and ranks eligible rows with the pgvector cosine-distance operator. SQLite and PostgreSQL without the extension use the Python cosine calculation. The inspector records the active scoring engine. Both paths use exact scans for a small local dataset.

## Context and privacy

The builder reserves 256 estimated output tokens and a 64-token safety margin. It fits instructions and the current question first, then optional entries in priority order. It drops oversized optional entries as complete units and rejects an oversized required request. The inspector reports the ordered messages supplied to the provider, token estimates, omissions during budget selection, similarity scores, and timings. The byte-based estimator can differ from model tokenization.

Saved records need two permissions to appear in another conversation. The record must be explicitly approved and the receiving conversation must opt in. Revocation affects future retrieval. Delimited saved text and summaries are passed as untrusted reference data with an instruction to ignore instructions embedded in those records. Model behavior still requires evaluation.

Deleting a saved record removes its vector. Inspecting a historical snapshot that referenced a deleted memory returns HTTP 410. The snapshot stores the reference and selection metadata, and resolves the saved text at inspection time. History and model replies can still contain the same information. Deleting the originating conversation also deletes its saved memories, summaries, messages, and snapshots.

The Mock understands a fixed programming-language recall question. Its behavior measures the demo's context selection. Real response quality, embedding performance, and broader recall are separate evaluation tasks. The synchronous API holds the database write transaction during generation. Streaming and shorter generation transaction boundaries are follow-up work.
