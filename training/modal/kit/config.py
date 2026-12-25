"""Read a trainer config, check its data, and adapt it to an H100 container. Pure functions, no Modal and no torch."""
from __future__ import annotations

import copy
import json
from pathlib import Path, PurePosixPath

import yaml

from .settings import REPO, VOL

DATA_FILES = ("train.jsonl", "valid.jsonl")             # an allow-list: nothing else in the folder leaves your machine


def load(path: str | Path) -> dict:
    config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    missing = [key for key in ("base_model", "data_dir", "output_dir", "train") if not config.get(key)]
    if missing:
        raise SystemExit(f"{path}: missing {', '.join(missing)}")
    return config


def data_folder(config: dict, root: Path = REPO) -> Path:
    """The config's data_dir on this machine. A relative path starts at the repository root, as it does for the trainer."""
    return (root / Path(config["data_dir"]).expanduser()).resolve()


def run_name(config: dict) -> str:
    return PurePosixPath(config["output_dir"]).name


def for_h100(config: dict) -> tuple[dict, list[str]]:
    """The config with the settings that an H100 needs, and one line for each change. Your file is not modified.

    The rank, the learning rate, the epochs and the rows per step stay yours."""
    out = copy.deepcopy(config)
    train, changes = out["train"], []
    if str(out.get("quantization", "none")).lower() != "none":
        out["quantization"] = "none"
        changes.append("quantization: none (a 4B fits in 80 GB in bf16, and every run we did on an H100 used bf16)")
    wanted = {"dataloader_workers": 4, "log_throughput": True}
    if not train.get("packing"):
        # Qwen3.5's linear-attention kernels compile once for each new width. Few widths means few compiles.
        wanted = {"pad_multiple": 256, "group_by_length": True, **wanted}
    for key, value in wanted.items():
        if key not in train:
            train[key] = value
            changes.append(f"train.{key}: {value}")
    return out, changes


def for_container(config: dict) -> dict:
    """The same config with its two folders on the Volume. One data folder per run, so runs never share a file."""
    run = run_name(config)
    return {**config, "data_dir": f"{VOL}/data/{run}", "output_dir": f"{VOL}/runs/{run}"}


def check_data(folder: Path) -> dict:
    """Read both files, stop at the first row that the trainer cannot use, and count what is there."""
    report: dict = {}
    seen: dict[str, set[str]] = {}
    for name in DATA_FILES:
        path = folder / name
        if not path.exists():
            raise SystemExit(f"missing {path}")
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not lines:
            raise SystemExit(f"{path} has no rows")
        for number, line in enumerate(lines, 1):
            problem = row_problem(line)
            if problem:
                raise SystemExit(f"{path}, line {number}: {problem}")
        seen[name] = set(lines)
        report[name] = {"rows": len(lines), "chars": sum(map(len, lines))}
    report["valid_rows_also_in_train"] = len(seen["valid.jsonl"] & seen["train.jsonl"])
    return report


def row_problem(line: str) -> str | None:
    try:
        messages = json.loads(line)["messages"]
        roles = [message["role"] for message in messages]
        texts = [message["content"] for message in messages]
    except (ValueError, KeyError, TypeError):
        return 'needs {"messages": [{"role": ..., "content": ...}, ...]}'
    if len(roles) < 2 or roles[-1] != "assistant":
        return "the last message must be the assistant's answer"
    if not all(isinstance(text, str) and text.strip() for text in texts):
        return "every message needs text"
    return None
