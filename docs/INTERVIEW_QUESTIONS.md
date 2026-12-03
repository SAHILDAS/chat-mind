# Conversational AI interview questions

## Fundamentals

1. **Why do we call inference stateless?** An ordinary inference call answers from the request it receives. If the application expects continuity, it must replay relevant history or retrieve it from another store.
2. **What is conversation state?** It is the durable record of turns, session identifiers, and application settings that can be read or updated between requests.
3. **What do system, user, and assistant roles represent?** They distinguish application instructions, user input or explicitly marked reference data, and prior model replies. Role serialization depends on the provider.
4. **What is a context window?** It is the model's token capacity for the request and generated response. The app subtracts output reserve and overhead before selecting optional input.
5. **Is an application token estimate the same as a billed count?** Only provider usage or a compatible tokenizer can establish model-specific counts. Estimates help budget and should be labeled.
6. **What is working memory in a chat app?** It is the context assembled for the current request. Persisted information becomes working memory only when selected and supplied.
7. **How do episodic and semantic memory differ?** Episodic records describe events or exchanges. Semantic records describe generalizable facts or preferences that may apply beyond one event.
8. **What is procedural memory?** It describes reusable procedures or skills. ChatMind models transcripts and saved facts, and leaves reusable skill execution outside its scope.
9. **How does a full buffer work?** It replays all selected prior turns in chronological order. Its input grows over time, so a production implementation must enforce a context cap.
10. **How does a sliding window differ?** It keeps a fixed number of recent turns. It bounds routine input and can omit older facts that are still relevant.
11. **What is summary memory?** It replaces a portion of history with compressed text and usually retains recent turns verbatim. Its value depends on which facts survive compression.
12. **What is vector memory?** It stores text with an embedding so a query can retrieve likely relevant records by vector similarity.
13. **What is hybrid memory?** It combines more than one strategy, for example recent turns plus a summary and ranked saved facts. It requires deduplication and a shared context budget.
14. **What does an embedding dimension tell you?** It is the number of scalar features in a vector. Equal dimension alone does not establish that two encoders use the same vector space.

## Retrieval and context engineering

15. **How does cosine similarity work?** Divide the dot product by the product of the two vector norms. It measures direction rather than magnitude. Handle zero vectors explicitly.
16. **What does a high similarity score tell you?** The vectors are close under the chosen metric. The underlying records may still be false, stale, or out of scope.
17. **What happens when K increases?** More candidates can improve recall and can also increase irrelevant content, inference cost, and competition for context space.
18. **Why use a similarity threshold with Top-K?** A minimum score lets the retriever return fewer or zero records when the candidates are weak.
19. **Why apply metadata filters before retrieval?** They limit work and enforce which records can participate in ranking. A filter after exposure to another subsystem may already be too late.
20. **What problem do approximate indexes solve?** They reduce search work for larger corpora and trade some exactness for latency. Measure both latency and recall on a representative corpus.
21. **How does ChatMind rank its vectors?** PostgreSQL with pgvector uses an exact cosine-distance expression. SQLite and PostgreSQL without the extension score in Python. The MVP uses no approximate index.
22. **Why version the embedding model?** Encoder revisions can change the geometry of the vector space. Version tags let the app query compatible records and plan safe re-embedding.
23. **Why can hashed word vectors miss paraphrases?** They primarily represent word overlap. Phrases with equivalent meaning and different words can occupy distant positions.
24. **What belongs in context first?** Required instructions and the current question get capacity first. Fit recent turns and strategy-specific candidates using a documented priority order.
25. **What should happen when required input exceeds the budget?** Return a clear validation error. Silently truncating the user's question can change its meaning.
26. **What is lost-in-the-middle behavior?** Relevant information deep inside a long prompt may receive less effective attention than information nearer its beginning or end. Evaluate placement as well as capacity.
27. **Why store summary source IDs and a covered boundary?** You can reproduce decisions, reuse an unchanged summary, and invalidate derived state when a source changes.
28. **How can context deduplication help?** It avoids repeating substantially identical information across history, summaries, and saved records. Deduplication should preserve provenance and distinct facts.

## Reliability, security, and system design

29. **What is memory hallucination?** It is a claim about a remembered fact without sufficient support in available context. Inspect the supplied request and score facts against ground truth.
30. **How can stored text carry unwanted instructions?** User or retrieved text may present commands as part of the data. Keep it outside system instructions, delimit it, and test authorization independently of provider compliance.
31. **What is memory poisoning?** Unreliable inputs become persistent facts and influence later requests. Explicit approval, provenance, scope, and revocation reduce the chance of persistent bad data.
32. **What recovery makes sense when embeddings are unavailable?** A visible recent-turn fallback can keep the chat usable if the strategy allows it. Preserve warning metadata and distinguish an empty result from a failed retrieval.
33. **How would you handle contradictory memories?** Preserve source, timestamp, and scope. Apply a deterministic precedence policy for clearly superseded facts and ask for confirmation when the conflict matters.
34. **How would you stop memory leakage between users?** Authenticate callers, authorize ownership at every read and write, scope candidates before scoring, and test that exports and inspector snapshots obey the same boundary. ChatMind only demonstrates conversation isolation in a local single-user setting.
35. **How would you implement memory deletion?** Delete the record and its vector, invalidate snapshots and cached retrievals, and follow provenance links to identify summaries or history subject to the deletion policy. Distinguish direct record deletion from deleting every copy of a fact.
36. **How would you maintain conversations with thousands of messages?** Treat the transcript as durable storage, use cursor pagination and a short recent window, compress older spans incrementally, and retrieve relevant records with provenance and a bounded context budget.
37. **How would you design memory for one million users?** Introduce tenant authorization, partitioning, per-tenant retention, idempotent index updates, bounded inference concurrency, quotas, and workload tests. The local MVP supplies an architectural example and has no production-scale throughput claim.
38. **How would you reduce tokens while preserving response quality?** Compare recent-turn limits, selective retrieval, and summaries on matched tasks. Measure recall and response quality alongside tokens, latency, and cost.
39. **How do you evaluate a semantic retriever?** Label the records that should be available, measure Precision@K and Recall@K, track forbidden and irrelevant retrieval, and include paraphrases, outdated records, scope, and deletion.
40. **Why use Mock in evaluation?** It isolates application behavior from provider drift. Use representative live runs to measure model quality and keep the two scorecards separate.
41. **Why fix the inputs for a strategy comparison?** If history, provider, question, or generation settings change, their effects become confounded with the change in strategy.
42. **What would you measure before optimizing latency?** Separate embedding, lookup, context construction, time to first token, and generation. Check cold and warm paths and report the hardware, sample size, and percentiles.
43. **When should a streamed reply become durable?** Choose an explicit commit rule. ChatMind commits the complete turn before its completion event. The client reloads history to resolve a stop request that raced with commitment.
44. **Why keep benchmark fixtures outside the user's workspace data?** A fixture may intentionally contain conflicts or forbidden content. Isolation keeps evaluation reproducible and prevents its records from appearing in real chat retrieval.
