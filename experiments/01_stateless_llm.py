"""Compare independent requests with and without replayed history."""

from common import PREFERENCE, QUESTION, SYSTEM, mock_reply


def main():
    system = [("system", SYSTEM)]
    first = [("user", PREFERENCE)]
    question = [("user", QUESTION)]
    first_reply = mock_reply(system + first)
    print(f"First independent request: {first_reply}")
    without_history = mock_reply(system + question)
    with_history = mock_reply(system + first + [("assistant", first_reply)] + question)
    print(f"Second request without replay: {without_history}")
    print(f"Second request with replay: {with_history}")
    assert (without_history, with_history) == ("Unknown", "Python")


if __name__ == "__main__":
    main()
