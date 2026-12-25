---
title: Train on a rented GPU
description: Go from an empty Modal account to a trained model on an H100, with a price before you start, a limit while it runs, and the commands to stop it.
---

This guide trains a 2B model on a rented GPU for about a dollar, by our estimate. The same commands then train the larger recipes, and
let a 27B model write training targets for you.

[Modal](https://modal.com) rents GPUs by the second. A job gets a machine when it starts and gives it back when it ends,
so you pay for the training and not for the hours around it. The GPU here is an NVIDIA H100 with 80 GB of memory. We
moved to it in October 2026, because our own 12 GB card could train a 4B model only in 4-bit, and could not hold a 27B
model at all.

:::caution[What we have tested]
We ran the jobs behind this kit on Modal in October and November 2026. The published version is a cleaned copy, and it
has not run on Modal. We tested it on a Mac without a GPU: 25 unit tests, and all four configs through the real trainer
with a two-layer model. Do the small job first, with a low cap. If a step fails, open an issue.
:::

## Before you start

You need:

- the repository, and [uv](https://docs.astral.sh/uv/getting-started/installation/)
- a Modal account with a payment method. Modal asks for one before it gives you a GPU. On 25 December 2026 the free
  plan included $30 of compute a month
- training data you are willing to send to Modal. Your `train.jsonl` and `valid.jsonl` are copied to its servers

Set a limit on the account before anything else. On Modal's **Usage & Billing** page, a workspace budget caps the usage
of a month. The kit has its own cap for each job, but our code can have bugs, and no bug of ours can get past a limit
that Modal enforces.

## 1. Set up

Run these commands from the repository root. The last one opens your browser to sign in.

```bash
uv venv .build/modal-venv --python 3.12
source .build/modal-venv/bin/activate
uv pip install -r training/modal/requirements.txt
modal setup
```

Make the tutorial data, unless you have it from [your first model](/learn/first-model/).

```bash
python training/first-model/prepare.py
```

It writes 2,000 training rows and 997 validation rows to `.build/first-model/data/`. Each row is a chat:

```json
{"messages": [{"role": "system", "content": "Rewrite the spoken question ..."}, {"role": "user", "content": "Who is the no make that what is the largest eon?"}, {"role": "assistant", "content": "What is the largest eon?"}]}
```

## 2. Build the training machine

Every command from here on runs in `training/modal`.

```bash
cd training/modal
modal deploy -m kit.train
```

This command registers two functions, `fetch` and `train`, and builds their images. An image is the disk that a
container starts from, with Python, PyTorch and the GPU libraries on it. Modal builds it on a CPU and keeps it, so only
the first deploy is slow. All our image builds in the first session, with some aborted attempts, cost $0.59.

The last build step compares 16 packages with their pinned versions and stops the build when one has moved. The output
should contain `all 16 pinned versions are exact`. A deployed function costs nothing until you call it.

## 3. Download the model and upload the data

```bash
python -m kit fetch  --config configs/first-job-2b.yaml
python -m kit upload --config configs/first-job-2b.yaml
```

`fetch` starts a job that downloads Qwen3.5-2B, without a GPU, because a download doesn't need one. It prints an id
that starts with `fc-`, and three commands that watch, wait for or cancel the job. Our downloads of this model cost
about a cent.

`upload` reads every row first and names the line of the first bad one. It sends only the two files. Both steps write to
a Volume, a disk at Modal that keeps its files between jobs.

```text
2000 training rows, 997 validation rows
uploaded to data/first-job-2b on the Volume finetune-kit
```

## 4. Check the price

```bash
python -m kit train --config configs/first-job-2b.yaml --cap 3 --dry-run
```

This is the real output:

```text
2000 training rows, 997 validation rows
changed for the H100: train.group_by_length: True
changed for the H100: train.dataloader_workers: 4
changed for the H100: train.log_throughput: True
train first-job-2b: about 12 minutes, $1.17 (cap $3.00)
```

The estimate allows 1.5 seconds for each batch and six minutes for loading, compiling, evaluating and merging. The 1.5
seconds come from a 4B model with rows eight times as long, so this job may be cheaper. For two of our October runs the
formula is 13% and 8% too high.

`--cap` is the most that this job may cost. The kit refuses to start a job whose estimate is higher. It also turns the
cap into a stop time and ends a running job there. The prices are in `kit/settings.py`, read on 25 December 2026. Run
`modal billing rates` to see today's.

## 5. Train

Run the same command without `--dry-run`.

```bash
python -m kit train --config configs/first-job-2b.yaml --cap 3
```

It prints a job id. Watch the job with the first command below, or wait for its result with the second. You can close
the terminal, because the job doesn't depend on it.

```bash
modal app logs finetune-kit-train -f
python -m kit result fc-...
```

In the log, look for these lines in this order:

1. `train.jsonl: 2000 rows (0 over 256 tokens skipped)`. A skipped row doesn't train. If you see many, raise
   `max_seq_length`.
2. `trainable params: ...`. These are the weights of the LoRA adapter, the small part that learns.
3. A line with `loss` every 10 steps and one with `eval_loss` every 50. `eval_loss` is the one to watch. It should fall
   and then level off. [Read the results](/learn/read-results/) explains the curves.
4. `merged model → ...`. The adapter is now folded into the model.

The first step can take one to two minutes while the GPU code compiles. Ours took 111 and 143 seconds. Look also for a
message that should not be there: `falling back to its reference PyTorch implementation`. If you don't see it, the fast
GPU code is in use.

`result` prints the status, the final validation loss, the peak memory and the tokens per second.

## 6. Bring the model home

```bash
python -m kit download --config configs/first-job-2b.yaml
cd ../..
scripts/finetune/convert_mlx.sh .build/runs/first-job-2b/merged .build/runs/first-job-2b/mlx-4bit
"$(scripts/finetune/venv.sh)" training/first-model/score.py --model .build/runs/first-job-2b/mlx-4bit
```

The merged model is several gigabytes. For the adapter alone, add `--what adapter`. The other choices are `summary` and
`log`. The last command counts right answers on the tutorial's test questions, so now you can compare this 2B with the
0.6B model you trained on the Mac.

## 7. See the bill and stop everything

```bash
cd training/modal
python -m kit bill
```

This prints one line per attempt with its seconds and dollars, including the attempts that failed, and then Modal's own
total for the month. When the two differ, trust Modal's, though its meter can be some minutes behind.

To stop spending, use the command that fits:

| You want to | Command |
|---|---|
| Cancel one job | `python -m kit stop fc-...` |
| See what is running | `modal container list` |
| Remove the training app and everything it runs | `modal app stop finetune-kit-train` |
| Delete the disk with your data and models | `modal volume delete finetune-kit` |

The last command cannot be undone. Volumes are free up to 1 TiB a month, so you can also leave it.

## Train the public recipes

Build the data as [Meeting extract](/train/meeting-extract/) or [Dictation cleanup](/train/cleanup/) describes, and use
the recipe's own config.

```bash
python -m kit fetch  --config ../configs/meeting-extract-public.yaml
python -m kit upload --config ../configs/meeting-extract-public.yaml
python -m kit train  --config ../configs/meeting-extract-public.yaml --cap 5
```

The kit changes one important setting. The recipes load the model in 4-bit so that it fits a small card. An H100 has
room for full 16-bit weights, and every run we did there used them, so the kit sets `quantization: none`. It prints each
change and leaves your file alone.

With tens of thousands of rows, start from `configs/cleanup-public-packed-4b.yaml`, which has the settings of our own
4B. [How we made training faster](/train/speed/) explains them.

## Let an open model write targets

The cleanup recipe needs a typed version of each spoken passage. In October we had Qwen3.8-27B write 18,352 rows, on the
same kind of GPU. It is an open model under Apache-2.0, so there is no key and no price per word. You pay for the hour.

Build its image and download it. The model is 31 GB, and our download took under three minutes and cost two cents.

```bash
modal deploy -m kit.teacher
python -m kit fetch --teacher
```

Turn the passages from [step 3 of the cleanup recipe](/train/cleanup/#3-hold-some-meetings-back) into prompts, and send
them. Start with 20 rows and read the answers before you pay for all of them.

```bash
WORK=../../.build/public-data/cleanup-work
head -20 $WORK/train-passages.jsonl > $WORK/sample.jsonl
python teacher_rows.py ask $WORK/sample.jsonl $WORK/prompts.jsonl
python -m kit teach --rows $WORK/prompts.jsonl --cap 3
```

When the job has finished, collect the answers and join them to the passages.

```bash
python -m kit answers --rows $WORK/prompts.jsonl --out $WORK/answers.jsonl
python teacher_rows.py join $WORK/sample.jsonl $WORK/answers.jsonl $WORK/written.accepted.jsonl
```

`join` prints how many answers were missing, cut off or in the wrong format. Go on with
[step 5, the licence filter](/train/cleanup/#5-keep-only-the-licences-you-can-use). If you run `teach` again with the same file name, it
skips the rows that have an answer.

:::caution[Judge the teacher before you train on it]
A judge read 400 of the rows our teacher wrote and found 18% of them unusable. For one kind of prompt it was half. Every one of those can have a perfect format, so the format check will not save you. Read at least 50 answers beside their inputs.
:::

## What our jobs cost

These are list prices for single jobs in October and November 2026, when an H100 cost $0.001097 a second. On 25 December
2026 it cost $0.001192, which is 9% more.

| Job | Machine time | Cost |
|---|---|---|
| First smoke test: 20 steps of a 2B, then a merge | 16 minutes | $1.08 |
| 4B on 19,978 rows, before the speed work (round 9) | 87 minutes | $6.65 |
| 4B on 52,659 rows, after the speed work (round 10d) | 52 minutes | $3.99 |
| 2B on the same 52,659 rows | 27 minutes | $2.04 |
| Teacher: 18,352 rows of short rewrites, and 1,420 test answers | 33 minutes | $2.50 |
| Teacher: 8,263 rows of meetings and commands | 62 minutes | $4.76 |

Failed starts are part of the bill. Round 10d was interrupted once and resumed from its checkpoint, and both parts are
in the table. And before we had measured anything, our estimates were up to seven times too low, so run a small job
before you trust yours.

## When something goes wrong

**The status says `stopped at the spend cap`.** The checkpoints are on the Volume. Run the same command again with a new
cap, and training resumes from the last one. The kit saves a checkpoint at each evaluation, so work after the last
evaluation is repeated.

**The status says `refused: this run was started with other settings`.** You edited a config after a run had started.
Give `output_dir` a new name, and run `upload` again, because each run has its own data folder.

**The log says `CUDA out of memory`.** Halve `batch_size` and double `grad_accumulation_steps`. The model still sees the
same number of rows per step.

**The job sits in the queue.** Modal doesn't bill the wait, but the wait counts towards the stop time. If the job then
stops early, run the command again.

**The image build stops with `version drift`.** A package changed what it installs. Do not remove the check. Pin the
package that moved, in `kit/settings.py`.

**You want another GPU.** The image is compiled for the H100 and the H200 only. On an A100 and an L40S, our first
attempts stopped with `no kernel image`. The L40S also cost twice as much for the same work.
