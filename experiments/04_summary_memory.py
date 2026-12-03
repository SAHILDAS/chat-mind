"""Compare facts in a synthetic transcript with an extractive summary."""

from common import PREFERENCE, estimate_tokens, sample_turns


def main():
    turns = sample_turns()
    turns[1][0] = ("user", "The demo is scheduled for Friday at 10 AM.")
    turns[-1][0] = ("user", "Use a dark theme for the demo.")
    transcript = [message for turn in turns for message in turn]
    # A deliberately limited stand-in for a summarizer.
    summary = " ".join(
        content for role, content in transcript
        if role == "user" and content.startswith(("My preferred", "Use a"))
    )
    original_tokens = estimate_tokens(transcript)
    summary_tokens = estimate_tokens([("user", summary)])
    print(f"{len(transcript)} messages | {original_tokens} → {summary_tokens} estimated tokens")
    print(f"Estimated reduction: {1 - summary_tokens / original_tokens:.1%}")
    print(f"Retained: {summary}")
    print(f"Lost: {turns[1][0][1]}")
    assert PREFERENCE in summary and "dark theme" in summary
    assert "Friday" not in summary and summary_tokens < original_tokens


if __name__ == "__main__":
    main()
