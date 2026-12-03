# Local security review

| Area | Verified control or current boundary |
|---|---|
| Network exposure | The native server and Compose frontend publish on loopback. Compose does not publish FastAPI or PostgreSQL ports. The API rejects foreign Host headers and cross-origin browser writes. |
| Browser rendering | Markdown skips raw HTML and image embeds. nginx adds a same-origin content security policy, blocks framing, and caps request bodies at 256 KiB. API responses use `Cache-Control: no-store`. |
| Runtime and credentials | Frontend and backend application containers run as non-root users. Docker build contexts allowlist source and dependency files. The isolated development database uses a configured password. No provider credentials are required by Mock. |
| Input and inference | FastAPI validates message, memory, and settings payloads. Rejected input values are removed from validation responses. Ollama has a request timeout and one concurrent generation slot per backend process. |
| Memory privacy | Saved memories require both record approval and receiving-conversation opt-in to cross scopes. Deleting a memory removes its vector and invalidates inspector snapshots that reference it. Original transcripts or replies can retain the same facts. |
| Stored instructions | Memories and summaries are labeled as untrusted reference data. Synthetic evaluation verifies delimiting and scope. Model compliance remains probabilistic. |

ChatMind is an unauthenticated, single-user workbench. Database volumes contain conversation and context text. The controls above are intended for local use. Public hosting or multi-user access would require authentication, ownership checks, HTTPS, stronger database role separation, and an operational retention policy.

The Phase 6 review included backend privacy regressions, a live Compose smoke test, package advisory checks, and a scan for common key patterns in project sources. The package audit covers the Python and npm dependencies. Base image and production-architecture assessments are separate.
