---
title: Dictation cleanup
description: Train a 4B model that turns recogniser text into typed text, with real speech as the input and a teacher model that you choose and pay for.
---

You will train a model that takes messy speech and writes the message that the person meant. At the end you will have a model
file for your Mac that does the same kind of job as Hushy's own.

The input is real speech from public meetings. The answers come from a **teacher**, which is a larger model you pay
to write them. So this recipe costs money, and your model can be only as good as the teacher and the checks you put
after it. If this is your first model, start with [Train your first model](/learn/first-model/) or [Meeting
extract](/train/meeting-extract/). Both are free of API costs.

:::note[What we have run]
We ran steps 1 to 6 on a Mac on 25 December 2026. In step 4 we ran only the free dry run, and used placeholder answers after it. We
have not trained this public config from start to end.
:::

## Before you start

- [Set up](/train/setup/) the Mac.
- Have an NVIDIA GPU with 12 GB or more, or [rent one](/train/modal/).
- Have an Anthropic API key for the teacher step. Read your provider's terms on training a model from its outputs before you spend
  anything.

Run every command from the repository root.

## 1. Get the speech

```bash
HUSHY_MEETING_PUBLIC=1 scripts/meeting-extract/download.sh
```

The recipe uses AMI, a public set of meeting transcripts under CC BY 4.0. If you already did the meeting recipe, skip this step.

## 2. Cut it into passages

```bash
mkdir -p .build/public-data/cleanup-work
python3 scripts/retrain_longform.py stretches --source ami \
  --input Evals/runs/public/ami/extracted --out .build/public-data/cleanup-work/passages.jsonl
```

A person in a meeting often talks for a minute without a break, and that is close to dictation. This script finds those
parts and cuts them into passages of 100 to 300 words. The text looks like the output of a speech recogniser, in
lowercase with no punctuation. The script throws a passage away when words are missing, or when it is mostly "yeah" and
"okay".

It takes about four seconds and prints counts by length. You should have 860 passages. It rejects 369 for missing words and 23
for short clauses. Read a few before you go on.

```bash
head -3 .build/public-data/cleanup-work/passages.jsonl
```

The script can also read `icsi`, `earnings21` and `earnings22`. ICSI needs the original transcripts, which no script here fetches.
Step 5 drops the two Earnings sources, because they are not in the licence table.

## 3. Hold some meetings back

```bash
python3 scripts/retrain_longform.py split \
  --input .build/public-data/cleanup-work/passages.jsonl \
  --train .build/public-data/cleanup-work/train-passages.jsonl \
  --held-back .build/public-data/cleanup-work/valid-passages.jsonl
```

The split is by meeting, so no meeting is on both sides. You should have 691 passages to train on, and 169 passages from 31 meetings
held back.

Keep the held-back file, so that you can read your model's answers on speech it has not seen. It is not a fair final
test, because it comes from the same kind of meeting. Use another public set for that, as [Measure
accuracy](/measure/accuracy/) describes.

## 4. Have a teacher write the answers

The teacher reads a passage and writes the typed version. Its instructions are in
[`TYPED-WRITER-INSTRUCTIONS.md`](https://github.com/hushyhq/hushy/blob/main/Evals/judge/TYPED-WRITER-INSTRUCTIONS.md).
Read them now. They are the real definition of what your model will do. If you change only one thing in this recipe,
change these.

### Ask for the price first

A dry run sends nothing and doesn't open your key file.

```bash
python3 scripts/retrain_writer.py write \
  --passages .build/public-data/cleanup-work/train-passages.jsonl \
  --out .build/public-data/cleanup-work/written \
  --scratch-dir .build/public-data/cleanup-work \
  --invented-or-public --dry-run
```

For 691 passages it printed a typical cost of $33.80 and a worst case of $123.94. It uses a price table from 8 October 2026, so check
your provider's prices.

### Try 20, and read them

Put your key in `~/.config/hushy/anthropic_api_key`. The script reads it at the first live call. `--max-dollars` is required, and the
script stops before it goes over.

```bash
python3 scripts/retrain_writer.py write \
  --passages .build/public-data/cleanup-work/train-passages.jsonl \
  --out .build/public-data/cleanup-work/pilot \
  --scratch-dir .build/public-data/cleanup-work \
  --invented-or-public --limit 20 --max-dollars 3
```

Each answer goes through automatic checks. They compare the numbers, dates, names and negations with the speech, and look for added
words and leftover fillers. The script writes five files.

| File | What is in it |
|---|---|
| `pilot.accepted.jsonl` | Answers that passed. Only these train |
| `pilot.quarantine.jsonl` | Answers that look wrong, each with the reasons |
| `pilot.not_typed.jsonl` | Faithful answers to speech that was too garbled |
| `pilot.failed.jsonl` | Calls that gave no valid answer |
| `pilot.report.json` | Counts for each check, and the cost |

Read all 20, the accepted ones and the quarantined ones. If the quarantine file holds good answers, a check is too
strict. If the accepted file holds bad ones, fix the instructions. We once trusted a teacher without this step, and [18%
of its rows were unusable](/models/data/#when-the-teacher-writes-bad-rows).

### Then run the rest

```bash
python3 scripts/retrain_writer.py write \
  --passages .build/public-data/cleanup-work/train-passages.jsonl \
  --out .build/public-data/cleanup-work/written \
  --scratch-dir .build/public-data/cleanup-work \
  --invented-or-public --max-dollars 51
```

The dry run suggested 50.70 as the limit for this file. The script keeps finished answers, so the first 20 are not paid for twice. If it
stops, run the same command again.

## 5. Keep only the licences you can use

```bash
python3 scripts/finetune/licence_filter.py \
  --sources training/configs/cleanup-public-sources.json \
  .build/public-data/cleanup-work/written.accepted.jsonl \
  .build/public-data/cleanup-work/kept.jsonl \
  --report .build/public-data/cleanup-work/licence-report.json
```

The filter keeps a row only when its source is in the table and allows commercial use. It drops everything else, including a row with no
source. The report counts both and lists the credits that your model card owes. With AMI alone, it keeps every row and lists one credit.

If you add your own source, add it to the table in the same step.

## 6. Make the training files

```bash
python3 training/chat_rows.py .build/public-data/cleanup-work/kept.jsonl \
  .build/public-data/cleanup-public --valid-fraction 0.1
```

This writes `train.jsonl` and `valid.jsonl`. Every row is a short chat.

```json
{"messages": [
  {"role": "system", "content": "Write what the speaker meant, as they would have typed it. [...]"},
  {"role": "user", "content": "Transcript: um send it to marta by tuesday no wait thursday\nOutput:"},
  {"role": "assistant", "content": "{\"text\":\"Send it to Marta by Thursday.\"}"}]}
```

The system message is the app's own prompt, read from `Sources/MurmurCore/Cleanup/IntentCleanupPrompt.swift`. The model
must get the same prompt when it runs. If all 691 passages passed step 4, you would get 618 training rows and 73 for
validation. Some will fail, so you will have fewer.

## 7. Train

Copy the `scripts/`, `training/` and `.build/public-data/cleanup-public/` folders to the GPU machine with the same relative paths. Run
this from the top folder there:

```bash
python scripts/finetune/cuda/train_cuda.py --config training/configs/cleanup-public.yaml
```

The first run downloads `Qwen/Qwen3.5-4B`. The config trains a LoRA adapter of rank 32 on the 4B in 4-bit form, for two epochs at most.
Before it starts, the trainer prints how many rows it skipped:

```text
train.jsonl: 597 rows (21 over 1024 tokens skipped)
```

That is our estimate for all 618 rows. A few long passages go over the limit of 1,024 tokens. If you see many, raise `max_seq_length` and expect to need more memory.

We have not timed this config. As a guide, our own 4B run on a 12 GB RTX 4070 SUPER took 122 minutes for 7,002 rows, with nearly the same
settings. A tenth of the rows should take a small part of that.

The adapter and `train_summary.json` land in `.build/runs/cleanup-public-qwen3.5-4b/`. Draw the loss with this:

```bash
python3 scripts/finetune/plot_loss_svg.py .build/runs .build/charts cleanup-public-qwen3.5-4b
```

Next, [convert and run the model](/train/convert-and-run/).

## Make it better

About 600 rows of meeting talk is a small start. Our 2B used about 7,000 rows. These are the changes we would make
first.

1. **Add short messages.** Every passage here has 100 words or more, and most dictations are short. Write some, or ask a model to.
2. **Add corrections that change a value.** [Training data](/models/data/#step-3-add-the-skill-you-want-to-test) has the code.
3. **Add rows that need no change,** so that the model learns to leave good text alone. Keep them a minority.
4. **Screen for overlap.** This recipe has no automatic check against benchmarks.
   [Training data](/models/data/#keep-the-test-out-of-the-training-rows) has a short function that does it.

## When something goes wrong

| What you see | Cause | What to do |
|---|---|---|
| `pass --invented-or-public to state...` | The script wants you to confirm that no private text is sent | Add the flag, if it is true |
| `live runs require --max-dollars` | No spending limit | Add one |
| `outside the repository Evals/ folder and every --scratch-dir` | The script reads and writes only in folders that you name | Pass the work folder with `--scratch-dir` |
| Many rows in the quarantine file | Often one check, such as numbers | Read the counts in `report.json` first |
| The licence filter exits with 1 | No row was kept | The `source` on the rows is not in the table |
| `need rows from at least two groups` | All rows come from one meeting | Use more passages |
| `CUDA out of memory` | The batch doesn't fit | Set `batch_size: 1` and `grad_accumulation_steps: 16`. Each update still sees 16 rows |
