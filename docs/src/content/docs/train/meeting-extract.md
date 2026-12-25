---
title: Meeting extract
description: Train a 4B model that lists the decisions and actions in a meeting transcript, from public data that people labelled, and test it on meetings it has never seen.
---

You will train a model that reads part of a meeting and writes down what was decided and who agreed to do what. At the end
you will have a model file for your Mac and a score on 14 meetings that it never saw.

If you want to do one full recipe, do this one first. People wrote the answers, so you need no API key and no teacher
model. All the data is under CC BY 4.0, which allows commercial use with credit.

:::note[What we have run]
We ran steps 1 to 4 on a Mac on 25 December 2026 with copies of the corpora we already had, and the counts below are
from that run. We have not trained this public config from start to end. Our own adapter used similar rows and a different
starting model.
:::

## Before you start

- [Set up](/train/setup/) the Mac, with the tokenizer folder.
- Have an NVIDIA GPU with about 24 GB, or [rent one](/train/modal/).
- Keep about 1 GB of disk free for the data.

Run every command from the repository root, in one terminal. These three lines set things that the later commands need.

```bash
export HUSHY_MEETING_PUBLIC=1
export HUSHY_TOKENIZER_DIR=/path/to/qwen3.5-tokenizer-folder
PY="$(scripts/finetune/venv.sh)"
```

`HUSHY_MEETING_PUBLIC=1` tells the scripts to use only the two public corpora of this recipe.

## 1. Download the corpora

```bash
scripts/meeting-extract/download.sh
```

This fetches two sets of transcripts and notes. There is no audio.

- **AMI** has meetings of teams that design a remote control. People wrote the decisions and actions of each meeting.
- **ICSI** has meetings of a research group. People wrote the decisions.

In both, the person who wrote a decision also linked it to the words that support it. Those links make this recipe
possible, because each answer comes with its proof. The downloads are 23 MB and 56 MB, and they unpack to about 700 MB.
AMI lands in `Evals/runs/public/ami/extracted` and ICSI in `.build/public-data/meeting-extract/raw`. Git ignores both.

## 2. Set the test meetings aside first

```bash
python3 scripts/meeting-eval/build_public_ami.py
```

You should see this:

```text
ami-dev: 14 meetings, 73 decisions, 31 actions, 72650 words
ami-test: 14 meetings, 61 decisions, 34 actions, 76706 words
ami-long: 4 meetings, minutes [77, 75, 68, 71], words [12082, 13102, 10436, 10610]
contaminated (left out): 0 of 124
```

Do this before step 3. The next script reads these files and leaves those meetings out of training, along with every
other meeting of the same teams. If you skip this step, nothing will warn you. The build still works, all 124 AMI
meetings go into training, and you have no fair test left.

## 3. Build the rows

```bash
"$PY" scripts/meeting-extract/build_nxt.py ami
"$PY" scripts/meeting-extract/build_nxt.py icsi
"$PY" scripts/meeting-extract/assemble.py
"$PY" scripts/meeting-extract/build_sft.py --public
```

The four commands take a few seconds.

| Command | What it does | What you should see |
|---|---|---|
| `build_nxt.py ami` | Cuts each meeting into chunks of about 1,800 words and finds the quote for each record | 143 chunks from 48 meetings, 335 records, excluded 76 |
| `build_nxt.py icsi` | The same for ICSI | 339 chunks from 59 meetings, 263 records |
| `assemble.py` | Checks every record and joins the two | `"gold-human.jsonl": 482` |
| `build_sft.py --public` | Writes the chat rows and splits them by team | 404 training rows, 56 validation rows, 22 over the token limit |

`build_nxt.py` prints notes about files that are absent. One about cleanup training files and one about
`public-long-eval-groups-icsi.json` are normal. A note about `ami-test.json` means that you skipped step 2.

`assemble.py` also writes `manifest.json` and `STATS.md` into `Evals/meeting-extract/`. Do not commit them.

### Look at what you built

```bash
head -1 .build/public-data/meeting-extract/sft-public/valid.jsonl | python3 -m json.tool | less
```

Each row has three messages. The system message holds the rules and the shape of the answer. The user message holds the
transcript. The assistant message is the answer to learn, and it looks like this invented one:

```json
{"records": [{"kind": "action", "text": "The marketing expert will survey twenty users.",
  "owner": "Marketing Expert", "due": "before the next meeting",
  "quote": "I can ask about twenty people before the next meeting"}]}
```

The quote is copied from the transcript word for word. That makes the answer easy to check, and a record with no real quote is
probably invented.

A model learns what its rows show, so two facts about these rows will show up in yours.

- **They hold decisions and actions only.** The prompt also names open questions and changes, but nobody labelled those
  in these corpora. Of the 463 training records, 409 are decisions and 54 are actions. Expect a model that writes few
  actions.
- **182 of the 404 training rows have an empty list.** Some of those chunks do hold a decision the annotators left
  out. So the model learns to be careful, a little too careful, and it will miss things.

The folder also has `meta.jsonl`, with the source and licence of every row, and two `-commercial` files. Here those are copies
of the first two, because every row allows commercial use.

## 4. Check that training and test share nothing

```bash
python3 - <<'EOF_CHECK'
import json
rows = open(".build/public-data/meeting-extract/sft-public/meta.jsonl")
trained = {json.loads(line)["meeting_id"] for line in rows}
tests = json.load(open(".build/meetings-hillclimb/sets/ami-test.json"))["meetings"]
print("shared meetings:", trained & {meeting["id"] for meeting in tests})
EOF_CHECK
```

It must print `shared meetings: set()`.

## 5. Train

Copy the repository's `scripts/` and `training/` folders and `.build/public-data/meeting-extract/sft-public/` to the GPU
machine. Keep the same relative paths. Then run this from the top folder there:

```bash
python scripts/finetune/cuda/train_cuda.py --config training/configs/meeting-extract-public.yaml
```

The first run downloads `Qwen/Qwen3.5-4B`. The config trains a LoRA adapter of rank 32 on the 4B in 4-bit form, for two epochs
at most. It stops early when the validation loss stops falling. [Choose your settings](/learn/settings/) explains the terms.

The trainer prints these lines before it starts:

```text
train.jsonl: 404 rows (0 over 6144 tokens skipped)
valid.jsonl: 56 rows (0 over 6144 tokens skipped)
```

If rows are skipped here, your data and your config disagree about the limit. After that it logs the training loss every 10
steps and the validation loss every 20. We have no time for this config. Our own run on 398 similar rows took under five
minutes on a rented H100 with a faster trainer.

The run writes to `.build/runs/meeting-extract-public-qwen3.5-4b/`.

| File | What it is |
|---|---|
| `adapter/` | What you trained. It is small |
| `train_summary.json` | Minutes, peak memory, final validation loss and the whole loss history |
| `checkpoints/` | Lets a stopped run go on. Run the same command again. Add `--fresh` to start over |

Look at the curve before you go further. This command draws it as an SVG, which you can open in a browser.

```bash
python3 scripts/finetune/plot_loss_svg.py .build/runs .build/charts meeting-extract-public-qwen3.5-4b
```

Our own run on similar rows reached its best validation loss after one epoch, and the second epoch only memorised. If yours
turns up in the same way, the trainer has kept the better checkpoint for you. [Read your results](/learn/read-results/) shows
what to look for.

## 6. Convert and score

Merge the adapter and convert it, as [Convert and run](/train/convert-and-run/) describes. Use the config of this recipe, and 6
bits for a 4B. Then score it on the Mac.

```bash
"$PY" scripts/meeting-extract/eval_ami_extract.py generate --model <mlx-folder> --set test --out .build/records-test.json
"$PY" scripts/meeting-extract/eval_ami_extract.py digest --records .build/records-test.json --set test --out .build/digest-test.json
python3 scripts/meeting-eval/score_public.py --gold .build/meetings-hillclimb/sets/ami-test.json --run mine=.build/digest-test.json
```

The first command runs the model on 14 meetings and keeps only the records whose quote, owner and due date are really in the
transcript. Our own run needed about 37 seconds for a middle-sized meeting on an M4 Pro. Add `--limit 1` for a first try. The
third command prints a table. Read these rows first.

| Row | Meaning |
|---|---|
| decision recall, action recall | How many of the annotators' records your model found |
| unsupported items | Records that the scorer could not match to the transcript |
| invented owners | People that the model named and nobody mentioned. It should be 0 |

For comparison, our shipped adapter found 18 of 61 decisions and 9 of 27 actions, with 2 of 120 items unsupported. Apple's
on-device model found 18 and 11, with 14 of 170. Compare the actions with care. Our copy of the test left out meetings our
starting model had seen, so its count differs from the 34 that you have.

While you are still changing things, use `--set dev`. Run `--set test` once, when you have finished.

## When something goes wrong

| What you see | Cause | What to do |
|---|---|---|
| `Repo id must be in the form...` with a path in it | The tokenizer folder is not set | Set `HUSHY_TOKENIZER_DIR` to a folder that holds `tokenizer.json` |
| `No such file or directory: .../ami-dev.json` | `HUSHY_MEETING_PUBLIC` is not set in this terminal | Run the three `export` lines again |
| 604 training rows instead of 404 | Step 2 was skipped, so the test meetings are in training | Run step 2, then step 3 again |
| `CUDA out of memory` | The rows run to 6,144 tokens | Use a larger GPU, or lower `max_seq_length` and accept that longer rows are skipped |
| The model writes no records | Almost half of the rows teach an empty list | Check the loss curve, then try with fewer empty rows |
| `Received 2 parameters not in model` | You loaded the copy that the app downloads. It stores one large tensor in two parts | Use the copy on [Hugging Face](https://huggingface.co/HushyHq), or join the parts with `scripts/meeting-extract/unsplit_hosted.py <hosted> <out>` |

## What this model is not

It is not the model we ship. Ours starts from Hushy's own cleanup model and adds rows that language models labelled.
Yours starts from the open base model and uses only labels from people. [Training
history](/models/history/#meeting-extraction-in-november) has the results of ours.