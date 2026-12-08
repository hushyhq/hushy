---
title: Training recipe
description: Why we fine-tuned a small open model, the settings of each run, the machines, the reinforcement-learning runs, and the conversion to MLX.
---

This page is the recipe as we ran it. The configs for the September and early October runs are in
`scripts/finetune/cuda/configs/`. The configs for round 5 arm D, round 9 and round 10d are not in this repository.
Their settings are given below.

## Why a small open model, fine-tuned

We had three options: pre-train a model, run an open model as it comes, or fine-tune an open model. Pre-training was
never realistic. NVIDIA's own Parakeet fine-tune used about 7,500 hours of human-transcribed audio, and we had none.

We set a rule before measuring. If an open model met the latency budget and matched Apple's on-device model on quality,
we would ship it as it came. If it met the budget but trailed on quality by a bounded gap, we would fine-tune it. On
27 September 2026, Qwen3.5-2B scored 4 points below Apple's model on our development set, so we fine-tuned.

Speed decided the runtime. Hushy runs models through MLX, which lets the app cache the fixed instructions at the start
of every prompt. Apple's framework does not expose that cache. On an M4 Pro, caching the prefix took a 15-word cleanup
from 1,848 ms to 214 ms at the median for Qwen3.5-2B. Apple's model took 1,838 ms in the same session.

We compared these bases:

| Model | Parameters | Licence | What happened |
|---|---|---|---|
| Qwen3.5-0.8B | 0.8B | Apache-2.0 | Tried in September as a smaller option |
| Qwen3.5-2B | 2B | Apache-2.0 | The September models and today's 2B |
| Qwen3.5-4B | 4B | Apache-2.0 | Today's 4B |
| Qwen3-1.7B | 1.7B | Apache-2.0 | Tried in September. Needed a fix to convert to MLX |
| Gemma 4 E2B | 2.3B effective | Apache-2.0 | Learned at 8-bit, lost most of it at 4-bit |
| Gemma 4 E4B | 4.5B effective | Apache-2.0 | Did not fit the 12 GB training GPU |

On 11 October 2026 we chose Qwen3.5-4B. Gemma 4 E2B learned the task at 8-bit, but the fine-tune is about 0.8% of the
weights' size and 4-bit rounding is about eight times that. On 300 public cases its output matched the reference on 122
at 8-bit and on 85 after merging and converting to 4-bit. Qwen also shares a tokenizer with the Qwen3.8-27B teacher.

## Supervised fine-tuning settings

Every run trained a LoRA adapter with Hugging Face PEFT through `scripts/finetune/cuda/train_cuda.py`. The adapter
covers the attention, linear-attention and MLP projections of the language model, not the vision tower.

| Setting | v5.4 (September 2B) | Round 4 arm D (4B) | Round 5 arm D (today's 2B) | Round 10d (today's 4B) |
|---|---|---|---|---|
| Base | Qwen3.5-2B | Qwen3.5-4B | Qwen3.5-2B | Qwen3.5-4B |
| Precision | bf16 LoRA | 4-bit QLoRA | bf16 LoRA | bf16 LoRA |
| Rank, alpha, dropout | 32, 64, 0.05 | 32, 64, 0.05 | 32, 64 | Dropout 0 |
| Learning rate | 1e-4 | 1e-4 | 2e-4 | 1e-4 |
| Epochs | 2 | 2 | 2 | Up to 2, early stop |
| Batch | 2, 8 accumulation steps | 1, 16 accumulation steps | | 10,240-token packs |
| Longest row | 512 tokens | 1,024 tokens | | 6,144 tokens |
| Training rows | 6,975 | 7,002 | 7,002 | 52,659 |

Every run used early stopping, which ends training after three evaluations without improvement.

The 2B and the 4B wanted different amounts of training. Doubling the 2B's update, either with four epochs or with twice
the learning rate, lifted it about 10 points on the public test, from 217 or 220 to 233 or 234. The 4B went the other
way. A third epoch cost it 8 to 12 points. Rank 64 changed nothing beyond the noise between seeds.

These are the loss curves we recorded. Evaluation loss is comparable only within one run, because the validation sets
differ.

| Run | Base | Rows | Steps | Minutes | Best evaluation loss (step) | Peak memory |
|---|---|---:|---:|---:|---|---:|
| Round 9 | 4B bf16 LoRA | 19,978 | 1,800 | 82.6 | 0.373 (1,200) | 33.2 GB |
| Round 7 | 2B | 7,956 | 996 | 72.1 | 0.118 (744) | 7.5 GB |
| Round 5 arm D | 2B | 7,002 | 876 | 62.9 | 0.115 (876) | 7.5 GB |
| Round 4 arm D | 4B 4-bit QLoRA | 7,002 | 763 | 121.7 | 0.109 (436) | 9.5 GB |
| v5.4 | 2B | 6,975 | 872 | 37.6 | 0.012 (545) | 7.4 GB |

The v5.4 loss of 0.012 looks excellent and was not. Most of its rows asked the model to copy, which is easy to predict.
The same model later scored 137 of 300 on the public test. In round 9 the evaluation loss rose in the second epoch while
the training loss fell from about 0.24 to 0.11. Round 10 stopped at step 2,700, with its best evaluation loss of 0.5229
at step 1,800.

## Reinforcement learning (November, not shipped)

In November we tried to improve the 4B with reinforcement learning, starting from round 10d. The runs used GRPO from
TRL 1.17.1, with vLLM generating the samples, on one H100. Each step took 16 inputs and 8 tries per input, and trained a
rank-16 LoRA adapter.

The reward ran in this order:

1. Code checks. Days, times, numbers, names, negations, questions and list items must survive. A lost fact gives a
   reward of 0, and no judge is called.
2. A meaning judge. Claude Sonnet 5.5 scores whether the rewrite keeps the meaning, with the rubric `meaning-v2`.
3. A register judge, with the rubric `register-v2`, scores whether the rewrite has the requested tone.
4. A match score, the word similarity to a human reference, where one exists.

From rl-v5 on, the rewards were combined with GDPO (arXiv 2601.05242). GDPO normalises each reward separately within the
group of 8 tries and then adds them with weights. rl-v9 used meaning 2, register 1 and match 1. The register reward
counted only when the meaning score was at least 0.5.

The inputs were 2,000 simulated spoken rows and 1,492 public rows from GYAFC, ParaDetox and the dictation-to-text set.
We held 353 of them out for evaluation. Round 10d then tried each of the rest four times. We dropped the 758 inputs it
always got right, because they teach nothing, and trained on the 2,381 it sometimes got wrong.

None of the ten RL runs shipped. [Training history](/models/history/) has the results of each.

## Machines

From 25 September to 24 October 2026 we trained on one PC with an NVIDIA RTX 4070 SUPER (12 GB) under WSL2. A 2B step
took 4.3 s and a 4B round took about two hours. The 2B used about 7.5 GB at peak and the 4-bit 4B about 9.5 GB.

From 25 October we rented single H100 (80 GB) GPUs from a cloud service. One H100 trained the 4B in bf16 at 1.5 s per step. It
also served the Qwen3.8-27B teacher in FP8 (about 31 GB) with vLLM. An A100 and an L40S
were slower for the same work, and our kernels were built for the H100 only.

Round 9 trained at 6,060 real tokens per second, which is 8.8% of the H100's peak. 15% of every batch was padding. These
changes took round 10 to 15,770 tokens per second, 2.6 times faster:

- Sequence packing into 10,240-token packs, checked to give exactly the loss of each row trained alone.
- FlashAttention 3, Liger fused kernels and no gradient checkpointing.
- LoRA dropout 0 and a LoRA forward pass without float32 casts.
- Padding widths to multiples of 256 and grouping rows by length, so that Triton stopped recompiling for every new
  input width.

These did not help. Compiling the MLPs with `torch.compile` gave 15,205 tokens per second. An FP8 frozen base gave
15,936, but a packed row and the same row alone differed by 0.08 nats, so we dropped it. Two processes on one GPU gave
13,648 combined. Unsloth gave 13,861, 10% slower than our setup, at a fifth of the memory. An L40S gave 4,564.

If you train Qwen3.5 on an H100 yourself, check two things. The flash-linear-attention backward pass needs Triton 3.7.1
or later on Hopper GPUs. The Triton 3.6.0 that the PyTorch pin brings gives wrong gradients there. And one of our
packages quietly downgraded Triton, so check the version after every install.

A Mac with an M4 Pro (24 GB) converted every model, ran the app tests and measured speed.

## Conversion to MLX

`scripts/finetune/cuda/merge.py` folds the adapter into bf16 weights. For a 4-bit QLoRA run it loads the bf16 base.
`scripts/finetune/convert_mlx.sh <merged> <out> <bits>` then runs `mlx_lm convert` with affine quantisation and a group
size of 64. It keeps only the text model, patches `rope_theta` into `config.json`, copies `chat_template.jinja` and
`tokenizer_config.json` next to the weights, and writes `SHA256SUMS`. The app does not load adapters for cleanup. It
runs the merged, quantised model.

We scored every candidate at the bit width it would ship at and at bf16. The two models ended up at different widths.

- **The 2B ships at 4-bit.** Round 5 arm D scored 228 of 300 at bf16, 234 at 4-bit, 226 at 5-bit, 226 at 6-bit and 227 at
  8-bit. Over six checkpoints the 4-bit change against bf16 was +6, +2, -6, -9, +1 and +2, which is noise (sign test
  p of about 0.76).
- **The 4B ships at 6-bit, about 3.2 GB.** At 4-bit, round 10d lost 29 of 500 on Disfl-QA and 6 of 50 on our Prompt test.
  At 6-bit and 8-bit it kept its bf16 quality.

The registry pins each model's repository revision and the SHA-256 of every file, so the app runs exactly the files we
measured.
