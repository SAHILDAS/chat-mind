from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient as FastAPITestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models import Message

TestClient = partial(FastAPITestClient, base_url="http://127.0.0.1")

CONVERSATIONS = "/api/v1/conversations"


@pytest.fixture
def database(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    command.check(config)
    return url


def create_conversation(client, title):
    response = client.post(CONVERSATIONS, json={"title": title})
    assert response.status_code == 201
    return f"{CONVERSATIONS}/{response.json()['id']}"


def test_chat_survives_application_restart(database):
    with TestClient(create_app(database)) as client:
        assert client.get("/api/v1/health").json() == {"status": "ok"}
        assert client.get("/api/v1/providers").json()[0]["simulated"] is True
        path = create_conversation(client, "Python session")
        other = create_conversation(client, "Other session")
        for text in ("Hello", "Second turn"):
            response = client.post(f"{path}/messages", json={"content": text})
            assert response.status_code == 201
            assert response.json()["assistant"]["content"] == f"Mock reply: {text}"
            assert response.json()["simulated"] is True

    with TestClient(create_app(database)) as client:
        assert client.get(path).json()["title"] == "Python session"
        assert client.get(f"{other}/messages").json() == []
        messages = client.get(f"{path}/messages").json()
        assert [message["sequence"] for message in messages] == [1, 2, 3, 4]
        assert [message["role"] for message in messages] == ["user", "assistant"] * 2
        assert messages[0]["created_at"].endswith("Z")
        assert client.get(f"{path}/messages?limit=1&offset=2").json() == messages[2:3]


def test_conversation_crud_and_validation(database):
    application = create_app(database)
    with TestClient(application) as client:
        assert client.post(CONVERSATIONS, json={"title": "  "}).status_code == 422
        path = create_conversation(client, "Original")
        response = client.patch(path, json={"title": "Renamed"})
        assert response.json()["title"] == "Renamed"
        assert len(client.get(CONVERSATIONS, params={"search": "named"}).json()) == 1
        assert client.get(CONVERSATIONS, params={"search": "%"}).json() == []
        assert client.post(f"{path}/messages", json={"content": " "}).status_code == 422
        assert (
            client.post(f"{path}/messages", json={"content": "hello"}).status_code
            == 201
        )
        assert client.delete(path).status_code == 204
        assert client.get(path).status_code == 404
        assert (
            client.post(f"{path}/messages", json={"content": "hello"}).status_code
            == 404
        )
        with Session(application.state.engine) as db:
            assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_failed_generation_leaves_no_partial_turn(database):
    class FailingProvider:
        def generate(self, messages):
            raise RuntimeError("Provider unavailable")

    with TestClient(
        create_app(database, FailingProvider()), raise_server_exceptions=False
    ) as client:
        path = create_conversation(client, "Failure test")
        updated_at = client.get(path).json()["updated_at"]
        assert (
            client.post(f"{path}/messages", json={"content": "hello"}).status_code
            == 500
        )
        assert client.get(f"{path}/messages").json() == []
        assert client.get(path).json()["updated_at"] == updated_at


def test_concurrent_turns_keep_adjacent_sequences(database):
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Concurrent chat")

        def send(value):
            return client.post(f"{path}/messages", json={"content": str(value)})

        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(send, range(4)))
        assert all(response.status_code == 201 for response in responses)
        messages = client.get(f"{path}/messages").json()
        assert [message["sequence"] for message in messages] == list(range(1, 9))
        for user, assistant in zip(messages[::2], messages[1::2]):
            assert assistant["content"] == f"Mock reply: {user['content']}"


def send(client, path, text):
    response = client.post(f"{path}/messages", json={"content": text})
    assert response.status_code == 201, response.text
    return response.json()["assistant"]


def context(client, assistant):
    response = client.get(f"/api/v1/context/{assistant['id']}")
    assert response.status_code == 200, response.text
    return response.json()


def settings(client, path, **values):
    response = client.put(f"{path}/settings", json=values)
    assert response.status_code == 200, response.text


PREFERENCE = "My preferred programming language is Python."
QUESTION = "What is my preferred programming language?"


def test_no_memory_window_and_summary(database):
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Strategy demo")
        send(client, path, PREFERENCE)
        reply = send(client, path, QUESTION)
        assert reply["content"] == "Mock recall: Unknown"
        assert [entry["kind"] for entry in context(client, reply)["entries"]] == [
            "system",
            "current",
        ]

        settings(client, path, memory_strategy="window", window_turns=2)
        reply = send(client, path, QUESTION)
        assert reply["content"] == "Mock recall: Python"
        roles = [
            entry["role"]
            for entry in context(client, reply)["entries"]
            if entry["kind"] == "history"
        ]
        assert roles == ["user", "assistant"] * 2

        settings(client, path, memory_strategy="summary", window_turns=1)
        reply = send(client, path, QUESTION)
        assert reply["content"] == "Mock recall: Python"
        report = context(client, reply)
        assert [entry["kind"] for entry in report["entries"]] == [
            "system",
            "history",
            "history",
            "summary",
            "current",
        ]


def test_saved_memory_requires_two_scope_permissions_and_deletes(database):
    with TestClient(create_app(database)) as client:
        origin = create_conversation(client, "Origin")
        receiver = create_conversation(client, "Receiver")
        result = client.post(
            "/api/v1/memories",
            json={
                "conversation_id": origin.rsplit("/", 1)[-1],
                "content": PREFERENCE,
                "category": "preference",
            },
        )
        assert result.status_code == 201, result.text
        saved = result.json()
        memory_path = f"/api/v1/memories/{saved['id']}"
        assert saved["embedding_model"] == "hashed-words-v1"
        settings(client, origin, memory_strategy="semantic")
        assert send(client, origin, QUESTION)["content"] == "Mock recall: Python"
        settings(
            client, receiver, memory_strategy="semantic", shared_memory_enabled=True
        )
        assert send(client, receiver, QUESTION)["content"] == "Mock recall: Unknown"
        assert (
            client.put(memory_path + "/sharing", json={"approved": True}).status_code
            == 200
        )
        settings(client, receiver, memory_strategy="semantic")
        assert send(client, receiver, QUESTION)["content"] == "Mock recall: Unknown"
        settings(
            client, receiver, memory_strategy="semantic", shared_memory_enabled=True
        )
        reply = send(client, receiver, QUESTION)
        assert reply["content"] == "Mock recall: Python"
        report = context(client, reply)
        assert report["entries"][1]["source_id"] == saved["id"]
        assert report["entries"][1]["score"] >= 0.25
        assert (
            client.put(memory_path + "/sharing", json={"approved": False}).status_code
            == 200
        )
        assert send(client, receiver, QUESTION)["content"] == "Mock recall: Unknown"
        assert client.delete(memory_path).status_code == 204
        assert client.get(f"/api/v1/context/{reply['id']}").status_code == 410
        assert send(client, origin, QUESTION)["content"] == "Mock recall: Unknown"


def test_budget_trims_complete_turns_and_rejects_oversize_question(database):
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Budget")
        send(client, path, "word " * 120)
        settings(client, path, memory_strategy="window", context_window=512)
        response = client.post(f"{path}/messages", json={"content": "word " * 120})
        assert response.status_code == 422
        reply = send(client, path, "Short question")
        report = context(client, reply)
        assert report["estimated_input_tokens"] <= report["input_budget"]
        assert [entry["reason"] for entry in report["excluded"]] == ["budget"] * 2
        assert [entry["kind"] for entry in report["entries"]] == ["system", "current"]
        assert len(client.get(f"{path}/messages").json()) == 4


def test_embedding_error_falls_back_with_inspector_warning(database):
    class UnavailableEmbedder:
        name = "unavailable"

        def embed(self, text):
            raise RuntimeError("Encoder failed")

    with TestClient(create_app(database, embedder=UnavailableEmbedder())) as client:
        path = create_conversation(client, "Fallback")
        send(client, path, PREFERENCE)
        settings(client, path, memory_strategy="semantic")
        reply = send(client, path, QUESTION)
        assert reply["content"] == "Mock recall: Python"
        assert context(client, reply)["warnings"]


def test_ollama_receives_inspected_context(database, monkeypatch):
    import io
    import json

    from app import providers

    monkeypatch.setenv("CHATMIND_OLLAMA_MODEL", "local-fixture")
    monkeypatch.setenv("CHATMIND_OLLAMA_URL", "http://127.0.0.1:11434")
    captured = {}

    def stub_open(request, timeout):
        assert request.full_url == "http://127.0.0.1:11434/api/chat"
        assert timeout == 20
        captured.update(json.loads(request.data))
        return io.BytesIO(b'{"message": {"content": "Fixture reply"}}')

    monkeypatch.setattr(providers, "urlopen", stub_open)
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Local provider")
        settings(client, path, provider="ollama")
        response = client.post(f"{path}/messages", json={"content": "Hello"})
        assert response.status_code == 201, response.text
        turn = response.json()
        assert turn["provider"] == "ollama" and turn["simulated"] is False
        assert turn["assistant"]["content"] == "Fixture reply"
        report = context(client, turn["assistant"])
        assert captured["messages"] == [
            {"role": item["role"], "content": item["content"]}
            for item in report["entries"]
        ]
        assert captured["model"] == "local-fixture"
        assert captured["options"]["num_ctx"] == report["context_window"]
        assert captured["options"]["num_predict"] == report["reserved_output_tokens"]


def test_mock_stream_and_regenerate(database):
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Streaming chat")
        response = client.post(
            f"{path}/messages/stream", json={"content": "Hello stream"}
        )
        assert response.headers["content-type"].startswith("text/event-stream")
        assert "event: delta" in response.text
        assert "event: complete" in response.text

        history = client.get(f"{path}/messages").json()
        assert [message["content"] for message in history] == [
            "Hello stream",
            "Mock reply: Hello stream",
        ]
        assistant = history[-1]
        response = client.post(f"{path}/messages/{assistant['id']}/regenerate")
        assert response.status_code == 200
        new_assistant = response.json()["assistant"]
        assert new_assistant["id"] != assistant["id"]
        assert client.get(f"{path}/messages").json()[1] == new_assistant
        assert client.get(f"/api/v1/context/{assistant['id']}").status_code == 404
        assert client.get("/api/v1/analytics/summary").json()["inspected_turns"] == 1


def test_comparison_shares_inputs_without_changing_chat(database):
    from sqlalchemy import func, select

    from app.models import ConversationSummary

    application = create_app(database)
    with TestClient(application) as client:
        path = create_conversation(client, "Compare memory")
        send(client, path, PREFERENCE)
        send(client, path, "Intervening turn.")
        settings(client, path, memory_strategy="window", window_turns=1)
        before = client.get(f"{path}/messages").json()
        body = {
            "conversation_id": path.split("/")[-1],
            "content": QUESTION,
            "strategies": ["none", "summary"],
            "expected_fact": "Python",
        }
        response = client.post("/api/v1/memory/compare", json=body)
        assert response.status_code == 200, response.text
        assert response.json()["simulated"] is True
        left, right = response.json()["results"]
        assert left["context"]["strategy"] == "none"
        assert right["context"]["strategy"] == "summary"
        assert left["expected_fact_found"] is False
        assert right["expected_fact_found"] is True
        assert left["context"]["entries"][-1] == right["context"]["entries"][-1]
        assert left["context"]["input_budget"] == right["context"]["input_budget"]
        assert client.get(f"{path}/messages").json() == before
        assert client.get(f"{path}/settings").json()["memory_strategy"] == "window"
        with Session(application.state.engine) as db:
            assert db.scalar(select(func.count()).select_from(ConversationSummary)) == 0
        body["strategies"] = ["none", "none"]
        assert client.post("/api/v1/memory/compare", json=body).status_code == 422


def test_evaluation_persists_results_without_seeding_workspace(database):
    with TestClient(create_app(database)) as client:
        assert client.get("/api/v1/evaluations/latest").json() is None
        response = client.post("/api/v1/evaluations/run")
        assert response.status_code == 201, response.text
        result = response.json()
        assert result["case_count"] == 24
        assert len(result["results"]) == 96
        assert result["metrics"]["semantic"]["retrieval_precision"] == 1
        assert result["metrics"]["semantic"]["retrieval_recall"] == pytest.approx(
            9 / 11
        )
        for metric in result["metrics"].values():
            assert metric["budget_violations"] == 0
            assert metric["isolation_violations"] == 0
            assert metric["expected_rejections"] == 1
        assert client.get("/api/v1/conversations").json() == []
        assert client.get("/api/v1/memories").json() == []
    with TestClient(create_app(database)) as client:
        assert client.get(f"/api/v1/evaluations/{result['id']}").json() == result
        assert client.get("/api/v1/evaluations/latest").json() == result


def test_non_utc_timestamps_are_normalized_for_api_output():
    from datetime import UTC, datetime, timedelta, timezone

    from app.schemas import ensure_utc

    value = datetime(
        2026, 12, 3, 15, 30, tzinfo=timezone(timedelta(hours=5, minutes=30))
    )
    actual = ensure_utc(value)
    assert actual.isoformat() == "2026-12-03T10:00:00+00:00"
    assert actual.tzinfo is UTC


def test_local_api_rejects_foreign_hosts_and_cross_origin_writes(database):
    with TestClient(create_app(database)) as client:
        assert (
            client.get(
                "/api/v1/health", headers={"Host": "external.invalid"}
            ).status_code
            == 400
        )
        blocked = client.post(
            "/api/v1/evaluations/run", headers={"Origin": "https://external.invalid"}
        )
        assert blocked.status_code == 403
        assert client.get("/api/v1/evaluations/latest").json() is None
        allowed = client.post(
            CONVERSATIONS,
            json={"title": "Local"},
            headers={"Origin": "http://127.0.0.1"},
        )
        assert allowed.status_code == 201
        assert allowed.headers["Cache-Control"] == "no-store"


def test_validation_does_not_echo_rejected_message_content(database):
    with TestClient(create_app(database)) as client:
        path = create_conversation(client, "Validation privacy")
        secret = "private-marker"
        invalid = client.post(f"{path}/messages", json={"content": secret * 12000})
        assert invalid.status_code == 422
        assert secret not in invalid.text
        assert client.get(f"{path}/messages").json() == []
