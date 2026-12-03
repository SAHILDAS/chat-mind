"""Versioned chat, saved-memory, and context inspection endpoints."""

import asyncio
import json
import os
from collections.abc import Iterator
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .context import STRATEGIES, BudgetExceeded, build_context, reference
from .database import database_url, make_engine
from .embeddings import Embedder, LexicalEmbedder, MiniLMEmbedder
from .evaluation import assess_strategy, includes_fact, run_benchmark
from .models import (
    ContextSnapshot,
    Conversation,
    EvaluationRun,
    Memory,
    Message,
    utc_now,
)
from .providers import MockProvider, OllamaProvider, Provider, ProviderUnavailable
from .schemas import (
    ComparisonInput,
    ConversationInput,
    ConversationView,
    MemoryApproval,
    MemoryInput,
    MemorySettings,
    MemoryView,
    MessageInput,
    MessageView,
    TurnView,
    ensure_utc,
)

router = APIRouter(prefix="/api/v1")


def get_db(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


def get_embedder(request: Request) -> Embedder:
    return request.app.state.embedder


def get_provider(request: Request) -> Provider:
    return request.app.state.provider


Database = Annotated[Session, Depends(get_db)]
EmbeddingProvider = Annotated[Embedder, Depends(get_embedder)]
GenerationProvider = Annotated[Provider, Depends(get_provider)]
PageSize = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def find_conversation(db: Session, conversation_id: UUID) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")
    return conversation


@router.get("/health")
def health(db: Database):
    db.execute(select(1))
    return {"status": "ok"}


@router.get("/providers")
def providers():
    available = [{"id": "mock", "models": ["mock-echo"], "simulated": True}]
    if model := os.getenv("CHATMIND_OLLAMA_MODEL"):
        available.append({"id": "ollama", "models": [model], "simulated": False})
    return available


@router.get("/memory/strategies")
def memory_strategies():
    return list(STRATEGIES)


@router.get("/conversations/{conversation_id}/settings", response_model=MemorySettings)
def read_settings(conversation_id: UUID, db: Database):
    return find_conversation(db, conversation_id)


@router.put("/conversations/{conversation_id}/settings", response_model=MemorySettings)
def write_settings(conversation_id: UUID, body: MemorySettings, db: Database):
    if body.provider == "ollama" and not os.getenv("CHATMIND_OLLAMA_MODEL"):
        raise HTTPException(
            422, "Configure an Ollama model before selecting this provider."
        )
    conversation = find_conversation(db, conversation_id)
    for name, value in body.model_dump().items():
        setattr(conversation, name, value)
    db.commit()
    return conversation


@router.post("/memories", status_code=201, response_model=MemoryView)
def create_memory(body: MemoryInput, db: Database, embedder: EmbeddingProvider):
    find_conversation(db, body.conversation_id)
    try:
        vector = embedder.embed(body.content)
    except (RuntimeError, OSError, ValueError) as error:
        raise HTTPException(503, "Could not embed the saved memory.") from error
    if not any(vector):
        raise HTTPException(422, "Memory content did not produce a usable embedding.")
    memory = Memory(
        **body.model_dump(), embedding=vector, embedding_model=embedder.name
    )
    db.add(memory)
    db.commit()
    return memory


@router.get("/memories", response_model=list[MemoryView])
def list_memories(
    db: Database,
    limit: PageSize = 50,
    offset: Offset = 0,
    conversation_id: UUID | None = None,
):
    query = select(Memory)
    if conversation_id is not None:
        query = query.where(Memory.conversation_id == conversation_id)
    return db.scalars(
        query.order_by(Memory.created_at.desc(), Memory.id).offset(offset).limit(limit)
    ).all()


def find_memory(db: Session, memory_id: UUID) -> Memory:
    memory = db.get(Memory, memory_id)
    if memory is None:
        raise HTTPException(404, "Memory not found.")
    return memory


@router.put("/memories/{memory_id}/sharing", response_model=MemoryView)
def share_memory(memory_id: UUID, body: MemoryApproval, db: Database):
    memory = find_memory(db, memory_id)
    if body.approved and memory.shared_at is None:
        memory.shared_at = utc_now()
    elif not body.approved:
        memory.shared_at = None
    db.commit()
    return memory


@router.delete("/memories/{memory_id}", status_code=204)
def delete_memory(memory_id: UUID, db: Database):
    db.delete(find_memory(db, memory_id))
    db.commit()


@router.get("/context/{message_id}")
def inspect_context(message_id: UUID, db: Database):
    snapshot = db.get(ContextSnapshot, message_id)
    if snapshot is None:
        raise HTTPException(404, "Context snapshot not found.")
    report = snapshot.report
    for entry in report["entries"]:
        if entry["kind"] == "memory":
            memory = db.get(Memory, UUID(entry["source_id"]))
            if memory is None:
                raise HTTPException(
                    410, "A saved memory used by this snapshot was deleted."
                )
            entry["content"] = reference("Memory", memory.content)
    return report


@router.post("/conversations", status_code=201, response_model=ConversationView)
def create_conversation(body: ConversationInput, db: Database):
    conversation = Conversation(title=body.title)
    db.add(conversation)
    db.commit()
    return conversation


@router.get("/conversations", response_model=list[ConversationView])
def list_conversations(
    db: Database,
    limit: PageSize = 30,
    offset: Offset = 0,
    search: Annotated[str | None, Query(max_length=120)] = None,
):
    query = select(Conversation)
    if search:
        query = query.where(Conversation.title.icontains(search, autoescape=True))
    return db.scalars(
        query.order_by(Conversation.updated_at.desc(), Conversation.id)
        .offset(offset)
        .limit(limit)
    ).all()


@router.get("/conversations/{conversation_id}", response_model=ConversationView)
def read_conversation(conversation_id: UUID, db: Database):
    return find_conversation(db, conversation_id)


@router.patch("/conversations/{conversation_id}", response_model=ConversationView)
def rename_conversation(conversation_id: UUID, body: ConversationInput, db: Database):
    conversation = find_conversation(db, conversation_id)
    conversation.title = body.title
    conversation.updated_at = utc_now()
    db.commit()
    return conversation


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, db: Database):
    db.delete(find_conversation(db, conversation_id))
    db.commit()


@router.get(
    "/conversations/{conversation_id}/messages", response_model=list[MessageView]
)
def list_messages(
    conversation_id: UUID, db: Database, limit: PageSize = 50, offset: Offset = 0
):
    find_conversation(db, conversation_id)
    return db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.sequence)
        .offset(offset)
        .limit(limit)
    ).all()


@router.post(
    "/conversations/{conversation_id}/messages",
    status_code=201,
    response_model=TurnView,
)
def send_message(
    conversation_id: UUID,
    body: MessageInput,
    db: Database,
    provider: GenerationProvider,
    embedder: EmbeddingProvider,
):
    turn = stage_message(conversation_id, body.content, db, provider, embedder)
    db.commit()
    return turn


def configured_provider(conversation: Conversation, default: Provider) -> Provider:
    if conversation.provider == "mock":
        return default
    model = os.getenv("CHATMIND_OLLAMA_MODEL")
    if not model:
        raise HTTPException(503, "Ollama model configuration is missing.")
    return OllamaProvider(model, conversation.context_window)


def stage_message(
    conversation_id: UUID,
    content: str,
    db: Session,
    provider: Provider,
    embedder: Embedder,
    require_mock: bool = False,
    replace: UUID | None = None,
):
    # Acquire the conversation write lock before allocating a pair of sequence numbers.
    locked_id = db.scalar(
        update(Conversation)
        .where(Conversation.id == conversation_id)
        .values(updated_at=utc_now())
        .returning(Conversation.id)
    )
    if locked_id is None:
        raise HTTPException(404, "Conversation not found.")

    last_sequence = (
        db.scalar(
            select(func.max(Message.sequence)).where(
                Message.conversation_id == conversation_id
            )
        )
        or 0
    )
    conversation = find_conversation(db, conversation_id)
    if require_mock and conversation.provider != "mock":
        raise HTTPException(409, "Streaming is available for Mock conversations.")
    if replace is not None:
        assistant = db.get(Message, replace)
        if (
            assistant is None
            or assistant.conversation_id != conversation_id
            or assistant.sequence != last_sequence
            or assistant.role != "assistant"
        ):
            raise HTTPException(
                409, "Only the latest assistant reply can be regenerated."
            )
        user = db.scalar(
            select(Message).where(
                Message.conversation_id == conversation_id,
                Message.sequence == last_sequence - 1,
            )
        )
        content = user.content
        db.delete(assistant)
        db.delete(user)
        db.flush()
        last_sequence -= 2
    provider = configured_provider(conversation, provider)
    try:
        started = perf_counter()
        messages, report = build_context(db, conversation, content, embedder)
        report["context_build_ms"] = (perf_counter() - started) * 1000
        started = perf_counter()
        reply = provider.generate(messages)
        report["generation_ms"] = (perf_counter() - started) * 1000
        report["provider"] = conversation.provider
    except BudgetExceeded as error:
        raise HTTPException(422, str(error)) from error
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error)) from error
    user = Message(
        conversation_id=conversation_id,
        sequence=last_sequence + 1,
        role="user",
        content=content,
    )
    assistant = Message(
        conversation_id=conversation_id,
        sequence=last_sequence + 2,
        role="assistant",
        content=reply,
    )
    db.add_all([user, assistant])
    db.flush()
    db.add(ContextSnapshot(message_id=assistant.id, report=report))
    return {
        "user": user,
        "assistant": assistant,
        "provider": conversation.provider,
        "simulated": conversation.provider == "mock",
    }


@router.post(
    "/conversations/{conversation_id}/messages/{assistant_id}/regenerate",
    response_model=TurnView,
)
def regenerate_message(
    conversation_id: UUID,
    assistant_id: UUID,
    db: Database,
    provider: GenerationProvider,
    embedder: EmbeddingProvider,
):
    # The original user message is loaded after locking the conversation.
    turn = stage_message(
        conversation_id,
        "",
        db,
        provider,
        embedder,
        replace=assistant_id,
    )
    db.commit()
    return turn


@router.post("/conversations/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: UUID,
    body: MessageInput,
    request: Request,
    provider: GenerationProvider,
    embedder: EmbeddingProvider,
):
    def encode(event: str, payload: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(payload)}\n\n"

    async def generate():
        db = Session(request.app.state.engine, expire_on_commit=False)
        try:
            turn = await run_in_threadpool(
                stage_message,
                conversation_id,
                body.content,
                db,
                provider,
                embedder,
                require_mock=True,
            )
            payload = TurnView.model_validate(turn).model_dump(mode="json")
            content = payload["assistant"]["content"]
            # Bound the time the local Mock stream holds the write transaction.
            chunk_size = max(16, (len(content) + 23) // 24)
            for offset in range(0, len(content), chunk_size):
                if await request.is_disconnected():
                    return
                yield encode("delta", {"text": content[offset : offset + chunk_size]})
                await asyncio.sleep(0.035)
            if not await request.is_disconnected():
                await run_in_threadpool(db.commit)
                yield encode("complete", payload)
        except HTTPException as error:
            yield encode("error", {"detail": error.detail})
        finally:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(db.close)

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/analytics/summary")
def analytics_summary(db: Database):
    reports = db.scalars(select(ContextSnapshot.report)).all()
    measured = [report for report in reports if "generation_ms" in report]
    usage = [report["estimated_input_tokens"] for report in reports]
    retrieval_counts = [
        sum(entry["kind"] == "memory" for entry in report["entries"])
        for report in reports
    ]
    by_strategy = {}
    for strategy in STRATEGIES:
        runs = [report for report in reports if report["strategy"] == strategy]
        if runs:
            by_strategy[strategy] = {
                "turns": len(runs),
                "average_utilization": sum(report["utilization"] for report in runs)
                / len(runs),
            }
    return {
        "conversations": db.scalar(select(func.count()).select_from(Conversation)),
        "messages": db.scalar(select(func.count()).select_from(Message)),
        "memories": db.scalar(select(func.count()).select_from(Memory)),
        "shared_memories": db.scalar(
            select(func.count())
            .select_from(Memory)
            .where(Memory.shared_at.is_not(None))
        ),
        "inspected_turns": len(reports),
        "retrieved_memories": sum(retrieval_counts),
        "average_retrieved_memories": (
            sum(retrieval_counts) / len(reports) if reports else None
        ),
        "by_strategy": by_strategy,
        "average_input_tokens": sum(usage) / len(usage) if usage else None,
        "average_generation_ms": (
            sum(report["generation_ms"] for report in measured) / len(measured)
            if measured
            else None
        ),
    }


@router.post("/memory/compare")
def compare_strategies(
    body: ComparisonInput,
    db: Database,
    provider: GenerationProvider,
    embedder: EmbeddingProvider,
):
    if body.strategies[0] == body.strategies[1]:
        raise HTTPException(422, "Choose two different memory strategies.")
    # All context reads use the same database snapshot without writing chat history.
    if db.get_bind().dialect.name == "postgresql":
        db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    else:
        db.connection().exec_driver_sql("BEGIN")
    conversation = find_conversation(db, body.conversation_id)
    provider = configured_provider(conversation, provider)
    results = []
    try:
        for strategy in body.strategies:
            reply, report = assess_strategy(
                db, conversation, body.content, strategy, embedder, provider
            )
            results.append(
                {
                    "reply": reply,
                    "context": {**report, "provider": conversation.provider},
                    "expected_fact_found": (
                        includes_fact(reply, body.expected_fact)
                        if body.expected_fact
                        else None
                    ),
                    "estimated_api_cost": 0
                    if conversation.provider == "mock"
                    else None,
                }
            )
    except BudgetExceeded as error:
        raise HTTPException(422, str(error)) from error
    except ProviderUnavailable as error:
        raise HTTPException(503, str(error)) from error

    return {
        "provider": conversation.provider,
        "simulated": conversation.provider == "mock",
        "embedding_model": embedder.name,
        "results": results,
    }


def evaluation_payload(run: EvaluationRun) -> dict:
    return {
        **run.report,
        "id": run.id,
        "created_at": ensure_utc(run.created_at).isoformat(),
    }


@router.post("/evaluations/run", status_code=201)
def start_evaluation(db: Database):
    report = run_benchmark()
    run = EvaluationRun(
        dataset_version=report["dataset_version"],
        dataset_digest=report["dataset_digest"],
        report=report,
    )
    db.add(run)
    db.commit()
    return evaluation_payload(run)


@router.get("/evaluations/latest")
def latest_evaluation(db: Database):
    run = db.scalar(
        select(EvaluationRun)
        .order_by(EvaluationRun.created_at.desc(), EvaluationRun.id)
        .limit(1)
    )
    return evaluation_payload(run) if run else None


@router.get("/evaluations/{run_id}")
def read_evaluation(run_id: UUID, db: Database):
    run = db.get(EvaluationRun, run_id)
    if run is None:
        raise HTTPException(404, "Evaluation run not found.")
    return evaluation_payload(run)


def create_app(
    url: str | None = None,
    provider: Provider | None = None,
    embedder: Embedder | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.engine = make_engine(url or database_url())
        application.state.provider = (
            provider if provider is not None else MockProvider()
        )
        try:
            model_path = os.getenv("CHATMIND_MINILM_PATH")
            if embedder is not None:
                application.state.embedder = embedder
            elif model_path:
                application.state.embedder = MiniLMEmbedder(
                    model_path,
                    os.environ["CHATMIND_MINILM_REVISION"],
                )
            else:
                application.state.embedder = LexicalEmbedder()
            yield
        finally:
            application.state.engine.dispose()

    application = FastAPI(title="ChatMind API", version="0.6.0", lifespan=lifespan)

    @application.middleware("http")
    async def private_api(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            same_origin = f"{request.url.scheme}://{request.headers.get('host')}"
            if request.method not in {"GET", "HEAD", "OPTIONS"} and origin not in (
                None,
                same_origin,
            ):
                return JSONResponse(
                    {"detail": "Cross-origin writes are disabled."}, status_code=403
                )
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, error: RequestValidationError):
        details = [
            {key: item[key] for key in ("loc", "msg", "type")}
            for item in error.errors()
        ]
        return JSONResponse({"detail": details}, status_code=422)

    application.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"]
    )
    application.include_router(router)
    return application


app = create_app()
