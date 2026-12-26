"""Phone numbers and codes that someone read out digit by digit. The model may group them badly, so code has the last word."""

import re

_DIGITS = {word: str(value) for value, word in enumerate("zero one two three four five six seven eight nine".split())} | {"oh": "0", "o": "0"}
_WORD = re.compile(r"[a-z]+|\d+", re.I)
SHORTEST = 5


def spoken_runs(transcript: str) -> list[str]:
    """Each row of five or more digits said one after another: "four one five ..." gives "415..."."""
    runs, run = [], ""
    for word in _WORD.findall(transcript.lower()):
        digit = _DIGITS.get(word) or (word if len(word) == 1 and word.isdigit() else None)
        if digit:
            run += digit
            continue
        runs.append(run)
        run = ""
    return [r for r in [*runs, run] if len(r) >= SHORTEST and r.strip("0")]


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
