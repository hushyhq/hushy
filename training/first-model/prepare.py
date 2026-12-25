#!/usr/bin/env python3
"""Download Disfl-QA and turn it into the chat rows that the trainer reads.

    python training/first-model/prepare.py [--train-rows 2000]

Disfl-QA (Google Research, CC BY 4.0) holds questions that people rewrote with false starts and
corrections, next to the clean originals. The disfluent question is the input. The clean question is
the target. The dataset's own train, dev and test files stay separate:

    train.json -> train.jsonl   the model learns from these rows
    dev.json   -> valid.jsonl   the trainer checks its loss on these rows during the run
    test.json  -> test.jsonl    score.py uses these rows, and nothing else does
"""

import argparse
import json
import random
import urllib.request
from pathlib import Path

SOURCE = "https://raw.githubusercontent.com/google-research-datasets/Disfl-QA/main"
SYSTEM = (
    "Rewrite the spoken question as the speaker meant it. Remove false starts, fillers and anything "
    "the speaker corrected. Keep every other word. Reply with the question only."
)


def download(name: str, folder: Path) -> dict:
    path = folder / name
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        print(f"downloading {name}")
        with urllib.request.urlopen(f"{SOURCE}/{name}", timeout=60) as response:
            path.write_bytes(response.read())
    return json.loads(path.read_text(encoding="utf-8"))


def pairs(data: dict) -> list[tuple[str, str]]:
    """(spoken, clean) for every entry. An entry with an empty side is left out."""
    def tidy(text: str) -> str:
        return " ".join(text.replace('\\"', '"').split())  # some questions carry a stray backslash

    found = ((tidy(row["disfluent"]), tidy(row["original"])) for row in data.values())
    return [(spoken, clean) for spoken, clean in found if spoken and clean and spoken != "#VALUE!"]


def chat_row(spoken: str, clean: str) -> dict:
    return {"messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": spoken},
                         {"role": "assistant", "content": clean}]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=Path(".build/first-model/data"))
    parser.add_argument("--train-rows", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    splits = {name: pairs(download(f"{name}.json", args.out / "raw")) for name in ("train", "dev", "test")}
    held_out = {clean.lower() for name in ("dev", "test") for _, clean in splits[name]}
    train = [pair for pair in splits["train"] if pair[1].lower() not in held_out]
    print(f"removed {len(splits['train']) - len(train)} training rows whose clean question is also in dev or test")
    random.Random(args.seed).shuffle(train)

    files = {"train.jsonl": train[:args.train_rows], "valid.jsonl": splits["dev"], "test.jsonl": splits["test"]}
    for name, rows in files.items():
        text = "".join(json.dumps(chat_row(*row), ensure_ascii=False) + "\n" for row in rows)
        (args.out / name).write_text(text, encoding="utf-8")
        print(f"{name}: {len(rows)} rows")
    print(f"\nfirst training row\n  spoken: {train[0][0]}\n  clean:  {train[0][1]}")


if __name__ == "__main__":
    main()
