# Run ChatMind

## Docker Compose

From the repository root:

```bash
cp -n .env.example .env
docker compose up --build --wait
```

Open <http://127.0.0.1:8080>. PostgreSQL and FastAPI stay inside the Compose network. The frontend reverse proxy publishes only the loopback port. Edit `CHATMIND_PORT` in `.env` if 8080 is occupied. The sample database password is for the isolated development cluster. Choose a different `CHATMIND_DB_PASSWORD` before creating a new volume if needed. Editing that environment variable after initialization does not change the database role password.

Alembic runs on backend startup. The first database initialization installs pgvector. The named database volume retains conversations, saved memories, and evaluation runs across service restarts. Stop the stack with `docker compose down`. Adding `--volumes` deletes the stored database for that Compose project.

The Compose bundle defaults to Mock. Use the native Ollama setup below to connect to an existing host-local runtime.

### Verify a disposable Compose stack

```bash
export COMPOSE_PROJECT_NAME=chatmind-check
export CHATMIND_PORT=58080
state=$(mktemp)
docker compose up --build --wait
python3 scripts/smoke_compose.py --url "http://127.0.0.1:$CHATMIND_PORT" --state "$state"
docker compose stop backend database
docker compose up --wait
python3 scripts/smoke_compose.py --url "http://127.0.0.1:$CHATMIND_PORT" --state "$state" --verify
docker compose down --volumes
rm -f "$state"
```

## Run the backend natively

Run commands from the `backend` directory. Use Python 3.12 or later and `uv`.

```bash
uv sync --locked
uv run --locked alembic upgrade head
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The default SQLite file is `backend/chatmind.db` when you start from that directory. For a separate PostgreSQL database you already provisioned, export `CHATMIND_DATABASE_URL` in the shell running both Alembic and Uvicorn. A local socket URL can look like `postgresql+psycopg:///chatmind`. Use a database dedicated to ChatMind. The migrations require no extensions. Retrieval uses pgvector when the database has it installed and falls back to Python cosine ranking otherwise.

## Open the dashboard

With the backend running, open a second terminal from the project root. Use Node.js 24 or a compatible Vite runtime.

```bash
cd frontend
npm ci
npm run dev
```

Open <http://127.0.0.1:5173>. The frontend proxies API requests to <http://127.0.0.1:8000>. Set `CHATMIND_API_TARGET` before starting Vite if the backend uses a different local port.

Use **Start a conversation** or open the **Learning Center** for a guided recall exercise. Use **Inspect context** on a reply to see its request. Mock supports streaming and a Stop button. A turn that finishes before cancellation reaches the server can already be saved. The client reloads the transcript to show what was persisted. Ollama currently returns a complete reply through the synchronous endpoint.

Build and test the frontend with `npm run build` and `npm test` from `frontend`. To preview the production build locally with the same API proxy, run `npm run preview` with the backend running.

## Try the API

Open <http://127.0.0.1:8000/docs> or use curl. Copy the returned conversation ID into the second request.

```bash
curl -fsS http://127.0.0.1:8000/api/v1/health
curl -fsS http://127.0.0.1:8000/api/v1/conversations \
  -H 'Content-Type: application/json' -d '{"title":"First session"}'

conversation_id='<returned conversation ID>'
curl -fsS "http://127.0.0.1:8000/api/v1/conversations/$conversation_id/messages" \
  -H 'Content-Type: application/json' -d '{"content":"My preferred language is Python."}'
curl -fsS "http://127.0.0.1:8000/api/v1/conversations/$conversation_id/messages"
```

Restart Uvicorn with the same database URL and repeat the last request to verify persistence. OpenAPI includes rename, title search, pagination, and delete operations. Deleting a conversation deletes its messages.

## Verify the backend

```bash
uv run --locked pytest -q
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked alembic check
```

The test suite uses isolated SQLite databases. Run the final command after migrating the configured database to check for schema drift. If the API reports a missing table, apply the migration and check that the migration and API processes use the same database URL and working directory.

## Try memory and inspect a request

With the server running, open the API guide at <http://127.0.0.1:8000/docs>.

1. Create a conversation and send “My preferred programming language is Python.”
2. Ask “What is my preferred programming language?” The default strategy is `none`.
3. Set `memory_strategy` to `window` using `PUT /api/v1/conversations/{id}/settings`. Ask the question again and use the resulting assistant ID with `GET /api/v1/context/{message_id}`.
4. Save the preference with `POST /api/v1/memories` and select `semantic` in the conversation settings. Inspect the selected record and its similarity score.
5. To share the record, approve it through `PUT /api/v1/memories/{id}/sharing` and enable `shared_memory_enabled` in the receiving conversation settings.

`PUT` replaces the conversation settings. Include any prior settings you intend to preserve. Settings changes affect future requests.

## Optional local models

For a running Ollama server with a model already installed, set the real model tag before launching Uvicorn. Then select `ollama` using the conversation settings endpoint.

```bash
export CHATMIND_OLLAMA_URL=http://127.0.0.1:11434
export CHATMIND_OLLAMA_MODEL='<installed-model-tag>'
```

For semantic embeddings, install a compatible CPU build of Sentence Transformers in the backend environment and use a local MiniLM snapshot. Keep the actual snapshot revision with the path.

```bash
export CHATMIND_MINILM_PATH='/absolute/path/to/local/all-MiniLM-L6-v2/snapshot'
export CHATMIND_MINILM_REVISION='<snapshot revision>'
```

The backend loads local files only. Saved vectors are revision-scoped. After changing encoders, recreate any memories you want indexed by the new encoder. The default configuration uses deterministic word-overlap vectors.


## Compare strategies and run evaluations

Open **Memory Comparison**, choose a conversation with useful history, choose two strategies, and enter the same question for both. An optional expected fact adds a whole-term match to each reply. Comparison uses the saved model and settings on a consistent snapshot of the conversation and saves no chat turns.

Open **Analytics** and select **Run benchmark** to evaluate the versioned fixture set. Inspect the summary and expand individual cases. The latest report reloads with the dashboard. To call the same operations directly, use `POST /api/v1/memory/compare`, `POST /api/v1/evaluations/run`, and `GET /api/v1/evaluations/latest` in the interactive API guide.
