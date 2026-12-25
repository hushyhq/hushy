#!/usr/bin/env python3
"""Check that the published files hold settings and numbers and nothing else.

    python3 check_private.py [--never WORD ...]

It works from a list of what is allowed. Every cell must match the pattern of its column, so a path, a host, an
address or a line of training text fails, whatever it says. --never adds words that must not appear anywhere in
this folder, for names that you would not write into a public script.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent.parent
NUMBER, WHOLE = r"-?\d+(\.\d+)?(e-?\d+)?", r"\d+"
SLUG, WORDS = r"[a-z0-9][a-z0-9.\-]*", r"[A-Za-z0-9 .,'()\-]+"
SCORE = r"(\d{1,2}|[12]\d\d|300)?"
PATTERNS = {
    "runs.csv": {
        "run": SLUG, "name": WORDS, "group": WORDS, "date": r"2026-(09|10)-\d\d", "base_model": r"(Qwen3(\.5)?-[\d.]+B( \(cleanup v4\))?|Gemma 4 E2B)",
        "precision": r"bf16|4-bit base", "lora_rank": WHOLE, "lora_alpha": WHOLE, "learning_rate": NUMBER, "epochs_asked": NUMBER, "seed": WHOLE,
        "rows_per_update": WHOLE, "max_row_tokens": WHOLE, "train_set": SLUG, "train_rows": WHOLE, "valid_set": SLUG, "valid_rows": WHOLE,
        "steps_planned": WHOLE, "steps_run": WHOLE, "epochs_run": NUMBER, "minutes": NUMBER, "peak_memory_gb": NUMBER,
        "gpu": r"RTX 4070 SUPER 12 GB|H100 80 GB", "best_valid_loss": NUMBER, "best_step": WHOLE, "best_epoch": NUMBER, "last_valid_loss": NUMBER,
        **{f"public300_{bits}": SCORE for bits in ("4bit", "5bit", "6bit", "8bit", "bf16")}, "config": SLUG, "note": f"({WORDS})?",
    },
    "history.csv": {
        "run": SLUG, "step": WHOLE, "epoch": NUMBER, "train_loss": f"({NUMBER})?", "valid_loss": f"({NUMBER})?",
        "learning_rate": f"({NUMBER})?", "grad_norm": f"({NUMBER})?",
    },
}
LONGEST_CELL = 200


def bad_cells(name: str, path: Path) -> list[str]:
    patterns, problems = PATTERNS[name], []
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(patterns):
            return [f"{name}: the columns are {reader.fieldnames}"]
        for line, row in enumerate(reader, start=2):
            for column, value in row.items():
                if value is None or not re.fullmatch(patterns.get(column, ""), value) or len(value) > LONGEST_CELL:
                    problems.append(f"{name}:{line}: {column} holds {value!r}")
    return problems


def forbidden_words(folder: Path, words: list[str]) -> list[str]:
    files = [p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    return [f"{p.relative_to(folder)} contains {w!r}" for p in files for w in words if w.lower() in p.read_text().lower()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--never", nargs="*", default=[])
    args = parser.parse_args()
    problems = [p for name in PATTERNS for p in bad_cells(name, RUNS / name)] + forbidden_words(RUNS, args.never)
    print("\n".join(problems) or f"clean: every cell of {' and '.join(PATTERNS)} is a setting, a number or a plain label")
    sys.exit(bool(problems))


if __name__ == "__main__":
    main()
