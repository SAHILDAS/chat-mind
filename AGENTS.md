# Working on ChatMind

Read [PROJECT_STATUS.md](PROJECT_STATUS.md) and the [running guide](docs/RUNNING_INSTRUCTIONS.md) before changing the application. The project is local and single-user, with Mock as the default provider.

- Preserve the shared context builder used by chat, comparison, and evaluation. Keep budget, memory eligibility, and deletion behavior visible in the inspector.
- Use Alembic for schema changes and keep SQLite and PostgreSQL paths compatible. Keep data and credentials out of commits and use isolated fixtures.
- Run backend tests and Ruff, frontend tests and build, and the Compose smoke test when a change affects integration.
- Update the relevant learning notes and status with observed results. Clearly label simulations and estimates.
