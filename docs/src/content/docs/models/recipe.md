---
title: Training recipe
description: Why we fine-tuned a small open model, the settings that mattered and the ones that did not, how to read the loss, and what conversion to 4 or 6 bits costs.
---

You have rows. Which model do you train, with which settings, and how do you know when to stop?

There are dozens of settings, and most of the ones we tried did nothing for us. This page shows which few mattered, with
the runs that say so. [Choose your settings](/learn/settings/) gives starting values for your own run.

## Decide what would make you train at all

Training costs weeks, and most of them go into data. So decide what would make it worth doing, and decide before you
have results to fall in love with. We wrote our rule down before we measured anything.

- If an open model is fast enough and as good as what we have, ship it as it comes.
- If it is fast enough and worse by a small gap, fine-tune it.
- If every model is too slow, don't start.

The model to beat was Apple's on-device model. On 27 September 2026, Qwen3.5-2B passed 60 of our 68 cases and Apple's
passed 64. It was also much faster, so we fine-tuned.

A small model was only part of that speed. The app sends the same long instructions with every request. MLX, Apple's
open machine learning library, lets the app process them once and keep the result. On an M4 Pro that took a 15-word
cleanup from 1,848 ms to 214 ms with the 2B. Apple's model took 1,838 ms in the same session.

We never planned to train a model from nothing. NVIDIA's own fine-tune of its recogniser used about 7,500 hours of
audio with human transcripts, and we had none.

## Pick the base model on the file you will ship

We compared these bases.

| Model | Parameters | What happened |
|---|---|---|
| Qwen3.5-0.8B | 0.8B | Tried in September as a smaller option |
| Qwen3-1.7B | 1.7B | Tried in September. Needed a fix to convert to MLX |
| Qwen3.5-2B | 2B | The September models and today's 2B |
| Qwen3.5-4B | 4B | Today's 4B |
| Gemma 4 E2B | 2.3B effective | Learned at 8-bit, lost most of it at 4-bit |
| Gemma 4 E4B | 4.5B effective | Did not fit the 12 GB training GPU |

All six are Apache-2.0. In the end, one table made the choice. We stored the same Gemma fine-tune at different sizes and
counted matching answers out of 300.

| Stored as | Gemma 4 E2B | Qwen3.5-2B |
|---|---:|---:|
| 8 bits | 122 | 123 |
| 6 bits | 120 | 118 |
| 5 bits | 109 | |
| 4 bits, adapter merged in | 85 | 122 |
| No fine-tune | 37 | |

A fine-tune is a small change on top of a large model. In Gemma's case the change was about 0.8% of the size of the
weights, and rounding to 4 bits moves each weight by about eight times that. So most of the training was rounded away.
Qwen kept its training at 4 bits, and on 11 October 2026 we chose Qwen3.5-4B.

Look at the 8-bit row again. The two models are level there. If we had stopped at that size, we could have picked the
wrong one.

## The settings we used

Every run trained a LoRA adapter. LoRA freezes the original weights and trains small added matrices, and that is why the
job fits on one GPU. [How fine-tuning works](/learn/how-it-works/) explains it. Our adapter covers the attention,
linear-attention and MLP layers of the language model and leaves the vision part alone. The trainer is
[`train_cuda.py`](https://github.com/hushyhq/hushy/blob/main/scripts/finetune/cuda/train_cuda.py).

| Setting | v5.4 (September 2B) | Round 4 arm D (4B) | Round 5 arm D (today's 2B) | Round 10d (today's 4B) |
|---|---|---|---|---|
| Base | Qwen3.5-2B | Qwen3.5-4B | Qwen3.5-2B | Qwen3.5-4B |
| Precision | bf16 | 4-bit base (QLoRA) | bf16 | bf16 |
| Rank, alpha, dropout | 32, 64, 0.05 | 32, 64, 0.05 | 32, 64, 0.05 | 32, 64, 0 |
| Learning rate | 1e-4 | 1e-4 | 2e-4 | 1e-4 |
| Epochs, at most | 2 | 2 | 2 | 1 |
| Rows per weight update | 2 × 8 = 16 | 1 × 16 = 16 | 1 × 16 = 16 | 2 packs of 10,240 tokens |
| Longest row | 512 tokens | 1,024 tokens | 1,024 tokens | 6,144 tokens |
| Rows that trained | 6,975 | 7,002 | 7,002 | 52,659 |
| GPU | RTX 4070 SUPER, 12 GB | RTX 4070 SUPER, 12 GB | RTX 4070 SUPER, 12 GB | H100, 80 GB, rented |

Every run used early stopping, which ends the run when the validation loss has not improved for three checks, and keeps
the best checkpoint. The trainer skips rows that are longer than the limit. That is why 7,002 of 7,009 rows trained in
the middle columns.

## What moved the score, and what did not

In October we changed one setting at a time on the 2B, with the same 7,009 rows. Each number is exact matches out of 300
at 4 bits. The second seed is the same run with a different random order.

| What we changed | First seed | Second seed | Third seed |
|---|---:|---:|---:|
| Nothing: 2 epochs, learning rate 1e-4, rank 32 | 217 | 220 | |
| Rank 64 | 222 | | |
| 3 epochs asked for | 225 | 226 | |
| 3 epochs and rank 64 | 227 | | |
| 4 epochs asked for | 233 | 215 | |
| 5 epochs asked for | 225 | | |
| **Learning rate 2e-4** | **234** | 229 | 220 |
| Learning rate 3e-4 | 229 | | |
| Learning rate 2e-4 and 3 epochs | 225 | | |

Read across before you trust the first column. Four epochs looked like the best run of the month, and the next seed gave 215.
A learning rate of 2e-4 averaged 227.7 against 218.5, so it became the recipe that ships. Its third seed scored 220, so the 234 we shipped was partly luck.

"More epochs" was not what it seemed. Every run kept a model from its first two epochs, because the validation loss rose
after that. So the extra epochs never reached the model. What did reach it was the learning rate, which falls over all
the steps you ask for. Asking for four epochs kept it higher during the first two. These rows and the learning-rate
rows test nearly the same thing.

The 4B didn't gain. At bf16, two seeds scored 229 and 226 with two epochs asked for, and 223 and 217 with three.

Three things did nothing that we could measure: a higher rank, 335 more rows of patterns the model already handled,
and averaging the weights of several seeds. All of them stayed inside the noise.

## Read the loss, and then do not trust it

Loss measures how surprised the model is by the right answer. Validation loss is the same measure on rows it doesn't
train on, and it tells you when to stop.

| Run | Base | Steps | Minutes | Best validation loss (at step) | What it told us |
|---|---|---:|---:|---|---|
| v5.4 | 2B | 872 | 37.6 | 0.012 (545) | Nothing good. See below |
| Round 4 arm D | 4B, 4-bit base | 763 | 121.7 | 0.109 (436) | The 4B had learned what it could by the middle |
| Round 5 arm D | 2B | 876 | 62.9 | 0.115 (876) | Still falling at the last step, so not overtrained |
| Round 7 | 2B | 996 | 72.1 | 0.118 (744) | Little more to gain |
| Round 9 | 4B | 1,800 | 82.6 | 0.373 (1,200) | The second epoch was memorising |
| Round 10 | 4B | 2,700 | 61 | 0.523 (1,800) | The first epoch was enough |

In round 9 the validation loss rose from step 1,200 while the training loss fell from about 0.24 to 0.11. That gap is what
memorising looks like. Round 10 did the same after its first epoch, so round 10d ran for one.

What loss cannot tell you is whether the model is good. v5.4 had the lowest loss of any run, 0.012, and scored 137 of 300. Most of its rows asked it to copy, and copying is easy to predict. The 2B that ships has a loss about ten times higher, because its job is harder. Each round had different validation rows, so compare loss inside one run only.

Check what is in your validation rows too. In one October round, none of the 255 rows was a rewrite. The loss looked fine
and said nothing about the job.

## Convert, and score every size

The trainer leaves an adapter. Three steps turn it into a file for the Mac.

1. `merge.py` adds the adapter to the original bf16 weights.
2. `convert_mlx.sh` rounds the weights to 4, 5, 6 or 8 bits in MLX format.
3. The evaluator scores that exact file.

The two models needed different sizes. The 2B lost nothing at 4 bits. It scored 228 at bf16, 234 at 4 bits, 226 at 5
and 6 bits, and 227 at 8 bits. Over six checkpoints, 4 bits changed the score by +6, +2, -6, -9, +1 and +2, which is noise.

The 4B did lose something real. This is round 10b, the round before the one that ships.

| Stored as | Public 300 | Disfl-QA, of 500 |
|---|---:|---:|
| bf16 | 225 | 250 |
| 6 bits | 224 | 251 |
| 4 bits | 221 | 221 |

The first test barely moved, and the second lost 29. If we had tested on public 300 alone, we would have shipped the
4-bit file and lost spoken corrections without knowing it. The 4B ships at 6 bits.

The app doesn't load an adapter for cleanup. It runs the merged and converted model. The model registry pins the SHA-256
of every file, so the app runs the files we measured. [Convert and run](/train/convert-and-run/) has the commands.

## The machines

Until 24 October we trained on one PC with a 12 GB RTX 4070 SUPER. A round took one to two hours. The 2B peaked at 7.5 GB
and the 4B, on its 4-bit base, at 9.5 GB. From 25 October we rented one H100 at a time. It trained the 4B in bf16, and it
could also run the 27B teacher. A Mac with an M4 Pro converted every model and ran the app tests.

Round 9 used the H100 badly, at 6,060 tokens per second. Changes to the trainer took round 10 to 15,770. [Make training
faster](/train/speed/) lists each change with its measurement. [Rent a GPU](/train/modal/) has the setup and the costs.

## Reinforcement learning

Reinforcement learning gives the model an input without an answer. The model writes several answers of its own, a reward
scores them, and training favours the better ones. We tried it in November on top of round 10d, because tone has no
single right answer. Ten runs changed the reward in different ways, and none shipped. [Training
history](/models/history/) has their scores. [Reinforcement learning](/train/reinforcement/) has the method, the rewards
and the commands.

## Do this in your own project

1. Write down what result would make you fine-tune, and what result would make you stop. Do it before you measure.
2. Take two or three open base models. Run each through your whole route, with conversion, on a few hundred rows.
3. Start with rank 32, a learning rate of 1e-4 or 2e-4, two epochs and early stopping.
4. Change one setting at a time, and repeat the winner with a second seed.
5. Put every kind of row you care about in the validation file.
6. Stop on the validation loss, and choose between models on the test score.
7. Score the converted file on more than one test before you pick a size.
8. If more rows or more settings stop helping, look at the answers it gets wrong. They tell you which rows to write next.
