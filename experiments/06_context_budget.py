"""Fit optional context around the required instructions and question."""

from common import QUESTION, SYSTEM, estimate_tokens, sample_turns


def build_context(system, question, turns, summary, memories, window, reserve, margin):
    budget = window - reserve - margin
    required = [("system", system), ("user", question)]
    if estimate_tokens(required) > budget:
        raise ValueError("System instructions and question exceed the input budget.")

    selected = []
    seen = {" ".join(content.split()).casefold() for _, content in required}
    candidates = [
        *((f"turn {index}", turn) for index, turn in reversed(list(enumerate(turns, 1)))),
        ("summary", [("user", f"Summary: {summary}")]),
        *((f"memory {index}", [("user", f"Memory: {memory}")])
          for index, memory in enumerate(memories, 1)),
    ]
    exclusions = {}
    for label, messages in candidates:
        # Keep complete turns and deduplicate optional records as whole units.
        content = " ".join(" ".join(text.split()).casefold() for _, text in messages)
        if content in seen:
            exclusions[label] = "duplicate"
        elif estimate_tokens(required + selected + messages) > budget:
            exclusions[label] = "budget"
        else:
            seen.add(content)
            if label.startswith("turn "):
                selected[0:0] = messages
            else:
                selected.extend(messages)
    return [required[0], *selected, required[-1]], budget, exclusions


def main():
    settings = {
        "system": SYSTEM, "question": QUESTION, "turns": sample_turns()[:2],
        "summary": "detail " * 200, "window": 84, "reserve": 10, "margin": 4,
        "memories": ["Prefers PostgreSQL.", "Prefers PostgreSQL.", "detail " * 200],
    }
    request, budget, exclusions = build_context(**settings)
    print(f"Estimated input: {estimate_tokens(request)} / {budget}")
    print(f"Excluded: {exclusions}")
    assert estimate_tokens(request) <= budget
    assert request[1:5] == [message for turn in settings["turns"] for message in turn]
    assert exclusions == {"summary": "budget", "memory 2": "duplicate", "memory 3": "budget"}

    for label, override in (
        ("Oversized question", {"question": "word " * 100}),
        ("Insufficient budget", {"window": 10}),
    ):
        try:
            build_context(**(settings | override))
        except ValueError as error:
            print(f"{label}: {error}")
        else:
            raise AssertionError(f"{label} should have failed")


if __name__ == "__main__":
    main()
