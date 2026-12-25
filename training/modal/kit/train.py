"""The training app: download a base model, train a LoRA with scripts/finetune/cuda/train_cuda.py, merge it.

    modal deploy -m kit.train        # from training/modal; then use `python -m kit`

The app is deployed, and jobs start with `.spawn()`. A spawned job does not depend on your terminal. Two of our
`modal run --detach` jobs were cancelled when the laptop lost its connection.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import modal

from .images import fetch_image, train_image
from .remote import OutOfTime, download_model, recorded, run_logged, saved_often
from .settings import CODE, FETCH_MACHINE, TRAIN_APP, TRAIN_MACHINE, VOL, VOLUME

app = modal.App(TRAIN_APP)
volume = modal.Volume.from_name(VOLUME, create_if_missing=True)

# Compiled kernels go to the container's own disk. The Volume is a network disk.
TRAIN_ENV = {"PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True", "TOKENIZERS_PARALLELISM": "false",
             "TRITON_CACHE_DIR": "/tmp/triton", "TORCHINDUCTOR_CACHE_DIR": "/tmp/inductor", "XDG_CACHE_HOME": "/tmp/cache"}
MERGED_MARK = "hushy-finetune.json"                     # merge.py writes this file last, so it means "finished"


@app.function(image=fetch_image(), volumes={VOL: volume}, timeout=1800, retries=1, **FETCH_MACHINE.for_modal())
def fetch(repo: str) -> dict:
    return download_model(volume, repo, FETCH_MACHINE)


@app.function(image=train_image(), volumes={VOL: volume}, timeout=3 * 3600, retries=1, **TRAIN_MACHINE.for_modal())
def train(config_yaml: str, deadline: float) -> dict:
    """Train and merge one config. Safe to call again: it resumes from the newest checkpoint and skips finished stages."""
    import yaml

    volume.reload()
    config = yaml.safe_load(config_yaml)
    out = Path(config["output_dir"])
    if (out / "merged" / MERGED_MARK).exists():
        return {"run": out.name, "status": "already finished"}
    config_path = out / "config.yaml"
    if config_path.exists() and config_path.read_text() != config_yaml:
        return {"run": out.name, "status": "refused: this run was started with other settings; change output_dir in your config"}
    out.mkdir(parents=True, exist_ok=True)
    config_path.write_text(config_yaml)
    log = out / "train.log"
    with saved_often(volume), recorded(f"train {out.name}", TRAIN_MACHINE):
        try:
            if not (out / "adapter" / "adapter_model.safetensors").exists():
                run_logged([sys.executable, "train_cuda.py", "--config", str(config_path)], CODE, log, deadline, TRAIN_ENV)
            shutil.rmtree(out / "merged", ignore_errors=True)     # half a merge from an interrupted attempt
            run_logged([sys.executable, "merge.py", "--config", str(config_path)], CODE, log, deadline, TRAIN_ENV)
        except OutOfTime:                                         # returned and not raised: Modal would retry an error
            return {"run": out.name, "status": "stopped at the spend cap; run the same command again to resume"}
        shutil.rmtree(out / "checkpoints", ignore_errors=True)
    return {"run": out.name, "status": "finished", **headline(json.loads((out / "train_summary.json").read_text()))}


def headline(summary: dict) -> dict:
    keys = ("train_rows", "valid_rows", "minutes", "final_eval_loss", "peak_mem_gb", "gpu", "throughput")
    return {key: summary.get(key) for key in keys}
