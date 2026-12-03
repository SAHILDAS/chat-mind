"""Local model adapters for synchronous chat generation."""

import json
import os
import re
from dataclasses import dataclass
from threading import BoundedSemaphore
from typing import Protocol
from urllib.error import URLError
from urllib.request import Request, urlopen

from .context import OUTPUT_RESERVE

PREFERENCE = re.compile(
    r"(?:my|the user(?:'s)?) preferred programming language is (\w+)", re.I
)

OLLAMA_SLOTS = BoundedSemaphore(1)


class Provider(Protocol):
    def generate(self, messages: list[tuple[str, str]]) -> str: ...


class MockProvider:
    def generate(self, messages: list[tuple[str, str]]) -> str:
        _, current_message = messages[-1]
        if (
            "preferred programming language" in current_message.casefold()
            and "?" in current_message
        ):
            for role, content in reversed(messages[:-1]):
                if role == "user" and (match := PREFERENCE.search(content)):
                    return f"Mock recall: {match.group(1)}"
            return "Mock recall: Unknown"
        return f"Mock reply: {current_message}"


class ProviderUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class OllamaProvider:
    model: str
    context_window: int

    def generate(self, messages: list[tuple[str, str]]) -> str:
        base_url = os.getenv("CHATMIND_OLLAMA_URL", "http://127.0.0.1:11434").rstrip(
            "/"
        )
        payload = {
            "model": self.model,
            "stream": False,
            "think": False,
            "messages": [
                {"role": role, "content": content} for role, content in messages
            ],
            "options": {"num_ctx": self.context_window, "num_predict": OUTPUT_RESERVE},
        }
        request = Request(
            f"{base_url}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        if not OLLAMA_SLOTS.acquire(blocking=False):
            raise ProviderUnavailable(
                "Ollama is busy. Try again when the current reply finishes."
            )
        try:
            with urlopen(request, timeout=20) as response:
                reply = json.load(response)["message"]["content"]
                if not isinstance(reply, str) or not reply.strip():
                    raise ValueError("Empty provider response.")
                return reply
        except (URLError, TimeoutError, ValueError, KeyError, TypeError) as error:
            raise ProviderUnavailable("Ollama could not generate a reply.") from error
        finally:
            OLLAMA_SLOTS.release()
