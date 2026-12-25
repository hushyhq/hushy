---
title: Learn to train a model
description: A short course that takes you from no training experience to a model you trained, tested and can run on your Mac.
---

This course teaches you to fine-tune a small language model. It uses the job that Hushy's own models do: take what
someone said, and write what they meant. You need a terminal and some Python. You do not need a machine learning
background.

You will train a real model in the first lesson. On an M4 Pro Mac the training takes about three minutes and 2.4 GB of
memory, and it costs nothing.

## The course

| Lesson | What you can do after it |
|---|---|
| 1. [Train your first model](/learn/first-model/) | Prepare data, train on your Mac, and see the score change |
| 2. [How fine-tuning works](/learn/how-it-works/) | Say what tokens, loss, LoRA and quantisation are |
| 3. [Read your results](/learn/read-results/) | Tell learning from memorising, and a gain from luck |
| 4. [Build a test before you train](/learn/evaluate/) | Measure a model on your own job |
| 5. [Make good training data](/learn/data/) | Build, check and split your own rows |
| 6. [Choose your settings](/learn/settings/) | Pick a base model, a learning rate and a length of run |

Look words up in the [glossary](/learn/glossary/).

## After the course

- **Train a larger model.** [Set up](/train/setup/) your own NVIDIA card, or [rent one by the second](/train/modal/).
  We used Modal, and the scripts are in the repository.
- **Follow a full recipe.** [Meeting extract](/train/meeting-extract/) uses labels that people wrote, so it needs no API
  key. [Dictation cleanup](/train/cleanup/) adds a teacher model.
- **See how a real one went.** [How we trained Hushy's models](/models/) covers six weeks of runs, with the data, the
  scores and the mistakes.

## What it takes

| Route | Hardware | Time for one run | Cost |
|---|---|---|---|
| First lesson, 0.6B model | Any Mac with Apple silicon | About 3 minutes on an M4 Pro | Free |
| 2B or 4B on your own card | NVIDIA card with 12 GB | 1 to 2 hours for our 7,000-row rounds | Electricity |
| 4B on a rented H100 | A Modal account | 83 minutes for 19,978 rows | $6.70 for that run |

The second and third rows are our own runs from October 2026.
