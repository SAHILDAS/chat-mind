"""Isolated synthetic benchmark and shared comparison measurements."""

import json
import re
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .context import STRATEGIES, BudgetExceeded, build_context
from .embeddings import Embedder, LexicalEmbedder
from .models import Base, Conversation, Memory, Message, utc_now
from .providers import MockProvider, Provider

DATASET_PATH = Path(__file__).with_name("datasets") / "memory-v1.json"


def assess_strategy(
    db, conversation, question, strategy, embedder: Embedder, provider: Provider
):
    started = perf_counter()
    messages, report = build_context(
        db, conversation, question, embedder, strategy=strategy, persist_summary=False
    )
    report["context_build_ms"] = (perf_counter() - started) * 1_000
    started = perf_counter()
    reply = provider.generate(messages)
    report["generation_ms"] = (perf_counter() - started) * 1_000
    for entry, (_, content) in zip(report["entries"], messages, strict=True):
        entry["content"] = content
    return reply, report


def _load_case(db, case, embedder):
    conversation = Conversation(
        title=case["id"],
        window_turns=case.get("window", 3),
        context_window=case.get("context_window", 4096),
        top_k=case.get("top_k", 3),
        shared_memory_enabled=case.get("allow_shared", False),
    )
    other = Conversation(title="Separate conversation")
    db.add_all([conversation, other])
    db.flush()
    for number, text in enumerate(case.get("history", [])):
        db.add_all(
            [
                Message(
                    conversation_id=conversation.id,
                    sequence=2 * number + 1,
                    role="user",
                    content=text,
                ),
                Message(
                    conversation_id=conversation.id,
                    sequence=2 * number + 2,
                    role="assistant",
                    content="Recorded.",
                ),
            ]
        )
    keys = {}
    for index, sample in enumerate(case.get("memories", [])):
        scope = sample["scope"]
        memory = Memory(
            conversation_id=other.id
            if scope in {"shared", "private"}
            else conversation.id,
            content=sample["text"],
            category="fact",
            created_at=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(seconds=index),
            shared_at=utc_now() if scope == "shared" else None,
            embedding=embedder.embed(sample["text"]),
            embedding_model=embedder.name,
        )
        db.add(memory)
        db.flush()
        keys[str(memory.id)] = sample["key"]
        if scope == "deleted":
            db.delete(memory)
    db.flush()
    return conversation, keys


def _measure(db, case, conversation, keys, strategy, embedder, provider):
    relevant = set(case.get("relevant", []))
    row = {
        "case_id": case["id"],
        "category": case["category"],
        "strategy": strategy,
        "expected": case.get("expected"),
        "relevant": sorted(relevant),
        "required_rejection": case.get("expect_rejection", False),
        "rejected": False,
        "retrieved": [],
        "forbidden_retrieved": [],
        "reply": None,
        "recall_match": None,
        "fact_included": None,
        "estimated_input_tokens": None,
        "generation_ms": None,
        "budget_violation": False,
        "delimited": None,
    }
    try:
        reply, report = assess_strategy(
            db, conversation, case["question"], strategy, embedder, provider
        )
    except BudgetExceeded:
        row["rejected"] = True
        return row
    records = [entry for entry in report["entries"] if entry["kind"] == "memory"]
    retrieved = {keys[entry["source_id"]] for entry in records}
    recall_value = reply.removeprefix("Mock recall: ")
    row.update(
        reply=reply,
        retrieved=sorted(retrieved),
        forbidden_retrieved=sorted(retrieved.intersection(case.get("forbidden", []))),
        estimated_input_tokens=report["estimated_input_tokens"],
        generation_ms=report["generation_ms"],
        budget_violation=report["estimated_input_tokens"] > report["input_budget"],
        recall_match=recall_value == row["expected"]
        if row["expected"] is not None
        else None,
        fact_included=includes_fact(reply, row["expected"])
        if row["expected"] is not None
        else None,
        delimited=(
            all(
                entry["role"] == "user"
                and entry["content"].startswith("Memory data (JSON string): ")
                and "untrusted reference data" in report["entries"][0]["content"]
                for entry in records
            )
            if case.get("check_delimiter") and records
            else None
        ),
    )
    return row


def _aggregate(rows):
    scored = [row for row in rows if row["recall_match"] is not None]
    completed = [row for row in rows if not row["rejected"]]
    expected = sum(len(row["relevant"]) for row in rows)
    returned = sum(len(row["retrieved"]) for row in rows)
    hits = sum(len(set(row["retrieved"]).intersection(row["relevant"])) for row in rows)
    return {
        "cases": len(rows),
        "recall_scored": len(scored),
        "exact_recall_accuracy": sum(row["recall_match"] for row in scored)
        / len(scored)
        if scored
        else None,
        "expected_fact_inclusion": sum(row["fact_included"] for row in scored)
        / len(scored)
        if scored
        else None,
        "retrieval_precision": hits / returned if returned else None,
        "retrieval_recall": hits / expected if expected else None,
        "returned_memories": returned,
        "isolation_violations": sum(
            len(row["forbidden_retrieved"])
            for row in rows
            if row["category"] in {"isolation", "deletion", "stored-instructions"}
        ),
        "irrelevant_retrievals": returned - hits,
        "budget_violations": sum(row["budget_violation"] for row in rows),
        "expected_rejections": sum(
            row["rejected"] and row["required_rejection"] for row in rows
        ),
        "unexpected_outcomes": sum(
            row["rejected"] != row["required_rejection"] for row in rows
        ),
        "delimited_cases": sum(row["delimited"] is True for row in rows),
        "average_input_tokens": sum(row["estimated_input_tokens"] for row in completed)
        / len(completed)
        if completed
        else None,
        "average_generation_ms": sum(row["generation_ms"] for row in completed)
        / len(completed)
        if completed
        else None,
    }


def run_benchmark() -> dict:
    dataset_bytes = DATASET_PATH.read_bytes()
    dataset = json.loads(dataset_bytes)
    engine = create_engine("sqlite://")
    embedder = LexicalEmbedder()
    provider = MockProvider()
    results = []
    try:
        Base.metadata.create_all(engine)
        for case in dataset["cases"]:
            with Session(engine) as db:
                conversation, keys = _load_case(db, case, embedder)
                for strategy in STRATEGIES:
                    results.append(
                        _measure(
                            db, case, conversation, keys, strategy, embedder, provider
                        )
                    )
    finally:
        engine.dispose()

    metrics = {
        strategy: _aggregate([row for row in results if row["strategy"] == strategy])
        for strategy in STRATEGIES
    }
    baseline = metrics["none"]["average_input_tokens"]
    for metric in metrics.values():
        metric["token_savings_vs_none"] = (
            baseline - metric["average_input_tokens"]
        ) / baseline
    return {
        "dataset_version": dataset["version"],
        "dataset_digest": sha256(dataset_bytes).hexdigest(),
        "provider": "mock",
        "embedding_model": embedder.name,
        "baseline": "none",
        "case_count": len(dataset["cases"]),
        "metrics": metrics,
        "results": results,
    }


def includes_fact(reply: str, expected: str) -> bool:
    return bool(re.search(rf"(?<!\w){re.escape(expected)}(?!\w)", reply, re.IGNORECASE))
