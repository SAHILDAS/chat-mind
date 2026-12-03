"""Check the packaged app on an isolated Compose stack before and after a restart."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


def smoke(base_url: str, state: Path, verify: bool) -> None:
    def call(path: str, method: str = "GET", body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        request = Request(base_url + path, data=data, headers=headers, method=method)
        with urlopen(request, timeout=30) as response:
            return response.read().decode()

    assert "<title>ChatMind" in call("/")
    assert json.loads(call("/api/v1/health")) == {"status": "ok"}

    base = "/api/v1/conversations"
    if verify:
        saved = json.loads(state.read_text())
        path = f"{base}/{saved['conversation_id']}"
        messages = json.loads(call(f"{path}/messages"))
        assert messages[-1]["id"] == saved["assistant_id"]
        report = json.loads(call(f"/api/v1/context/{saved['assistant_id']}"))
        assert report["strategy"] == "semantic"
        assert report["retrieval_backend"] == "pgvector"
        assert any(entry["kind"] == "memory" for entry in report["entries"])
        assert json.loads(call("/api/v1/evaluations/latest"))["id"] == saved["run_id"]
        call(path, "DELETE")
        print(
            "Packaged app preserved chat, context, and benchmark after backend restart."
        )
        return

    conversation = json.loads(
        call(base, "POST", {"title": "Compose integration fixture"})
    )
    path = f"{base}/{conversation['id']}"
    call(f"{path}/settings", "PUT", {"memory_strategy": "semantic"})
    call(
        "/api/v1/memories",
        "POST",
        {
            "conversation_id": conversation["id"],
            "category": "preference",
            "content": "My preferred programming language is Python.",
        },
    )
    question = "What is my preferred programming language?"
    raw_stream = call(f"{path}/messages/stream", "POST", {"content": question})
    frames = raw_stream.strip().split("\n\n")
    assert frames[0].startswith("event: delta\n")
    assert frames[-1].startswith("event: complete\n")
    turn = json.loads(frames[-1].split("\ndata: ", maxsplit=1)[1])
    assert turn["assistant"]["content"] == "Mock recall: Python"
    result = json.loads(
        call(
            "/api/v1/memory/compare",
            "POST",
            {
                "conversation_id": conversation["id"],
                "content": question,
                "strategies": ["none", "semantic"],
                "expected_fact": "Python",
            },
        )
    )
    assert [item["expected_fact_found"] for item in result["results"]] == [False, True]
    run = json.loads(call("/api/v1/evaluations/run", "POST"))
    assert run["case_count"] == 24
    state.write_text(
        json.dumps(
            {
                "conversation_id": conversation["id"],
                "assistant_id": turn["assistant"]["id"],
                "run_id": run["id"],
            }
        )
    )
    print(
        "Packaged app passed health, memory retrieval, streaming, comparison, and benchmark."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    smoke(args.url.rstrip("/"), args.state, args.verify)
