"""What goes in and what comes out, with no model in sight."""

import json
import re

# Longer than this, the model starts to lose sentences, and losing words is worse than leaving them rough.
MAX_WORDS = 600
_TAGGED = re.compile(r"<transcript>\s*(.*?)\s*</transcript>", re.S | re.I)


def transcript_in(messages: list[dict]) -> str:
    """The words that were spoken, out of a chat request. Handy puts them between <transcript> tags inside its own prompt.
    An app that sends its instructions as a system message leaves only the words in the last user message."""
    user = [_plain(m.get("content")) for m in messages if m.get("role") == "user"]
    if not user:
        return ""
    tagged = _TAGGED.search(user[-1])
    return (tagged.group(1) if tagged else user[-1]).strip()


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
    """Cleanup shortens a transcript or keeps its length. An answer far longer than the words is not cleanup."""
    return len(text) <= 2 * len(transcript) + 80


def should_clean(transcript: str) -> bool:
    return 0 < len(transcript.split()) <= MAX_WORDS
