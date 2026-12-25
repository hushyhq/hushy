#!/usr/bin/env python3
"""Give your model a sentence of your own.

    python training/first-model/ask.py "What is the capital of Spain no sorry of Portugal?"

It prints the base model's answer and then your model's answer.
"""

import argparse

from mlx_lm import generate, load
from mlx_lm.sample_utils import make_sampler
from prepare import SYSTEM
from score import MODEL


def answer(text: str, model_name: str, adapter: str | None) -> str:
    model, tokenizer = load(model_name, adapter_path=adapter)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]
    prompt = tokenizer.apply_chat_template(messages, add_generation_prompt=True, enable_thinking=False)
    return generate(model, tokenizer, prompt=prompt, max_tokens=96, sampler=make_sampler(temp=0.0)).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("text")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--adapter", default=".build/first-model/adapter")
    args = parser.parse_args()
    print(f"base model: {answer(args.text, args.model, None)}")
    print(f"your model: {answer(args.text, args.model, args.adapter)}")


if __name__ == "__main__":
    main()
