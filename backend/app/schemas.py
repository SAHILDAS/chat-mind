"""Validated request bodies and chat response shapes."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def ensure_utc(value: datetime) -> datetime:
    # SQLite stores UTC as a naive timestamp.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class ConversationInput(BaseModel):
    title: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]


class MessageInput(BaseModel):
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12_000)
    ]


class ConversationView(ConversationInput):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: Annotated[datetime, AfterValidator(ensure_utc)]
    updated_at: Annotated[datetime, AfterValidator(ensure_utc)]


class MessageView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    sequence: int
    role: Literal["user", "assistant"]
    content: str
    created_at: Annotated[datetime, AfterValidator(ensure_utc)]


class TurnView(BaseModel):
    provider: Literal["mock", "ollama"] = "mock"
    simulated: bool = True
    user: MessageView
    assistant: MessageView


class MemorySettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    memory_strategy: Literal["none", "window", "summary", "semantic"] = "none"
    window_turns: Annotated[int, Field(ge=1, le=20)] = 3
    context_window: Annotated[int, Field(ge=512, le=32_768)] = 4096
    top_k: Annotated[int, Field(ge=1, le=20)] = 3
    similarity_threshold: Annotated[float, Field(ge=0, le=1)] = 0.25
    shared_memory_enabled: bool = False
    provider: Literal["mock", "ollama"] = "mock"


class MemoryInput(BaseModel):
    conversation_id: UUID
    category: Literal["preference", "fact", "project", "other"] = "other"
    content: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_000)
    ]


class MemoryApproval(BaseModel):
    approved: bool


class MemoryView(MemoryInput):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    shared_at: Annotated[datetime, AfterValidator(ensure_utc)] | None
    embedding_model: str
    created_at: Annotated[datetime, AfterValidator(ensure_utc)]


class ComparisonInput(MessageInput):
    conversation_id: UUID
    strategies: tuple[
        Literal["none", "window", "summary", "semantic"],
        Literal["none", "window", "summary", "semantic"],
    ]
    expected_fact: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
        ]
        | None
    ) = None
