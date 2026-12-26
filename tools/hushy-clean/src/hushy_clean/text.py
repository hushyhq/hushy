"""What goes in and what comes out, with no model in sight."""

import json
import re

# Longer than this, the model starts to lose sentences, and losing words is worse than leaving them rough.
# The second limit is for words that are not words, such as one long string.
MAX_WORDS = 600
MAX_CHARACTERS = 6000
_OPEN, _CLOSE = "<transcript>", "</transcript>"


def transcript_in(messages: list[dict]) -> str:
    """The words that were spoken, out of a chat request. Handy puts them between <transcript> tags inside its own prompt.
    An app that sends its instructions as a system message leaves only the words in the last user message."""
    user = [_plain(m.get("content")) for m in messages if m.get("role") == "user"]
    if not user:
        return ""
    return _between_tags(user[-1]).strip()


def _between_tags(words: str) -> str:
    """What stands between the first pair of tags, in any case, or all of it. Two plain searches, so that no text is slow."""
    start = _find(words, _OPEN, 0)
    end = _find(words, _CLOSE, start + len(_OPEN)) if start >= 0 else -1
    return words[start + len(_OPEN) : end] if end >= 0 else words


def _find(words: str, tag: str, start: int) -> int:
    at = words.find("<", start)
    while at >= 0:
        if words[at : at + len(tag)].lower() == tag:
            return at
        at = words.find("<", at + 1)
    return -1


def _plain(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")
    return ""


def answer_in(raw: str) -> str | None:
    """The message out of the model's {"text": "..."} answer, or None when the answer is broken or cut short."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(raw[start : end + 1], strict=False)
    except ValueError:
        return None
    text = value.get("text") if isinstance(value, dict) else None
    return text.strip() or None if isinstance(text, str) else None


def is_believable(transcript: str, text: str) -> bool:
    """Cleanup shortens a transcript or keeps its length, and keeps some of its words. A number may have replaced them all."""
    kept = _words(text) & _words(transcript) or any(c.isdigit() for c in text)
    return bool(kept) and len(text) <= 2 * len(transcript) + 80


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def should_clean(transcript: str) -> bool:
    return len(transcript) <= MAX_CHARACTERS and 0 < len(transcript.split()) <= MAX_WORDS
