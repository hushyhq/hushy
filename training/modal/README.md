# Train on a rented GPU with Modal

This folder runs the repository's own trainer, `scripts/finetune/cuda/train_cuda.py`, on an H100 from
[Modal](https://modal.com), and serves an open 27B model that writes training targets. You pay by the second.

The step-by-step guide is at https://docs.tryhushy.com/train/modal/.

| File | What it does |
|---|---|
| `kit/__main__.py` | The commands: `fetch`, `upload`, `train`, `result`, `download`, `stop`, `bill`, `teach`, `answers` |
| `kit/settings.py` | Names, prices, machine sizes and package versions |
| `kit/money.py` | The estimate and the spend cap |
| `kit/config.py` | Checks your data and adapts a trainer config to the H100 |
| `kit/images.py` | The two container images |
| `kit/train.py` | The training app: download, train, merge |
| `kit/teacher.py` | The teacher app: vLLM and Qwen3.8-27B |
| `kit/remote.py` | Helpers that run in the container: saving, logging, the usage records |
| `teacher_rows.py` | Turns cleanup passages into teacher prompts, and answers into training pairs |
| `configs/first-job-2b.yaml` | A first job on the tutorial data |
| `configs/cleanup-public-packed-4b.yaml` | The public cleanup recipe with the speed settings of our October 4B |

The two public recipes in `training/configs/` also work as input.

## Tests

The tests need no GPU and no Modal account, and they do not contact Modal.

```bash
pip install -r training/modal/requirements.txt
python -m unittest discover -s training/modal/tests
```

## What has run and what has not

The jobs that this kit is made from ran on Modal in October and November 2026: a smoke test, five speed probes,
13 supervised training runs in October, and three labelling sessions. For publication we took out the parts tied to our own machines and
data, put the rest behind one command line and made the spend cap also stop a running job. This published version has
not run on Modal. We tested it on a Mac: the unit tests here, and all four configs through the real trainer and merge
script on the CPU, with a two-layer model. The packed config ran there without its two GPU-only kernels.
