---
title: How we made training faster
description: Our first H100 run took 41.6 seconds a step, ten times slower than a home GPU. Seven causes, what each one cost, what did not help, and which settings to copy.
---

Our first run on a rented H100 averaged 41.6 seconds a step. That was a short test of 20 steps, and the first ones
included compile time, but even the last ones took 11 to 29 seconds. The same recipe took 4.3 seconds on the 12 GB card at home.
Two days later the H100 trained at 15,770 tokens a second, and a run over 49,469 rows finished in 61 minutes.

No single trick did that. We found one cause at a time, and most of them had nothing to do with how powerful the GPU is.
This page goes through them in order. The numbers are from 25 to 27 October 2026.

## First, measure the right thing

Seconds per step is a poor measure, because a step can hold any amount of work. If a step takes twice as long and does
four times as much, training got faster.

We changed to **real tokens per second**. A token is a piece of a word. A real token belongs to a row, and a padding
token only fills space. Our first tokens-per-second figure counted the padding, and 15% of every batch was padding.

Set `log_throughput: true` and the trainer writes both numbers. The kit for [rented GPUs](/train/modal/) sets it for you.

## The path from slow to fast

The first four rows are the time per step of 16 rows. The rest are real tokens per second on the same 3,000 training
rows, apart from round 9, which is a full run.

| What changed | Model | Speed |
|---|---|---|
| First run: 2 CPU cores, one row at a time | 2B | 41.6 s a step |
| 8 CPU cores, compiled code on the local disk, four rows at a time | 2B | 10.5 s a step |
| 16 rows at a time | 2B | 3.9 s a step |
| Widths padded to multiples of 256, rows grouped by length | 4B | 1.5 s a step |
| Round 9, the first full run | 4B | 6,060 tokens a second |
| Packed rows and a faster attention kernel | 4B | 8,785 |
| No gradient checkpointing, narrower packs | 4B | 11,356 |
| Fused kernels | 4B | 12,589 |
| No LoRA dropout | 4B | 13,409 |
| LoRA without type conversions, wider packs | 4B | 15,770 |

Round 9 cost $0.21 for each million real tokens, without its evaluations. The last row costs $0.081.
[Where a GPU's power goes](/learn/teraflops/) turns these speeds into teraflops, one change at a time.

## Cause 1: the CPU could not keep up

A GPU does nothing until the CPU tells it which piece of code to run next. That piece of code is called a kernel. A
small model gets through each kernel fast and asks for the next one, so it needs a fast CPU beside the GPU.

Modal gives a container an eighth of a CPU core unless you ask for more. We asked for 2 cores in the first run and for 8
from then on. We changed other settings at the same time, so we cannot say how much of the gain came from the cores.

**Copy this:** ask for CPU and memory by name. The kit asks for 8 cores and 32 GiB, which adds 15% to the price of the
GPU.

## Cause 2: the GPU code was compiled again for every new shape

Batches were padded to their own longest row, so almost every batch had a new width. Qwen3.5 has linear-attention layers
from the flash-linear-attention package, and their kernels are compiled once for each width. Nearly every step paid for
a compile.

Two signs gave it away. Steps took between 0.8 and 4 seconds, with no pattern. And splitting a step into more small
batches made it slower: 3.9 seconds for one batch of 16 rows, 7.0 for two of 8 and 9.5 for four of 4.

The fix is one line of arithmetic: round each width up to a multiple of 256. Grouping rows of similar length keeps the
padding small.

**Copy this:** `pad_multiple: 256` and `group_by_length: true`. If your rows are short, a smaller multiple wastes less.
Our tutorial rows have at most 126 tokens, so the first job uses 128.

## Cause 3: padding

Round 9 ran at 6,060 tokens a second, which is 8.8% of the arithmetic an H100 can do. 15% of its tokens were padding.

**Packing** removes the padding. It lays several rows end to end until a fixed width is full, for example 10,240 tokens.
Every step then has the same width, and round 9's rows filled 98% to 99% of each pack.

Packing has a trap. The rows in a pack must not see each other, so each layer has to be told where one row ends. Qwen3.5
has three kinds of layer that need to know, and each wants it in a different form. When the information is missing, some
of them mix the rows and report no error. The loss still falls, and the model has learned from sentences that were glued
together.

So we trusted packing only after a check. `--packing-check 48` computes the loss of 48 rows alone and packed. The gap
was 0.0. But would the check have noticed a fault? To find out, it also computes a version with the boundaries left out
on purpose, and that one was off by 0.34. Without the second number, the first one proves nothing.

**Copy this:** `packing: true` with a FlashAttention kernel, and run the check before the first packed run. On your own
GPU:

```bash
python scripts/finetune/cuda/train_cuda.py --config your-packed-config.yaml --packing-check 48
```

Do not pack a small dataset this wide. Two packs of 10,240 tokens hold about 240 of the tutorial's rows, so 2,000 rows
would give the model 9 steps in a pass.

## Cause 4: recomputing to save memory we had

**Gradient checkpointing** throws away intermediate results and computes them again when training needs them. On a 12 GB
card that is the right trade. But for our kind of training it adds half as much matrix work again, and round 9 used only
33 of the 80 GB. We were paying time to save memory that stood empty.

Turning it off took training from 8,785 to 11,356 tokens a second, a gain of 29%. The peak rose to 72 GB, even with
packs of 8,192 tokens instead of 16,384.

At first we got this wrong. We wrote down 8,010, and thought the change had made training slower. A profiler had been
running in some of the steps we timed.

**Copy this:** `gradient_checkpointing: false` when the model fits without it. Packs of 16,384 didn't fit.

## Cause 5: many small operations

A model step is not only large matrix multiplications. Between them are normalisation, gates and copies, each a small
kernel that reads and writes memory. They add up. A profile showed 28% of the GPU's time in multiplying matrices, and
22% in copies.

[Liger](https://github.com/linkedin/Liger-Kernel) replaces groups of these with one kernel. It gave 11%,
from 11,356 to 12,589 tokens a second, and it lowered the peak memory by 7 GB. Its results differed from the standard code by 0.0012 in loss,
measured on the same rows.

**Copy this:** `liger: true`, for Qwen3.5 only.

## Cause 6: LoRA's own overhead

LoRA adds two small matrices beside each large one. The library we use, PEFT, keeps them in 32-bit and converts every
input to 32-bit, seven times a layer. And each time, the next operation converted it straight back.

Two changes removed that work. Dropout of 0 took away a copy of each input and gave 13,409 tokens a second. A short
replacement for the LoRA step, without the conversions, reached about 15,300. It gives the same result as PEFT's to
within rounding.

**Copy this:** `lora_lean: true`, which needs `dropout: 0.0`. Dropout guards against memorising, so removing it changes
the recipe and not only the speed. We never tested its effect on quality on its own.

## Cause 7: training past the best point

Round 9 reached its lowest validation loss at step 1,200 and trained on to step 1,800. The last 600 steps took 27
minutes, cost about $1.80 and were thrown away. Evaluating every 200 steps took another 7% of the time.

**Copy this:** one pass over the data for a 4B, and an evaluation every 300 to 400 steps. The 2B wanted two passes.

## What did not help

| We tried | Result |
|---|---|
| Compiling the model's MLP layers with `torch.compile` | 15,205 tokens a second, no gain |
| 8-bit arithmetic (FP8) for the frozen weights | 15,936, but it failed the packing check: a row alone and the same row in a pack differed by up to 0.08 |
| Two training runs on one GPU | 13,648 together, less than one run alone |
| Unsloth, another trainer | 13,861, 10% slower than ours at the same pack size, with a fifth of the memory |
| An L40S, a cheaper GPU | 4,564, at twice the cost per token |
| Packs of 12,288 tokens or more | Out of memory |

If your card is small, look at the Unsloth row again. It peaked at 11.8 GB, against 57 GB for ours. We didn't confirm
that its packing keeps rows apart on this model, so check that first.

## Why not faster still

At 15,770 tokens a second we use about 23% of the H100's peak. Where does the rest go? We profiled the settings just before
the wider packs, at 22%. A kernel was running 86% of the time, matrix multiplication was 44% of that, and it ran at about 59%
of its top speed. Multiply the three and you get 22%. The rest of the time goes to reading and writing memory around small matrices. We estimate a ceiling of 25% to 30%
for a model of this size with LoRA.

DeepSpeed and FSDP don't help here. They split a model across several GPUs, and a 4B fits on one.

## Mistakes in the measuring

Four wrong numbers nearly led us to wrong decisions.

- **A guess written down as a fact.** We believed that round 9 used a quarter of the GPU. Measured, it was 8.8%.
- **A baseline that was too short.** Round 9's settings, run again for 30 steps, showed 1,840 tokens a second. The steps
  were mostly compiles. The full run did 6,060.
- **A profiler inside the measured steps.** It made three settings look 30% to 40% too slow. One of them led us to
  credit fused kernels with a gain of 57% that was really 11%.
- **A quieter GPU.** The usual tool, `nvidia-smi`, read near 0% in a container that was training. Tokens per second
  doesn't depend on it.

One mistake could have been worse than a wrong number. Installing Liger moved another package, Triton, back from 3.7.1
to 3.6.0, and that version computes wrong gradients for these layers on an H100. We were lucky that
flash-linear-attention noticed and refused to run. Since then, our image build checks every version and stops if one has
moved.

## The settings to copy

`training/modal/configs/cleanup-public-packed-4b.yaml` holds the final settings. They are for an H100 and a dataset of
tens of thousands of rows.

| Your case | Start from |
|---|---|
| Under a few thousand rows, any NVIDIA GPU | Padded batches: `pad_multiple`, `group_by_length`, `answer_only_logits` |
| Tens of thousands of rows on an H100 | The packed config |
| A 12 GB card | 4-bit weights and gradient checkpointing, as in the public recipes |

The code is in `scripts/finetune/cuda/`: `packing.py` for packs and their check, `fastpath.py` for the LoRA change and
the experiments, and `train_cuda.py` for the trainer. Every option is off unless your config turns it on. The packed
settings ran on an H100. We have not run them on another card.
