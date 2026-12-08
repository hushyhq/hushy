---
title: How we trained Hushy's models
description: The language models Hushy runs on the Mac, how we trained and measured them, and what we did not release.
---

Hushy turns speech into text in two steps. The speech recogniser, NVIDIA's Parakeet, writes down what it heard. A
small language model on the Mac then rewrites that into the text the person meant to type. This section is about the
second model: how we chose it, what we trained it on, how we measured it, and what went wrong on the way.

We trained these models between late September and early November 2026. The last training run finished on
7 November 2026, and we have stopped retraining. These pages are the record of that work. They keep the real numbers,
including the runs that failed, because the failures taught us more than the wins.

## The models the app runs

Both models are LoRA fine-tunes of Qwen3.5 base models, which Alibaba publishes under Apache-2.0. The app picks one
from the Mac's memory and chip. `Sources/MurmurCore/LanguageModel/ModelRegistry.swift` pins each model's files and
names the repository the app downloads them from.

| Model id | Base | Stored as | The app uses it |
|---|---|---|---|
| `hushy-cleanup-4b-r10d-6bit` | Qwen3.5-4B, round 10d | 6-bit MLX, 3.42 GB | By default on Macs with 24 GB or more and a Pro, Max or Ultra chip |
| `hushy-cleanup-2b-r5d2blr2-4bit` | Qwen3.5-2B, round 5, arm D | 4-bit MLX, 1.06 GB | On every other Mac with 16 GB or more, and while the 4B downloads |

Both models do one job. They take the recogniser's text and write what the person meant, in good English, with every
fact kept: names, numbers, dates, negations and questions. A spoken correction such as "Tuesday, no, Wednesday" becomes
"Wednesday". Fillers and false starts go. The app asks for one of five registers: Default (reads as if typed), Refined,
Casual, Professional and Prompt (a request written for an AI assistant).

Through the app on an M4 Pro, the 4B answered in 0.40 s at the median and 0.87 s at the 90th percentile. The 2B
answered in 0.16 s and 0.34 s. On the 300-case public dictation test that was our main measure, both scored 232
exact matches through the app on 27 October 2026.

If the model is missing or fails, the app falls back to Apple's on-device model and then to rules only. The model's
answer also passes the app's own checks before anyone sees it. [Cleanup and guards](/how-it-works/cleanup-and-guards/)
explains those checks.

For meeting notes, the app also applies a LoRA adapter, `meeting-extract-v1c`, to the 4B. The adapter lists the
decisions and actions in a meeting. [Training history](/models/history/) describes how we trained it.

## Read the pages in this order

1. [Training data](/models/data/) lists every source, its licence, who wrote the labels and the guards on the data.
2. [Training recipe](/models/recipe/) gives the base models, the settings, the machines and the conversion to MLX.
3. [How we measured](/models/measurement/) covers the test sets, the judges and the rule a model had to pass to ship.
4. [Training history](/models/history/) is every round from September to November, with its scores and outcome.
5. [What did not work](/models/lessons/) collects the failures and what each one changed.

To train a model of your own from public data, follow [Train your own models](/train/overview/). Those pages use the
same scripts as these runs, with only commercially licensed sources.

## What we release and what we do not

The weights of both models and of the meeting adapter are on Hugging Face under CC BY-NC 4.0, which allows
non-commercial use only.

- [HushyHq/hushy-cleanup-4b-r10d-6bit](https://huggingface.co/HushyHq/hushy-cleanup-4b-r10d-6bit)
- [HushyHq/hushy-cleanup-2b-r5d2blr2-4bit](https://huggingface.co/HushyHq/hushy-cleanup-2b-r5d2blr2-4bit)
- [HushyHq/hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c)

CC BY-NC 4.0 follows the most restrictive training input,
the research-only rows. No weight licence resolves every input. Some rows come from a GPL-3.0 set, and some have no
stated licence. Each model card has a licence section with the details. Read it before you use the weights.

The code that built, trained and measured these models is in this repository. It includes `scripts/finetune/`,
`scripts/meeting-extract/`, the training configs and the `murmur-eval` tool.

The training data is not released, for three reasons:

- **Licences.** Some rows come from sources that are research-only, non-commercial, share-alike, GPL or have no
  declared licence. Every row carries its source and licence, so we know which ones they are. In round 10, the data
  behind the shipped 4B, rows that are research-only, GPL or without a declared licence made up 47% of the new rows.
  [Training data](/models/data/) lists them.
- **Teacher-written labels.** Large language models wrote part of most rows. Before round 10 they wrote most targets.
  In round 10 they wrote the spoken input for 19,597 of the 35,849 new rows. The teachers were Claude (Anthropic),
  Qwen3.8-27B (Alibaba), Gemini (Google) and a GPT model (OpenAI). We have not settled whether each provider's terms
  allow us to redistribute that output as a dataset.
- **Test sets.** Some of our test sets contain real dictations. Our sealed sets only stay useful if nobody trains on
  them. We name them and give their sizes, and publish only their hashes in `Evals/sealed-sets.json`.
