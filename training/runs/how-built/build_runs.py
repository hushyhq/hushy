#!/usr/bin/env python3
"""Build runs.csv and history.csv from the trainer's own files.

    python3 build_runs.py --summaries DIR --configs DIR [--configs DIR ...] --out ..

--summaries holds one folder for each run, with the train_summary.json that train_cuda.py wrote.
--configs holds the YAML files that started the runs. catalog.csv gives each run its plain name and its
scores, and nothing else is typed by hand. Only the columns named below are copied, so a path or a host
in the source files cannot reach the output. check_private.py checks the result.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCORES = {"q4": "public300_4bit", "q5": "public300_5bit", "q6": "public300_6bit", "q8": "public300_8bit", "bf16": "public300_bf16"}
BASES = {
    "Qwen/Qwen3.5-0.8B": "Qwen3.5-0.8B", "Qwen/Qwen3-1.7B": "Qwen3-1.7B", "Qwen/Qwen3.5-2B": "Qwen3.5-2B",
    "Qwen/Qwen3.5-4B": "Qwen3.5-4B", "google/gemma-4-E2B-it-qat-q4_0-unquantized": "Gemma 4 E2B",
    "runs/v4-qwen3.5-2b/merged": "Qwen3.5-2B (cleanup v4)",
}
GPUS = {"NVIDIA GeForce RTX 4070 SUPER": "RTX 4070 SUPER 12 GB", "NVIDIA H100 80GB HBM3": "H100 80 GB"}
# How the config names a run that the summary folder calls something else.
CONFIG_NAMES = {"smoke-v5.2-qwen3.5-4b-qlora": "v5.2-qwen3.5-4b-qlora-smoke"}
RUN_COLUMNS = [
    "run", "name", "group", "date", "base_model", "precision", "lora_rank", "lora_alpha", "learning_rate", "epochs_asked",
    "seed", "rows_per_update", "max_row_tokens", "train_set", "train_rows", "valid_set", "valid_rows", "steps_planned",
    "steps_run", "epochs_run", "minutes", "peak_memory_gb", "gpu", "best_valid_loss", "best_step", "best_epoch",
    "last_valid_loss", *SCORES.values(), "config", "note",
]
HISTORY_COLUMNS = ["run", "step", "epoch", "train_loss", "valid_loss", "learning_rate", "grad_norm"]


def settings(text: str) -> dict[str, str]:
    """Every `key: value` pair of a config, inline or indented. Our configs never repeat a key."""
    lines = [re.sub(r"(^|\s)#.*", "", line) for line in text.splitlines()]
    return {k: v.strip() for k, v in re.findall(r"(\w+):[ \t]*([^\s,{}]+)", "\n".join(lines))}


def short(value: float) -> str:
    return f"{value:.5g}"


def find_config(name: str, folders: list[Path]) -> dict[str, str]:
    for folder in folders:
        path = folder / f"{CONFIG_NAMES.get(name, name)}.yaml"
        if path.exists():
            return settings(path.read_text())
    raise SystemExit(f"no config for {name}")


def train_set(config: dict[str, str]) -> str:
    """The version of the training rows: ../data-p1-r4d becomes r4d, and the first set had no version."""
    return re.sub(r"^data-?(p1-)?", "", config["data_dir"].split("/")[-1]) or "v3"


def curve(log: list[dict]) -> list[dict]:
    """The log up to the closing totals. What follows them is not a new point: the trainer reloads the best
    checkpoint and measures it once more, and stamps that loss with the last step."""
    end = next(i for i, item in enumerate(log) if "train_runtime" in item)
    return [item for item in log[:end] if "loss" in item or "eval_loss" in item]


def build_run(entry: dict[str, str], summary: dict, config: dict[str, str], finished: datetime.date) -> dict[str, object]:
    evals = [h for h in curve(summary["log_history"]) if "eval_loss" in h]
    best, end = min(evals, key=lambda h: h["eval_loss"]), summary["log_history"][-1]
    rows_per_update = int(config["batch_size"]) * int(config["grad_accumulation_steps"])
    planned = int(config.get("max_steps", 0)) or math.ceil(math.ceil(summary["train_rows"] / rows_per_update) * float(config["epochs"]))
    if int(config["rank"]) != summary["rank"]:
        raise SystemExit(f"{entry['config']}: the config and the summary disagree on the rank")
    return {
        "run": entry["run"], "name": entry["name"], "group": entry["group"], "date": finished.isoformat(),
        "base_model": BASES[summary["base_model"]], "precision": "4-bit base" if summary["quantization"] == "4bit" else "bf16",
        "lora_rank": summary["rank"], "lora_alpha": config["alpha"], "learning_rate": short(float(config["learning_rate"])),
        "epochs_asked": config["epochs"], "seed": config["seed"], "rows_per_update": rows_per_update,
        "max_row_tokens": config["max_seq_length"], "train_set": train_set(config), "train_rows": summary["train_rows"],
        "valid_set": entry["valid_set"], "valid_rows": summary["valid_rows"], "steps_planned": planned, "steps_run": end["step"],
        "epochs_run": round(end["epoch"], 2), "minutes": summary["minutes"], "peak_memory_gb": summary["peak_mem_gb"],
        "gpu": GPUS[summary["gpu"]], "best_valid_loss": short(best["eval_loss"]), "best_step": best["step"],
        "best_epoch": round(best["epoch"], 2), "last_valid_loss": short(evals[-1]["eval_loss"]),
        **{column: entry[key] for key, column in SCORES.items()}, "note": entry["note"], "config": entry["config"],
    }


def build_history(run: str, log: list[dict]) -> list[dict[str, object]]:
    """One row for each step the trainer logged. A step can hold a training loss, a validation loss or both."""
    steps: dict[int, dict[str, object]] = {}
    for item in curve(log):
        old = steps.get(item["step"], {"run": run, "step": item["step"], "epoch": round(item["epoch"], 4)})
        names = {"loss": "train_loss", "eval_loss": "valid_loss", "learning_rate": "learning_rate", "grad_norm": "grad_norm"}
        steps[item["step"]] = {**old, **{new: short(item[key]) for key, new in names.items() if key in item}}
    return [steps[step] for step in sorted(steps)]


def write(path: Path, columns: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as f:
        out = csv.DictWriter(f, columns, lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--summaries", type=Path, required=True)
    parser.add_argument("--configs", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, default=HERE.parent)
    args = parser.parse_args()

    with (HERE / "catalog.csv").open(newline="") as f:
        catalog = list(csv.DictReader(f))
    found = {p.parent.name for p in args.summaries.glob("*/train_summary.json")}
    if found != {entry["config"] for entry in catalog}:
        raise SystemExit(f"catalog.csv and the summaries differ: {found ^ {entry['config'] for entry in catalog}}")

    runs, history = [], []
    for entry in catalog:
        path = args.summaries / entry["config"] / "train_summary.json"
        summary = json.loads(path.read_text())
        # The trainer writes this file last, so its date is the day the run finished.
        finished = datetime.datetime.fromtimestamp(path.stat().st_mtime)
        runs.append((finished, build_run(entry, summary, find_config(entry["config"], args.configs), finished.date())))
        history.extend(build_history(entry["run"], summary["log_history"]))
    runs.sort(key=lambda pair: pair[0])
    order = {run["run"]: i for i, (_, run) in enumerate(runs)}
    write(args.out / "runs.csv", RUN_COLUMNS, [run for _, run in runs])
    write(args.out / "history.csv", HISTORY_COLUMNS, sorted(history, key=lambda h: order[h["run"]]))
    print(f"{len(runs)} runs, {len(history)} logged steps")


if __name__ == "__main__":
    main()
