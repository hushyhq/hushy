#!/usr/bin/env python3
"""Train a tiny language model from nothing, and watch it learn to spell.

    "$PY" training/first-model/prepare.py           # gets the text, once
    "$PY" training/from-scratch/tiny_model.py

It reads the clean questions from the first lesson, one character at a time, and learns to predict the next character.
It starts from random numbers, so this is pre-training in miniature. A real model does the same thing with more numbers
and far more text.
"""

import argparse
import json
import time
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten

DATA = Path(".build/first-model/data/raw/train.json")


class Block(nn.Module):
    """One layer. Attention looks back at earlier characters. The small network then works on what it found."""

    def __init__(self, width: int, heads: int):
        super().__init__()
        self.norm1, self.norm2 = nn.LayerNorm(width), nn.LayerNorm(width)
        self.attention = nn.MultiHeadAttention(width, heads)
        self.network = nn.Sequential(nn.Linear(width, 4 * width), nn.GELU(), nn.Linear(4 * width, width))

    def __call__(self, x, mask):
        y = self.norm1(x)
        x = x + self.attention(y, y, y, mask)
        return x + self.network(self.norm2(x))


class TinyModel(nn.Module):
    def __init__(self, vocabulary: int, length: int, width: int = 128, layers: int = 3, heads: int = 4):
        super().__init__()
        self.character = nn.Embedding(vocabulary, width)     # one row of numbers per character
        self.position = nn.Embedding(length, width)          # and one per place in the text
        self.blocks = [Block(width, heads) for _ in range(layers)]
        self.norm = nn.LayerNorm(width)
        self.scores = nn.Linear(width, vocabulary)           # one score for each possible next character

    def __call__(self, ids):
        n = ids.shape[1]
        x = self.character(ids) + self.position(mx.arange(n))
        mask = nn.MultiHeadAttention.create_additive_causal_mask(n)    # no looking ahead
        for block in self.blocks:
            x = block(x, mask)
        return self.scores(self.norm(x))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--steps", type=int, default=2000)
    parser.add_argument("--rate", type=float, default=1e-3)
    args = parser.parse_args()
    mx.random.seed(7)

    text = "\n".join(row["original"] for row in json.loads(DATA.read_text(encoding="utf-8")).values())
    letters = sorted(set(text))
    number = {letter: i for i, letter in enumerate(letters)}
    ids = mx.array([number[letter] for letter in text])
    length, batch = 96, 32

    model = TinyModel(len(letters), length)
    size = sum(value.size for _, value in tree_flatten(model.parameters()))
    print(f"{len(text):,} characters of text, {len(letters)} different ones. The model has {size:,} numbers.")
    print(f"A blind guess has a loss of {mx.log(mx.array(len(letters))).item():.2f}.")

    def loss_of(model, x, y):
        return nn.losses.cross_entropy(model(x), y, reduction="mean")

    def write(count: int = 90) -> str:
        out = [number["W"]]
        for _ in range(count):
            scores = model(mx.array([out[-length:]]))[0, -1]
            out.append(mx.random.categorical(scores / 0.7).item())
        return "".join(letters[i] for i in out).replace("\n", " / ")

    optimiser = optim.AdamW(learning_rate=args.rate)
    step_of = nn.value_and_grad(model, loss_of)
    started = time.time()
    for step in range(args.steps + 1):
        starts = mx.random.randint(0, len(text) - length - 1, (batch, 1))
        window = ids[starts + mx.arange(length + 1)]
        loss, slopes = step_of(model, window[:, :-1], window[:, 1:])     # the target is the same text, one place later
        if step in (0, 100, 500) or (step and step % 1000 == 0):
            print(f"\nstep {step:5d}  loss {loss.item():.2f}  {time.time() - started:3.0f} s\n  {write()}")
        optimiser.update(model, slopes)
        mx.eval(model.parameters(), optimiser.state)


if __name__ == "__main__":
    main()
