#!/usr/bin/env python3
"""Turn cleanup passages into prompts for the teacher, and its answers into training pairs.

    python teacher_rows.py ask  PASSAGES.jsonl PROMPTS.jsonl
    python teacher_rows.py join PASSAGES.jsonl ANSWERS.jsonl WRITTEN.jsonl

PASSAGES comes from scripts/retrain_longform.py and has an `id` and a `spoken` text on every line. `ask` gives each
passage the app's own cleanup prompt, the same one that training/chat_rows.py puts in the training rows. `join` adds
the teacher's text as `typed` and keeps every field of the passage, so that scripts/finetune/licence_filter.py and
training/chat_rows.py can read the result. It leaves out an answer that is missing, cut off, or not in the asked
format, and prints how many it left out and why. It cannot tell a wrong answer from a right one. Read a sample.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chat_rows import app_prompt, chat_row  # noqa: E402


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def ask(passages: list[dict]) -> list[dict]:
    prompt = app_prompt()
    rows = []
    for passage in passages:
        system, user, _ = chat_row(prompt, passage["spoken"], "")["messages"]
        rows.append({"id": passage["id"], "system": system["content"], "user": user["content"], "max_tokens": 1024})
    return rows


def join(passages: list[dict], answers: list[dict]) -> tuple[list[dict], Counter]:
    by_id = {answer["id"]: answer for answer in answers}
    kept, left_out = [], Counter()
    for passage in passages:
        typed, reason = typed_text(by_id.get(passage["id"]))
        if reason:
            left_out[reason] += 1
        else:
            kept.append({**passage, "typed": typed})
    return kept, left_out


def typed_text(answer: dict | None) -> tuple[str, str | None]:
    """(text, None), or ("", why the answer cannot be used)."""
    if answer is None or answer["finish"] == "error":
        return "", "no answer"
    if answer["finish"] != "stop":
        return "", "cut off"
    try:
        text = json.loads(answer["text"])["text"]
    except (ValueError, KeyError, TypeError):
        return "", "wrong format"
    return (text, None) if isinstance(text, str) and text.strip() else ("", "wrong format")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name, files in (("ask", ("passages", "prompts")), ("join", ("passages", "answers", "written"))):
        command = commands.add_parser(name)
        for file in files:
            command.add_argument(file, type=Path)
    args = parser.parse_args(argv)
    if args.command == "ask":
        rows = ask(read(args.passages))
        write(args.prompts, rows)
        print(f"{len(rows)} prompts -> {args.prompts}")
        return
    kept, left_out = join(read(args.passages), read(args.answers))
    write(args.written, kept)
    print(f"{len(kept)} pairs -> {args.written}; left out: {dict(left_out) or 'none'}")


if __name__ == "__main__":
    main()
