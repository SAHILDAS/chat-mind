"""Vary a turn-based window and inspect recall and estimated tokens."""

from common import QUESTION, SYSTEM, estimate_tokens, mock_reply, sample_turns


def main():
    turns = sample_turns()
    results = []
    for window in (0, 2, 5, 10):
        selected = turns[-window:] if window else []
        history = [message for turn in selected for message in turn]
        request = [("system", SYSTEM), *history, ("user", QUESTION)]
        answer = mock_reply(request)
        results.append(answer)
        print(f"{window:2} turns | {estimate_tokens(request):3} estimated tokens | {answer}")
    assert results == ["Unknown", "Unknown", "Unknown", "Python"]


if __name__ == "__main__":
    main()
