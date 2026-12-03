"""Observe how a full conversation buffer grows."""

from common import QUESTION, SYSTEM, estimate_tokens, mock_reply, sample_turns


def main():
    messages = [("system", SYSTEM)]
    estimates = []
    for index, turn in enumerate(sample_turns(), start=1):
        messages.extend(turn)
        request = messages + [("user", QUESTION)]
        estimates.append(estimate_tokens(request))
        print(f"{index:2} turns | {estimates[-1]:3} estimated tokens | {mock_reply(request)}")
    assert all(first < second for first, second in zip(estimates, estimates[1:]))
    assert mock_reply(request) == "Python"


if __name__ == "__main__":
    main()
