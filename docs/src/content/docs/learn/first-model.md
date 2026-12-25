---
title: Train your first model
description: Fine-tune a 0.6B model on your Mac in about three minutes, and watch it go from 8% to 64% on a test it has never seen.
---

You will teach a small language model to tidy up a spoken question. Someone says this:

> What airport in the United States is the um busiest no second busiest?

The trained model writes this:

> What airport in the United States is the second busiest?

Before training, the model gets 40 of 500 test questions right. After about three minutes of training, it gets 318.

## Before you start

You need:

- a Mac with Apple silicon and 8 GB of memory or more. We ran the lesson on an M4 Pro with 24 GB, where training used
  2.4 GB
- about 2 GB of free disk space
- `git` and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python and the packages

You do not need Xcode, an API key or a graphics card.

## 1. Get the code

```bash
git clone https://github.com/hushyhq/hushy.git
cd hushy
PY="$(scripts/finetune/venv.sh)"
```

The last line makes a Python environment in `.build/finetune-venv` and stores the path of its Python in `PY`. If you
open a new terminal window, run that line again.

## 2. Get the data

```bash
"$PY" training/first-model/prepare.py
```

You should see this:

```text
removed 2 training rows whose clean question is also in dev or test
train.jsonl: 2000 rows
valid.jsonl: 997 rows
test.jsonl: 3630 rows

first training row
  spoken: How is income inequality generally viewed by organizations no sorry how is it viewed by workers?
  clean:  How is income inequality generally viewed by workers?
```

The data is [Disfl-QA](https://github.com/google-research-datasets/Disfl-QA) from Google Research, under CC BY 4.0.
People took written questions and added the slips of someone thinking aloud. The messy question is the input, and the
original question is the answer.

There are three files because each has its own job. The model learns from `train.jsonl`. The trainer checks itself on
`valid.jsonl` during the run. You score the result on `test.jsonl`, which training never sees.

## 3. Score the model before you train it

```bash
"$PY" training/first-model/score.py --rows 500
```

The first run downloads Qwen3-0.6B, a 335 MB model. Then the script asks it 500 questions and prints a few answers. We
got this:

```text
40 of 500 match (8%). 102 answers repeat the input. 60 seconds.
```

Read the misses. The model often repeats the question with the slip still in it, or keeps the word the speaker took
back. Asked about "the um busiest no second busiest" airport, it wrote "What airport in the United States is the
busiest?"

This number is your **baseline**. Without it, you could not say that training helped.

## 4. Train

```bash
"$PY" scripts/finetune/train_mlx.py --config training/first-model/config.yaml
```

Every 25 steps the trainer prints a line, and every 100 steps it checks the validation rows:

```text
Trainable parameters: 1.693% (10.093M/596.050M)
Iter 1: Val loss 2.345
Iter 100: Val loss 0.218
Iter 200: Val loss 0.175
Iter 300: Val loss 0.175
Iter 400: Val loss 0.182
Iter 500: Val loss 0.156
Saved final weights to .build/first-model/adapter/adapters.safetensors.
```

The loss says how surprised the model is by the right answer. It fell from 2.345 to 0.218 in the first 100 steps. That
is where most of the learning happened.

You trained 10 million numbers out of 596 million. They are in `adapters.safetensors`, a 40 MB file. The original model
has not changed.

## 5. Score it again

```bash
"$PY" training/first-model/score.py --rows 500 --adapter .build/first-model/adapter
```

We got this:

```text
318 of 500 match (64%). 10 answers repeat the input.
```

These are the same 500 questions as before. The trained model fixed 279 questions that the base model got wrong, and
broke 1 that it had got right. Your numbers will differ a little.

## 6. Try your own sentence

```bash
"$PY" training/first-model/ask.py "What is the capital of Spain no sorry of Portugal?"
```

```text
base model: What is the capital of Spain?
your model: What is the capital of Portugal?
```

The training data holds only questions, so try something else:

```bash
"$PY" training/first-model/ask.py "Send it to Maria on Tuesday no wait Wednesday"
```

```text
base model: What is the date?
your model: Send it to Maria on Wednesday
```

The model learned the skill and not only the questions. Try longer sentences and other kinds of slip, and you will find
where it stops working.

## 7. Read what it still gets wrong

Every answer is in `.build/first-model/answers-tuned.jsonl`. Open it and look at rows where `match` is false. We found
three kinds:

| Kind | Spoken | Your model | Wanted |
|---|---|---|---|
| Right, in other words | What airport in the United States is the um busiest no second busiest? | What airport in the United States is the second busiest? | What is the second busiest airport in the United States? |
| A correction that points back | What do professional athletes seek to lower from breathing oxygen no wait seek to boost not lower? | What do professional athletes seek to lower from breathing oxygen? | What do professional athletes seek to boost from breathing oxygen? |
| An odd row in the data | What is the name of the alphabet that is most commonly used in a problem instance no sorry I meant the problem instance? | What is the name of the alphabet that is most commonly used in a problem instance? | What is the name of the alphabet that is rarely used in a problem instance? |

The first kind is a limit of the score, not of the model. The second is a skill it has not learned, and more rows like
it would help. The third cannot be learned, because the answer is not in the question. Every real data set has all
three. Sorting your misses this way tells you what to do next.

## What you did

You made a baseline, trained on examples, and measured the change on questions the model had never seen. Every run we
did for Hushy was the same loop with more rows, larger models and harder tests.

## If something goes wrong

| You see | Do this |
|---|---|
| `Insufficient Memory` | Close other apps. Then add `--batch-size 2 --iters 1000` to the training command |
| `uv: command not found` | Install uv from the link above, then open a new terminal window |
| `No such file or directory` for a script | Run every command from the `hushy` folder |
| Training is much slower than ours | Older chips have less memory bandwidth. Add `--iters 200` for a shorter run |
| The loss is `nan` | The learning rate is too high. Use the value in `config.yaml` |

## Where to go next

- [How fine-tuning works](/learn/how-it-works/) explains what each step did.
- [Read your results](/learn/read-results/) shows the loss curves and scores of our own runs, and how to tell a real
  gain from a lucky one. When we ran this lesson again with another seed, it scored 329.

:::caution
We use Disfl-QA only to test Hushy's own models. If you train on it, do not compare your score on it with ours.
:::
