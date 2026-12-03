# Project status

**Milestone** — Phase 7 portfolio release.

- The local MVP includes persistent chat, four memory strategies, scoped saved records, context inspection, comparison, a 24-case benchmark, and a responsive Learning Center.
- Python 3.12.16 and Node 24 verification passed. The suite has 15 backend tests, three frontend tests, and six standalone experiments. Ruff, the production build, and actionlint passed.
- A disposable Compose stack verified migrations, PostgreSQL 17 and pgvector retrieval, streaming, comparison, and persistence after restarting the backend and database. Chromium verified the local dashboard and supplied the portfolio screenshots using synthetic conversations.
- A live check with the installed Ollama `qwen3:1.7b` model recalled a saved synthetic preference. MiniLM effectiveness and production-scale performance remain future verification.
- Portfolio documentation includes a running guide, system and memory architecture, AI concept explanations, evaluation findings, security notes, and 44 interview questions with answers.
- See the [GitHub repository](https://github.com/SAHILDAS/chat-mind) and [Actions history](https://github.com/SAHILDAS/chat-mind/actions) for the public source and hosted CI results.

Release commit message `feat: publish ChatMind conversational memory workbench`
