---
title: Choose what to train
description: The two public recipes, the three places you can train, and the order of the steps from data to a model on your Mac.
---

These guides train the kind of model that Hushy runs, with public data and the scripts in this repository. If you have
never trained a model, [train a small one on your Mac](/learn/first-model/) first. It is free, it takes a few minutes, and
every idea in it comes back here at a larger size.

## The two recipes

| | [Meeting extract](/train/meeting-extract/) | [Dictation cleanup](/train/cleanup/) |
|---|---|---|
| What the model does | Reads part of a meeting transcript and lists decisions, actions, open questions and changes | Turns what the recogniser heard into the text a person would have typed |
| Where the answers come from | People marked them in the AMI and ICSI corpora | A teacher model you choose |
| API key | Not needed | Needed, unless you [run an open teacher yourself](/train/modal/) |
| Rows in our build | 404 for training, 56 for validation | 691 passages for training, 169 held back |
| GPU memory | About 24 GB | 12 GB |

Start with meeting extract. People wrote its answers, so there is no teacher to pay for or to doubt.

Both recipes begin with `Qwen/Qwen3.5-4B` and train a LoRA adapter on a base stored at 4 bits.

## Where to train

| Place | Good for | Guide |
|---|---|---|
| A Mac with Apple silicon | Building data, small models, converting and testing | [Train your first model](/learn/first-model/) |
| Your own NVIDIA card under Linux or WSL2 | Many runs, 2B models, 4B models at 4 bits | [Set up](/train/setup/) |
| A rented H100, billed by the second | 4B models at full precision, large sets, a teacher model | [Rent a GPU](/train/modal/) |

We used all three. We trained on a 12 GB RTX 4070 SUPER for a month, and then rented H100s.

## The steps

1. [Set up](/train/setup/) the Mac and the machine that trains.
2. [Build a test](/learn/evaluate/) for your job, and score the base model on it.
3. Build the data and train, with one of the two recipes.
4. [Convert and run](/train/convert-and-run/) the model on the Mac.
5. [Measure it](/measure/accuracy/) against the base model on the same rows.

:::note[What has been tested]
We ran every data step of both recipes on a Mac. We have not run the training step of the two public configs from a
fresh checkout. The trainer itself, `scripts/finetune/cuda/train_cuda.py`, trained the models we ship. If a step fails,
[open an issue](https://github.com/hushyhq/hushy/issues).
:::

## The licence of what you train

Every row in these recipes says where it came from.

- The meeting builders write `source`, `licence` and `commercial_safe` on each row. The values come from
  `Evals/meeting-extract/LICENSES.md`.
- `scripts/finetune/licence_filter.py` keeps a cleanup row only when its source is listed with `commercial_safe` set to
  true. It drops every other row and prints the attributions that your model card owes.

Both public recipes use only sources whose licences allow commercial training. The table is our reading of each
source's terms, and it is not legal advice. Read the terms yourself before you publish a model.

## The models Hushy ships

You can also start from ours, or compare yours with them. They are on Hugging Face. The 2B is
under CC BY-SA 4.0, which allows commercial use. The 4B is under CC BY-NC 4.0, which doesn't.

- [hushy-cleanup-4b-r10d-6bit](https://huggingface.co/HushyHq/hushy-cleanup-4b-r10d-6bit)
- [hushy-cleanup-2b-r5d2blr2-4bit](https://huggingface.co/HushyHq/hushy-cleanup-2b-r5d2blr2-4bit)
- [hushy-meeting-extract-v1c](https://huggingface.co/HushyHq/hushy-meeting-extract-v1c)

A model you train from the public recipes will not be one of these. It learns from less data, so expect it to be weaker.
[How we trained Hushy's models](/models/) tells their story.