"""The commands you type. Run them from training/modal; each one does one step.

    python -m kit fetch    --config C            download the base model to the Volume (CPU)
    python -m kit upload   --config C            check the data and copy it to the Volume
    python -m kit train    --config C --cap 5    print the estimate, then start training (add --dry-run to only look)
    python -m kit result   CALL_ID               wait for a job and print what it returned
    python -m kit download --config C            copy the merged model to this machine
    python -m kit stop     CALL_ID               cancel a job now
    python -m kit bill                           what each job cost, and Modal's own total

    python -m kit fetch    --teacher             download the 27B teacher
    python -m kit teach    --rows F --cap 5      let the teacher answer a file of prompts
    python -m kit answers  --rows F --out O      copy the answers to this machine
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import modal
import yaml

from . import config as cfg
from . import money
from .settings import REPO, TEACHER_APP, TEACHER_MACHINE, TEACHER_MODEL, TRAIN_APP, TRAIN_MACHINE, VOLUME

PARTS = {"merged": "merged", "adapter": "adapter", "summary": "train_summary.json", "log": "train.log"}


def volume() -> modal.Volume:
    return modal.Volume.from_name(VOLUME, create_if_missing=True)


def spawn(app: str, function: str, *args) -> None:
    """Start a deployed function. It keeps running when this terminal closes."""
    call = modal.Function.from_name(app, function).spawn(*args)
    print(f"started {call.object_id}\n  watch:  modal app logs {app} -f\n  wait:   python -m kit result {call.object_id}\n"
          f"  cancel: python -m kit stop {call.object_id}")


def fetch(args: argparse.Namespace) -> None:
    if args.teacher:
        spawn(TEACHER_APP, "fetch", TEACHER_MODEL)
    elif args.config:
        spawn(TRAIN_APP, "fetch", cfg.load(args.config)["base_model"])
    else:
        sys.exit("give --config C or --teacher")


def upload(args: argparse.Namespace) -> None:
    config = cfg.load(args.config)
    folder = cfg.data_folder(config)
    print_data(cfg.check_data(folder))
    target = f"data/{cfg.run_name(config)}"
    with volume().batch_upload(force=True) as batch:
        for name in cfg.DATA_FILES:
            batch.put_file(str(folder / name), f"{target}/{name}")
    print(f"uploaded to {target} on the Volume {VOLUME}")


def print_data(data: dict) -> None:
    print(f"{data['train.jsonl']['rows']} training rows, {data['valid.jsonl']['rows']} validation rows")
    if data["valid_rows_also_in_train"]:
        print(f"warning: {data['valid_rows_also_in_train']} validation rows are also training rows, so the validation loss will look too good")


def train(args: argparse.Namespace) -> None:
    config = cfg.load(args.config)
    data = cfg.check_data(cfg.data_folder(config))
    print_data(data)
    config, changes = cfg.for_h100(config)
    for change in changes:
        print(f"changed for the H100: {change}")
    size = data["train.jsonl"]
    deadline = money.approve(TRAIN_MACHINE, money.train_seconds(config, size["rows"], size["chars"]), args.cap, f"train {cfg.run_name(config)}")
    if not args.dry_run:
        spawn(TRAIN_APP, "train", yaml.safe_dump(cfg.for_container(config), sort_keys=False), deadline)


def teach(args: argparse.Namespace) -> None:
    rows = check_prompts(args.rows)
    deadline = money.approve(TEACHER_MACHINE, money.teacher_seconds(rows), args.cap, f"teach {rows} rows")
    if args.dry_run:
        return
    with volume().batch_upload(force=True) as batch:
        batch.put_file(str(args.rows), f"teacher/in/{args.rows.name}")
    spawn(TEACHER_APP, "teach", args.rows.name, deadline)


def check_prompts(path: Path) -> int:
    ids = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if not all(isinstance(row.get(key), str) and row[key] for key in ("id", "system", "user")):
            sys.exit(f"{path}, line {number}: needs id, system and user, each with text")
        if row["id"] in ids:
            sys.exit(f"{path}, line {number}: the id {row['id']!r} is used twice")
        ids.add(row["id"])
    if not ids:
        sys.exit(f"{path} has no rows")
    return len(ids)


def answers(args: argparse.Namespace) -> None:
    copy_from_volume(f"teacher/out/{args.rows.name}", args.out)


def download(args: argparse.Namespace) -> None:
    """Copies to the config's own output_dir, so the conversion and scoring steps find the files where they expect them."""
    config = cfg.load(args.config)
    remote = f"runs/{cfg.run_name(config)}/{PARTS[args.what]}"
    target = REPO / config["output_dir"] / PARTS[args.what]
    if args.what in ("summary", "log"):
        copy_from_volume(remote, target)
        return
    files = [entry.path for entry in volume().listdir(remote, recursive=True) if entry.type == modal.volume.FileEntryType.FILE]
    for path in files:
        copy_from_volume(path, target / Path(path).relative_to(remote))


def copy_from_volume(remote: str, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    with part.open("wb") as handle:
        volume().read_file_into_fileobj(remote, handle)
    part.replace(target)
    print(f"{target} ({target.stat().st_size / 2**20:,.1f} MiB)")


def result(args: argparse.Namespace) -> None:
    print(json.dumps(modal.FunctionCall.from_id(args.call_id).get(), indent=2))


def stop(args: argparse.Namespace) -> None:
    modal.FunctionCall.from_id(args.call_id).cancel(terminate_containers=True)
    print(f"cancelled {args.call_id}. The last checkpoint is on the Volume. Run `modal container list` to check that nothing is left.")


def bill(args: argparse.Namespace) -> None:
    disk = volume()
    total = 0.0
    try:
        records = sorted(disk.listdir("usage"), key=lambda entry: entry.path)
    except modal.exception.NotFoundError:
        records = []
    for entry in records:
        row = json.loads(b"".join(disk.read_file(entry.path)))
        total += row["usd"]
        print(f"{row['at']}  ${row['usd']:7.4f}  {row['seconds']:6d} s  {row['gpu']:5s}  {row['job']}{'' if row['ok'] else '  (did not finish)'}")
    print(f"the kit's own estimate for these jobs: ${total:.2f}. It leaves out image builds.\n\nModal's meter for this month:", flush=True)
    subprocess.run([sys.executable, "-m", "modal", "billing", "summary"], check=False)


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="python -m kit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = top.add_subparsers(dest="command", required=True)

    def add(name: str, function, *options: str) -> argparse.ArgumentParser:
        command = commands.add_parser(name)
        command.set_defaults(run=function)
        if "config" in options:
            command.add_argument("--config", type=Path, required=True)
        if "rows" in options:
            command.add_argument("--rows", type=Path, required=True)
        if "cap" in options:
            command.add_argument("--cap", type=float, required=True, help="the most that this job may cost, in dollars")
            command.add_argument("--dry-run", action="store_true", help="print the estimate and stop")
        if "call" in options:
            command.add_argument("call_id")
        return command

    fetcher = add("fetch", fetch)
    fetcher.add_argument("--config", type=Path)
    fetcher.add_argument("--teacher", action="store_true")
    add("upload", upload, "config")
    add("train", train, "config", "cap")
    add("result", result, "call")
    add("download", download, "config").add_argument("--what", choices=PARTS, default="merged")
    add("stop", stop, "call")
    add("bill", bill)
    add("teach", teach, "rows", "cap")
    add("answers", answers, "rows").add_argument("--out", type=Path, required=True)
    return top


def main(argv: list[str] | None = None) -> None:
    args = parser().parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
