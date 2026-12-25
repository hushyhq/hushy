#!/usr/bin/env python3
"""Run a model on the test questions and count the answers that match the clean question.

    python training/first-model/score.py                                   # the base model
    python training/first-model/score.py --adapter .build/first-model/adapter   # your model

The score ignores case, punctuation and repeated spaces. The answers go to a JSON lines file, so
that you can read them.
"""

import argparse
import json
import random
import re
import time
from pathlib import Path

from mlx_lm import generate, load
from mlx_lm.sample_utils import make_sampler

MODEL = "mlx-community/Qwen3-0.6B-4bit"


def plain(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--adapter", help="folder with adapters.safetensors")
    parser.add_argument("--data", type=Path, default=Path(".build/first-model/data/test.jsonl"))
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--show", type=int, default=5)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    lines = args.data.read_text(encoding="utf-8").splitlines()
    rows = [json.loads(line)["messages"] for line in lines]
    rows = random.Random(7).sample(rows, min(args.rows, len(rows)))

    model, tokenizer = load(args.model, adapter_path=args.adapter)
    sampler = make_sampler(temp=0.0)
    results = []
    started = time.time()
    for messages in rows:
        prompt = tokenizer.apply_chat_template(messages[:-1], add_generation_prompt=True, enable_thinking=False)
        answer = generate(model, tokenizer, prompt=prompt, max_tokens=96, sampler=sampler).strip()
        spoken, clean = messages[1]["content"], messages[2]["content"]
        results.append({"spoken": spoken, "clean": clean, "answer": answer,
                        "match": plain(answer) == plain(clean), "unchanged": plain(answer) == plain(spoken)})
    seconds = time.time() - started

    name = "tuned" if args.adapter else "base" if args.model == MODEL else Path(args.model).name
    out = args.out or Path(".build/first-model") / f"answers-{name}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results), encoding="utf-8")

    for r in results[:args.show]:
        print(f"{'match' if r['match'] else 'MISS '} spoken: {r['spoken']}\n      answer: {r['answer']}\n      clean:  {r['clean']}\n")
    matches, unchanged = sum(r["match"] for r in results), sum(r["unchanged"] for r in results)
    print(f"{matches} of {len(results)} match ({100 * matches / len(results):.0f}%). "
          f"{unchanged} answers repeat the input. {seconds:.0f} seconds. Answers: {out}")


if __name__ == "__main__":
    main()
