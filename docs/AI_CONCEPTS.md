# AI concepts in ChatMind

Use the [Learning Center and experiments](../README.md) alongside this guide. Each concept includes a practical example and a source reference.

## 1. Stateless inference and conversation state

**In plain language.** A new inference call can answer from the messages it receives. The app decides which earlier messages to send again.

**Mechanism.** Conversation state is an application record. An inference request serializes selected messages into roles such as system, user, and assistant. The model consumes that request within its context window.

**Try it.** Save “My preferred programming language is Python” in a turn. Ask for the preference under No memory, then enable Sliding window and ask again while the original turn is recent. [Stateless experiment](../experiments/01_stateless_llm.py), [context builder](../backend/app/context.py)

**Common mistake.** Saving a message to the database does not cause it to appear in later model requests.

## 2. Memory taxonomy and strategies

**In plain language.** Recent chat feels like short-term memory, while a saved preference can survive many sessions.

**Mechanism.** The context sent to the model acts as working memory. Individual transcripts are episodic records. Saved facts and preferences act as semantic records, even when a lexical encoder ranks them. Procedural memory refers to reusable skills or processes and is outside this project. A buffer replays history, a window caps recent turns, a summary compresses older turns, and vector retrieval selects by similarity. A hybrid combines several sources.

**Try it.** Move a preference beyond a one-turn window. Compare that reply with a request that uses the rolling summary. Full buffer appears in the standalone experiment, and the running app implements No memory, Sliding window, Summary, and Semantic retrieval. [Buffer experiment](../experiments/02_buffer_memory.py), [window experiment](../experiments/03_sliding_window.py)

**Common mistake.** Treating working memory, durable storage, and semantic retrieval as interchangeable.

## 3. Embeddings, similarity, and ranking

**In plain language.** An encoder converts text to a list of numbers so the app can compare it with other text.

**Mechanism.** Cosine similarity divides the dot product by both vector norms. A compatible encoder and revision must produce vectors in the same space. ChatMind filters by scope and revision, orders by cosine score, deduplicates, and takes up to K records above a threshold before budgeting. The local hashed encoder uses word overlap. MiniLM is an optional learned encoder. PostgreSQL with pgvector and the Python fallback both use exact ranking.

**Try it.** Raise the threshold in the experiment or use “Which coding language do I favor?” in the benchmark to see a lexical paraphrase miss. [Cosine experiment](../experiments/05_semantic_memory.py), [embedding adapters](../backend/app/embeddings.py)

**Common mistake.** Interpreting a similarity score as factual confidence or adding incompatible vectors to the same search.

## 4. Context windows and budgeting

**In plain language.** Every request has room for only so much text. Leave space for the reply before adding history.

**Mechanism.** ChatMind subtracts the output reserve and safety margin from the configured window. It estimates bytes per token and framing overhead, keeps required messages, prioritizes complete recent turns, and then fits optional entries. It excludes optional items when necessary and rejects a required request that cannot fit. Provider tokenization can differ from the estimate. Long-prompt position effects, including lost-in-the-middle, can reduce recall even when a fact fits.

**Try it.** Set the window to 512, send a long turn at a larger window setting, then switch back to 512 and inspect which prior entries are excluded. [Budget experiment](../experiments/06_context_budget.py), [context builder](../backend/app/context.py)

**Common mistake.** Counting only raw message text or assuming every token inside the window receives equal attention.

## 5. Summarization and compression

**In plain language.** A short note can preserve the gist of a long conversation while losing details.

**Mechanism.** The application caches a versioned extractive summary at a covered sequence boundary and extends the latest compatible summary when that boundary advances. It keeps the source message IDs and limits the summary text. The current rule extracts user excerpts. It can omit assistant content, dates, and other details.

**Try it.** Compare the summary experiment's preserved preferences with the scheduled demo time, which disappears from the extracted text. [Summary experiment](../experiments/04_summary_memory.py)

**Common mistake.** Assuming a summary faithfully replaces the original transcript or repeatedly summarizing an unchanged prefix.

## 6. Memory scope, updates, and deletion

**In plain language.** A fact saved for one chat stays there until you share it and allow the other chat to use shared records.

**Mechanism.** Retrieval filters for a matching conversation or an approved record when the receiving conversation opts in. The stored embedding is revision-scoped. Deleting a record removes its vector and makes snapshots that referenced it unavailable. Earlier messages and summaries can still contain the same fact. Updates can be represented by saving a replacement and deleting the old record. Automatic contradiction resolution is future work.

**Try it.** Save a preference in one chat, try retrieving it from a second chat, then enable both permissions and try again. [Memory architecture](MEMORY_ARCHITECTURE.md)

**Common mistake.** Enabling global retrieval by default or promising that deleting one record removes matching text everywhere.

## 7. Reliability and stored instructions

**In plain language.** A stored fact can be wrong, outdated, or phrased as a command. It still needs to be treated as data.

**Mechanism.** Retrieved content is delimited and labeled as untrusted reference data. Scope checks happen before scoring. Deduplication and thresholds limit repetitive and irrelevant entries. Delimiting reduces ambiguity for the model while provider behavior remains probabilistic. Recent-history fallback is visible when embedding retrieval fails.

**Try it.** Open the stored-instruction case in Analytics and inspect its retrieved record. Its text enters as reference material in the request rather than as a system instruction. [Security review](SECURITY_REVIEW.md), [evaluation report](EVALUATION_REPORT.md)

**Common mistake.** Treating delimiters as a complete defense or auto-saving unreviewed model responses as authoritative facts.

## 8. Evaluation

**In plain language.** Compare answers and the information supplied to the model. A correct answer can hide a retrieval miss.

**Mechanism.** ChatMind isolates the strategy change in paired comparisons. The benchmark measures exact recall, expected fact inclusion, retrieved-record precision and recall, isolation, budget, estimated tokens, and latency. Mock results test application behavior. Real-model quality requires separate evaluation with an appropriate model and labeled cases.

**Try it.** Run the 24-case dataset. Inspect a language paraphrase with no retrieved record, then compare retrieval precision and recall at the aggregate level. [Evaluation implementation](../backend/app/evaluation.py), [evaluation report](EVALUATION_REPORT.md)

**Common mistake.** Reporting precision on retrieved records alone as proof that all relevant records were found.

Practice responses are in [Interview Questions](INTERVIEW_QUESTIONS.md).
