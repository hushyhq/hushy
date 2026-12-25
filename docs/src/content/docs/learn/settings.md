---
title: Choose your settings
description: The six settings worth your attention, a starting value for each, and what changing them did in our own runs.
---

A training config has dozens of settings. Six of them deserve thought. Leave the rest at their defaults until something
goes wrong.

## Starting values

| Setting | Start with | Change it when |
|---|---|---|
| Base model | The smallest one that nearly does the job with a good prompt | It plateaus while a larger one does not |
| Learning rate | 1e-4 to 2e-4 for LoRA | The loss jumps around (lower it) or barely moves (raise it) |
| Epochs | 2, with early stopping | Validation loss is still falling at the end (add one) or rises early (remove one) |
| Batch size | An effective batch of 8 to 16 | You run out of memory (halve the batch, double the accumulation) |
| LoRA rank | 16 or 32 | Rarely. Try data first |
| Longest row | The length of your 99th percentile row | Rows are being cut or dropped |

## Base model

Size is the first choice, and speed usually makes it for you. We needed an answer in under a second on a Mac, which
left models of about 4 billion weights or fewer. We compared six and chose Qwen3.5-4B, with Qwen3.5-2B for smaller Macs.

Check these before you commit:

- **The licence** allows what you plan to do.
- **It trains on your hardware.** Qwen3.5 has linear-attention layers that need a lot of memory to train on a Mac. When
  we wrote the first lesson, Qwen3.5-0.8B reached 20 GB and stopped at the first step. Qwen3-0.6B, which has ordinary
  attention, needed 2.4 GB.
- **It survives quantisation.** Convert an early checkpoint to the size you will ship and score that file.

## Learning rate and epochs

These two decide how far the model moves from where it started. Too little and it keeps its old habits. Too much and it
memorises.

Two of our models wanted opposite things from the same data. Doubling the learning rate for the 2B, from 1e-4 to 2e-4,
raised it by about 10 points of 300. For the 4B, one extra epoch cost 8 to 12 points. A larger model learns the same
rows faster, so give it less.

[Read your results](/learn/read-results/#the-learning-rate-has-a-range-that-works) has the same recipe at three
learning rates.

## Batch size and accumulation

The batch size is how many rows go through the model at once, and memory limits it. Gradient accumulation adds up
several batches before one update. A batch of 1 with 16 accumulation steps gives the same update as a batch of 16. It
takes longer.

## Rank

Rank 64 did no better than rank 32 for us, and it uses more memory. If the model cannot learn the job at rank 32, look
at the rows.

## Row length

Count the tokens in your rows before you set the limit. The trainers here drop or cut a row that is too long, and a run
with half its data missing still finishes and still shows a falling loss.

## Change one thing at a time

Write the reason for a run before you start it: "I expect X to rise because Y". Then change one setting. When we changed
the data and the learning rate together, we could not tell which one had helped, and we had to run it again.

Keep a journal with one line per run: the date, what changed, the score and what you decided.
[Training history](/models/history/) is ours.

The full settings of the models we ship are in [Training recipe](/models/recipe/). When a run finishes,
[read your results](/learn/read-results/).
