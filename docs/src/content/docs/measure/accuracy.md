---
title: Measure accuracy
description: Score a model or the whole app with the tools in this repository, on public tests, and compare two models without fooling yourself.
---

You have a model, or a change to the app, and you want to know if it is better. Each task on this page ends in a number
that helps you decide. For the ideas behind them, read [Build a test before you train](/learn/evaluate/) and [How we
measured](/models/measurement/).

| You want to | Go to |
|---|---|
| Check that the tools work | [Run the demo set](#run-the-demo-set) |
| Score a cleanup model on your own cases | [Score a cleanup model](#score-a-cleanup-model) |
| Compare two models | [Compare two models](#compare-two-models) |
| Use a public test for spoken corrections | [Public cleanup tests](#public-cleanup-tests) |
| Test the speech recogniser | [Public speech tests](#public-speech-tests) |
| Score a meeting model | [Meeting extract, step 6](/train/meeting-extract/#6-convert-and-score) |

The main tool is `murmur-eval`. It runs the same capture and cleanup code as the app. Run it with no arguments to see its commands.

```bash
swift run murmur-eval
```

## Run the demo set

This needs no model and no network. It runs the app's rules, without a model, on 12 invented sentences.

```bash
swift run murmur-eval cleanup --golden Evals/demo/dictation-demo.json --backend none
```

On 14 November 2026, 9 of the 12 passed. The three failures were a spoken correction ("the design team, no actually the
product team"), the time "3:30pm" where the test wants "3:30 PM", and a "you know" at the start. That is how far rules
alone get you, and it is the score a model has to beat.

To run the same set with a model, change the backend.

- `--backend apple` uses Apple's on-device model. It needs macOS 26 with Apple Intelligence.
- `--backend mlx --mlx-model <folder>` uses a local MLX model, after you
  [build the GPU code](/train/convert-and-run/#4-try-it-with-the-apps-own-engine).

Twelve cases show you the file format. They are too few to compare two models.

## Score a cleanup model

You need two files. Both have one JSON object on each line.

- **Cases,** with an `id` and the `spoken` text
- **References,** with the same `id`, the answer you want in `reference`, and the `spoken` text again

```json
{"id": "a1", "spoken": "send it to the design team no actually the product team"}
```

```json
{"id": "a1", "reference": "Send it to the product team.", "spoken": "send it to the design team no actually the product team"}
```

Write the references before you run the model. If you write them afterwards, its answers will look reasonable, and you
will write what the model said.

Run the model on the cases, then score the answers.

```bash
swift run murmur-eval intent-run --model <mlx-folder> --cases cases.jsonl \
  --system .build/cleanup-prompt.txt --out out.jsonl
python3 scripts/retrain_public_eval.py score --outputs out.jsonl --references refs.jsonl --verdicts verdicts.jsonl
```

[Convert and run](/train/convert-and-run/#3-try-it-from-python) shows how to write the prompt file. The scorer prints a table like this one,
which has one wrong answer in 12.

```text
Metric                         Value
-----------------------------  -----
rows                           12
exact                          11
mean_word_similarity           0.9621
retracted_wording_present      1
spoken_opener_kept             0
scorer_version                 2
```

| Line | What it counts |
|---|---|
| `exact` | Answers with the same words as the reference. "Twelve" and "12" count as the same |
| `mean_word_similarity` | How close the words are, up to 1 |
| `retracted_wording_present` | Answers that still have the words the speaker took back |
| `spoken_opener_kept` | Answers that still start with "okay", "so" or a similar word |

Use `exact` to choose between models, and the last two to learn why one is worse. `verdicts.jsonl` has the result for
each row. Compare scores only when `scorer_version` is the same.

## Compare two models

1. Run both models on the same cases, at the size you would ship. Give each its own `--out` file.
2. Score both with the command above, with two verdict files.
3. List the rows where only one of them was right.

```bash
python3 - verdicts-old.jsonl verdicts-new.jsonl <<'EOF_COMPARE'
import json, sys
from math import comb

old, new = ({json.loads(l)["id"]: json.loads(l)["exact"] for l in open(path)} for path in sys.argv[1:3])
better = [i for i in old if new[i] and not old[i]]
worse = [i for i in old if old[i] and not new[i]]
n, k = len(better) + len(worse), min(len(better), len(worse))
p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
print(f"better on {len(better)}, worse on {len(worse)}, chance of a split like this by luck: {p:.2f}")
print("read these:", *worse)
EOF_COMPARE
```

The last number is a sign test. Above 0.05, treat the two models as equal. Even a low number says nothing about the luck
of the training seed. In our runs, seeds alone moved the score by up to 18 of 300.

Then read every row in the "worse" list. A model can win on the total and still have started to drop the word "not".

### When exact match is too strict

Two good rewrites can use different words. For those, a model can judge pairs of answers. `scripts/api_judge.py` shows a
judge both answers in both orders, with a rubric from `Evals/judge/`. It uses your own API key. Start with `--dry-run`,
which prints the cost and sends nothing. We didn't run it for this page. Test a judge on rows you labelled yourself
before you believe it.

## Public cleanup tests

You wrote your own cases, so they share your blind spots. Two public sets test how well a system removes what a speaker
took back.

```bash
swift run murmur-eval external list
swift run murmur-eval external import disflqa
swift run murmur-eval external disflqa --backend none --sample 500
```

`list` prints each set with its licence. `import` downloads one. The third command scores the app's rules on 500 rows,
and `--backend` takes the same values as the demo set. `disfluencyspeech` is the other set. We didn't run these three
commands for this page.

On 28 September 2026, the rules alone scored 22.5 on Disfl-QA, Apple's model 42.8 and a fine-tuned 2B of ours 73.8 at 4 bits. The score joins what
was removed correctly and what was missed, out of 100.

Never train on a set you test on. Check your training rows for it too, because other public sets contain it.
[Training data](/models/data/#keep-the-test-out-of-the-training-rows) shows how.

## Public speech tests

These test the recogniser, which comes before the cleanup model. Name one set. A bare `download` fetches several large ones.

```bash
swift run murmur-eval download librispeech-clean --limit 50
swift run murmur-eval asr librispeech-clean --limit 50
```

`download` saves to `Evals/data/`, which git ignores. `asr` loads the 610 MB speech model and prints the word error rate, the speed and the time
for each clip. We ran the download and not `asr` for this page.

The names are in `Sources/murmur-eval/Datasets.swift`. They include `librispeech-other`, `ami-headset`, `ami-farfield`, `earnings22`, the EdAcc
accent sets, and FLEURS and MLS in four languages. Each set keeps its own licence.

## What is in the repository

| Path | What it is |
|---|---|
| `Evals/demo/dictation-demo.json` | 12 invented dictation cases that show the format |
| `Evals/judge/` | Rubrics and instructions for model judges |
| `Evals/finetune-prompts/` | System prompts from earlier training rounds. The app's current one is in `Sources/MurmurCore/Cleanup/IntentCleanupPrompt.swift` |
| `Evals/tools-v1.schema.json` | The voice-action tool schema |
| `Evals/meeting-extract/LICENSES.md` | The licence of each corpus that the meeting recipe uses |

Our own development and sealed test sets are not published. Some come from real dictations, and a sealed set is only useful if nobody trains on it.
Some commands use one of those files by default, so give them your own path.

## Before you believe a number

1. Did the model train on this text, or on a set that contains it?
2. Is it the file you will ship, at that size?
3. Are both models scored on the same cases, with the same scorer version?
4. Is the gap larger than the gap between two seeds?
5. Did you read the rows that got worse?
