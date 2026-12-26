"""Phone numbers and codes that someone read out digit by digit. The model may group them badly, so code has the last word."""

import re

_DIGITS = {word: str(value) for value, word in enumerate("zero one two three four five six seven eight nine".split())} | {"oh": "0", "o": "0"}
_WORD = re.compile(r"[a-z]+|\d+", re.I)
SHORTEST = 5
_TAKES_BACK = set("no nope sorry wait actually uh um i mean make that scratch oops".split())


def spoken_runs(transcript: str) -> list[str]:
    """Each row of five or more digits said one after another: "four one five ..." gives "415...". A number that the person took
    back ("six five oh five five five, no sorry, six five oh ...") is left out."""
    runs: list[tuple[str, list[str]]] = [("", [])]  # the digits, then the words up to the next digit
    for word in _WORD.findall(transcript.lower()):
        digit = _DIGITS.get(word) or (word if len(word) == 1 and word.isdigit() else None)
        run, after = runs[-1]
        if not digit:
            after.append(word)
        elif after:
            runs.append((digit, []))
        else:
            runs[-1] = (run + digit, after)
    taken_back = [bool(after) and set(after) <= _TAKES_BACK and len(following) >= SHORTEST for (_, after), (following, _) in zip(runs, runs[1:])]
    return [run for (run, _), gone in zip(runs, [*taken_back, False]) if len(run) >= SHORTEST and run.strip("0") and not gone]


def written(run: str) -> str:
    return f"{run[:3]}-{run[3:6]}-{run[6:]}" if len(run) == 10 else run


def with_right_digits(transcript: str, text: str) -> str | None:
    """The text with each such number written plainly, or None when a digit was lost or changed."""
    at = 0
    for run in spoken_runs(transcript):
        found = re.compile(r"(?<!\d)" + r"[^\dA-Za-z\n]{0,3}".join(run) + r"(?!\d)").search(text, at)
        if not found:
            return None
        good = found.group() if re.fullmatch(r"[\d\- ().]+", found.group()) else written(run)
        text = text[: found.start()] + good + text[found.end() :]
        at = found.start() + len(good)
    return text
