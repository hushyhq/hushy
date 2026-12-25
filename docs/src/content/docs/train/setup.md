---
title: Set up
description: Choose where to train, on your Mac, your own NVIDIA GPU or a rented one, and install what that route needs.
---

You can train in three places. Whichever you choose, the data steps, the conversion and the tests run on a Mac.

| Route | Good for | You need | Cost |
|---|---|---|---|
| [Your Mac](#on-your-mac) | Learning, and small models. We trained adapters for a 0.6B and a 2B on an M4 Pro | Apple silicon | Nothing |
| [Your own NVIDIA GPU](#on-your-own-nvidia-gpu) | Many experiments with a 2B, or a 4B in 4-bit | Linux, 12 GB of GPU memory or more | Electricity |
| [A rented GPU](#on-a-rented-gpu) | A 4B in full precision, large datasets, a teacher model | A Modal account with a payment method | About $1 for a small job |

If you have never trained a model, start on the Mac with [your first model](/learn/first-model/). The training takes
three minutes, and the lesson teaches the words that the other pages use.

## On your Mac

Clone the repository. The training scripts use a Python 3.12 environment that `scripts/finetune/venv.sh` makes with
[uv](https://docs.astral.sh/uv/). It prints the path of that environment's Python and creates the environment on first
use, under `.build/finetune-venv`.

```bash
PY="$(scripts/finetune/venv.sh)"
```

`scripts/finetune/requirements-mlx.txt` pins the packages. That is enough for the first model.

The two recipes need two more things. First, check that the repository builds, because you will run your trained model
through the app's own code. [Build from source](/build/from-source/) shows how. Second, some data steps measure row
length with a tokenizer. Download the tokenizer files of `Qwen/Qwen3.5-4B` from Hugging Face into a folder, and point
`HUSHY_TOKENIZER_DIR` at it.

```bash
export HUSHY_TOKENIZER_DIR=/path/to/qwen3.5-tokenizer-folder
```

## On your own NVIDIA GPU

You need Linux and CUDA 12. We used Windows with WSL2 and an RTX 4070 SUPER with 12 GB. A 2B peaked at 7.5 GB there, and
a 4B in 4-bit at 9.5 GB.

Copy the repository, or at least `scripts/`, `training/` and your data folders, to the machine. Install PyTorch for your
CUDA version first, then the other packages.

```bash
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -r scripts/finetune/cuda/requirements.txt
```

The file lists two optional packages, `flash-linear-attention` and `causal-conv1d`. They speed up Qwen3.5's attention
layers. Without them the trainer still runs, on slower PyTorch code.

:::caution
On an H100 or another Hopper GPU, flash-linear-attention needs Triton 3.7.1 or later. PyTorch 2.11 installs 3.6.0. Run
`pip install --no-deps triton==3.7.1` last, because other packages move it back.
:::

The trainer is `scripts/finetune/cuda/train_cuda.py`. It takes one config file and reads `train.jsonl` and `valid.jsonl`
from the config's `data_dir`.

```bash
python scripts/finetune/cuda/train_cuda.py --config training/configs/cleanup-public.yaml
```

If the run is interrupted, run the same command again. It continues from the newest checkpoint.

## On a rented GPU

The kit in `training/modal/` runs the same trainer on an H100 at [Modal](https://modal.com). Install its two packages on
your own machine and sign in.

```bash
uv venv .build/modal-venv --python 3.12
source .build/modal-venv/bin/activate
uv pip install -r training/modal/requirements.txt
modal setup
```

Set a monthly budget on Modal's **Usage & Billing** page before you start a job. Then follow
[Train on a rented GPU](/train/modal/).

## Folders the scripts write

All outputs go under `.build/`, which git ignores.

| Folder | What goes there |
|---|---|
| `.build/first-model/` | The tutorial's data and adapter |
| `.build/public-data/meeting-extract/` | Corpora, staged rows and the training files for the meeting recipe |
| `.build/public-data/cleanup-public/` | The training files for the cleanup recipe |
| `.build/runs/` | Trainer output, one folder per config |

The data and training commands on these pages never touch your Hushy data folder.
