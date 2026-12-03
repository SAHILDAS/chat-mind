# Phase 1 learning notes

These results were reproduced on Ubuntu with Python 3.14.4 and NumPy 2.3.5. The scripts use fixed fixtures, a rule-based Mock reply, and a word-count token estimate with illustrative framing overhead.

| Experiment | Mechanism | Observed result | Common mistake |
|---|---|---|---|
| [Stateless requests](../experiments/01_stateless_llm.py) | The Mock reads only the messages supplied in its current request. Replaying a preference gives the next request access to it. | Without replay it returned “Unknown”. With replay it returned “Python”. | Treating saved history as if the model automatically sees it. |
| [Full buffer](../experiments/02_buffer_memory.py) | Append every completed turn and replay the entire buffer in chronological order. | Estimated input grew from 39 tokens at one turn to 147 at ten. The preference remained available. | Letting the replay buffer grow without a model-specific limit. |
| [Sliding window](../experiments/03_sliding_window.py) | Select the most recent complete turns. The current question stays outside the history window. | Windows of 0, 2, 5, and 10 turns used estimated inputs of 25, 49, 85, and 147. Only the 10-turn window retained the preference. | Slicing individual messages and leaving an assistant reply without its user turn. |
| [Summary](../experiments/04_summary_memory.py) | An extractive rule simulates compression by keeping selected source sentences. | The summary reduced estimated tokens from 130 to 18 (86.2%). It retained the language and theme preferences and dropped the demo time. | Measuring compression without checking which facts were lost. |
| [Cosine retrieval](../experiments/05_semantic_memory.py) | Normalize the dot product by both vector lengths, filter by similarity threshold, then rank and take Top-K. | Hand-authored vectors ranked PostgreSQL first at 0.995 and a document analyzer second at 0.528. | Treating a high score as verified truth or assuming every Top-K result is relevant. |
| [Budgeting](../experiments/06_context_budget.py) | Subtract reserved output and safety margin. Fit required messages first, then complete turns, a summary, and saved memories. | The request fit at 57 of 70 estimated tokens. Oversized optional items and a duplicate were excluded. Oversized required input and an insufficient budget produced errors. | Silently trimming the latest question or counting message text without framing. |

## Try changing one input

- Move the preference to the last turn in the sliding-window fixture. Predict which windows can recall it before running the experiment.
- Add the demo date to the summary extraction rule and compare how much the estimated summary size changes.
- Raise the similarity threshold from 0.35 to 0.60 and identify which candidate disappears.
- Lower the context window and check how many complete turns fit. The system instructions and current question get space first.

## How this carries into the application

ChatMind will persist the transcript separately from context selection. Storage provides durable state. The strategy decides which state is useful, and the context builder decides what actually fits. The inspector will expose those decisions per request. The app will need provider-specific token accounting where available, CPU model embeddings, source scope checks, summary versioning, and deletion of derived data. This phase uses fixture vectors and a deliberately narrow mock rule, so its outputs describe the experiment behavior only.

## Interview prompts

- **How can a stateless inference call support a conversation?** The application replays selected message turns or retrieves relevant records and supplies them as part of each request.
- **When can a sliding window outperform a full buffer?** It can use fewer input tokens when the task depends on recent turns. Older details need another retrieval mechanism if they matter.
- **What does cosine similarity measure?** It measures the alignment of two nonzero vectors. Retrieval quality also depends on the encoder, corpus, scope filters, and relevance threshold.
- **How do you budget an oversized request?** Reserve generation space and framing overhead, keep required content, trim optional content by priority, and return a clear error when required content alone exceeds the budget.

## Phase 2 · Persistence and inference

The API writes a user message and its simulated reply in one transaction. A request that fails during generation leaves the conversation without a partial turn. Each conversation has its own sequence so the transcript stays ordered and scoped. The Mock provider receives the current message through the same interface that the memory service will use to supply selected history in Phase 3.

The synchronous Mock runs while the conversation write lock is held because its work is immediate. Real inference and streaming will need short database transactions around generation state changes so slow requests do not hold that lock.

## Phase 3 · Selection is observable

The same programming-language question returned “Unknown” in an empty-context request and “Python” when history, a summary, or a saved preference was supplied. The Context Inspector shows where the fact came from and how much estimated space it used. In the sharing test, retrieval excluded an unapproved record even with receiving-side sharing enabled. It only appeared after both permissions were present.

A provider request can be within the application's estimated budget while a tokenizer reports a different count. Likewise, a high cosine score signals a close vector, while truth and freshness depend on the stored source. The default Mock and hashed vectors are useful for checking application behavior. Real model evaluation remains a separate step.

## Phase 4 · Streaming and inspection

The browser receives Mock chunks over server-sent events. ChatMind streams the simulated text it has already computed, so the measured generation time does not include the deliberate chunk pacing. The transcript becomes durable on completion. The browser checks persisted history after a stop request to distinguish a cancelled turn from a reply that finished just before cancellation. Regeneration replaces the latest completed turn atomically and recalculates context for the same question.

## Phase 5 · Comparison and evaluation

Hold the question, conversation, and provider fixed when comparing memory strategies. This isolates the change in context selection. A human-supplied expected term supports a quick comparison, while the benchmark uses explicit recall and retrieval labels. Precision answers how many supplied records were relevant. Recall answers how many labeled relevant records were supplied. The default encoder's nine correct retrievals had perfect precision on this fixture and still missed two relevant records.

## Phase 6 · Running the same app through two database paths

PostgreSQL with pgvector performs the cosine ranking in the database. The SQLite fallback ranks the same shape of stored embeddings in Python. The inspector records which engine selected the saved records. Container restart verification checks persistence at the application boundary by reading the same message, context snapshot, and evaluation IDs after the database and backend restart.
