"""Deterministic fixtures for exploring what a request can recall."""

import re

PREFERENCE = "My preferred programming language is Python."
QUESTION = "What is my preferred programming language?"
SYSTEM = "Answer using the supplied information. Say when the answer is unknown."
FACT_PATTERN = re.compile(r"^My preferred programming language is (.+)\.$")


def mock_reply(messages):
    """Simulate recall from supplied user messages using a fixed rule."""
    for role, content in reversed(messages):
        if role == "user" and (match := FACT_PATTERN.fullmatch(content)):
            return match.group(1)
    return "Unknown"


def estimate_tokens(messages):
    """Count whitespace-separated words plus illustrative framing overhead."""
    return 2 + sum(3 + len(content.split()) for _, content in messages)


def sample_turns():
    return [[("user", PREFERENCE), ("assistant", "Preference recorded.")]] + [
        [("user", f"Project update {number} is ready."), ("assistant", "Received.")]
        for number in range(1, 10)
    ]
