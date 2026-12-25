#!/usr/bin/env python3
"""Look through the 74 training runs in runs.csv and history.csv. Python 3.9 or later, nothing to install.

    python3 explore.py list                                   every run, oldest first
    python3 explore.py list --where train_set=r4d --sort best_valid_loss
    python3 explore.py show 2b-lr2e-4-s7                      everything recorded about one run
    python3 explore.py curve 2b-4ep-s7                        one run, each time its validation loss was checked
    python3 explore.py compare 2b-lr2e-4-s7 2b-4ep-s7         draw curves in the terminal
    python3 explore.py compare 2b-lr2e-4-s7 2b-4ep-s7 --svg curves.svg
    python3 explore.py seeds --score public300_bf16           runs that differ only in the seed
    python3 explore.py loss-vs-score --where base_model=Qwen3.5-2B
"""

from __future__ import annotations

import argparse
import csv
import html
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEASURES = ["valid_loss", "train_loss", "learning_rate", "grad_norm"]
SCORES = [f"public300_{bits}" for bits in ("4bit", "5bit", "6bit", "8bit", "bf16")]
DEFAULT_COLUMNS = ["run", "base_model", "learning_rate", "epochs_asked", "seed", "train_rows", "best_valid_loss", "best_step", "public300_4bit", "public300_bf16"]
# Two runs belong to one seed group when all of these are equal.
RECIPE = ["base_model", "precision", "lora_rank", "learning_rate", "epochs_asked", "train_set", "max_row_tokens"]
MARKS, COLOURS = "ox+*#%", ["#2a78d6", "#c9501c", "#5b8a3a", "#6b4fb3", "#a2791b", "#444444"]
WIDTH, HEIGHT = 72, 18


def load(name: str) -> list[dict[str, str]]:
    with (HERE / name).open(newline="") as f:
        return list(csv.DictReader(f))


def with_derived(run: dict[str, str]) -> dict[str, str]:
    """Add the columns that follow from the recorded ones."""
    asked, done, minutes = int(run["steps_planned"]), int(run["steps_run"]), float(run["minutes"])
    left = asked - done
    return {**run, "steps_per_minute": f"{done / minutes:.1f}", "steps_left": str(left), "minutes_saved": f"{left * minutes / done:.0f}"}


def load_runs() -> list[dict[str, str]]:
    return [with_derived(run) for run in load("runs.csv")]


def select(runs: list[dict[str, str]], conditions: list[str]) -> list[dict[str, str]]:
    for condition in conditions:
        column, _, value = condition.partition("=")
        if column not in runs[0]:
            raise SystemExit(f"there is no column {column!r}. The columns are: {', '.join(runs[0])}")
        runs = [run for run in runs if run[column] == value]
        if not runs:
            raise SystemExit(f"no run has {condition}")
    return runs


def number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def ordered(runs: list[dict[str, str]], column: str, descending: bool) -> list[dict[str, str]]:
    """Sort by a column, as numbers where it holds numbers. Runs without a value come last."""
    if column not in runs[0]:
        raise SystemExit(f"there is no column {column!r}. The columns are: {', '.join(runs[0])}")
    known = [run for run in runs if run[column]]
    numeric = all(number(run[column]) is not None for run in known)
    known.sort(key=lambda run: float(run[column]) if numeric else run[column], reverse=descending)
    return known + [run for run in runs if not run[column]]


def table(columns: list[str], rows: list[list[str]]) -> str:
    widths = [max(len(row[i]) for row in [columns, *rows]) for i in range(len(columns))]
    numeric = [all(number(row[i]) is not None for row in rows if row[i]) for i in range(len(columns))]
    line = lambda row: "  ".join(c.rjust(w) if n else c.ljust(w) for c, w, n in zip(row, widths, numeric)).rstrip()  # noqa: E731
    return "\n".join([line(columns), "  ".join("-" * w for w in widths), *map(line, rows)])


def pick(runs: list[dict[str, str]], names: list[str]) -> list[dict[str, str]]:
    by_name = {run["run"]: run for run in runs}
    for name in names:
        if name not in by_name:
            near = [n for n in by_name if name in n]
            raise SystemExit(f"there is no run {name!r}." + (f" Did you mean: {', '.join(near)}?" if near else " Try: explore.py list"))
    return [by_name[name] for name in names]


def points(history: list[dict[str, str]], run: str, measure: str) -> list[tuple[int, float]]:
    return [(int(h["step"]), float(h[measure])) for h in history if h["run"] == run and h[measure]]


def scale(curves: list[list[tuple[int, float]]]) -> tuple[int, float, float]:
    values = [value for curve in curves for _, value in curve]
    low, high = min(values), max(values)
    pad = (high - low) * 0.05 or abs(high) * 0.05 or 1.0
    return max(step for curve in curves for step, _ in curve), max(0.0, low - pad), high + pad


def draw_text(names: list[str], curves: list[list[tuple[int, float]]]) -> str:
    last, low, high = scale(curves)
    grid = [[" "] * WIDTH for _ in range(HEIGHT)]
    for mark, curve in zip(MARKS, curves):
        for step, value in curve:
            x, y = round(step / last * (WIDTH - 1)), round((high - value) / (high - low) * (HEIGHT - 1))
            grid[y][x] = mark
    labels = {0: f"{high:.4g}", HEIGHT // 2: f"{(high + low) / 2:.4g}", HEIGHT - 1: f"{low:.4g}"}
    lines = [f"{labels.get(i, ''):>10} |{''.join(row).rstrip()}" for i, row in enumerate(grid)]
    axis = f"{'':>10} +{'-' * WIDTH}\n{'':>12}0{'step ' + str(last):>{WIDTH - 1}}"
    return "\n".join([*lines, axis, *(f"{'':>12}{mark} {name}" for mark, name in zip(MARKS, names))])


def draw_svg(names: list[str], curves: list[list[tuple[int, float]]], measure: str) -> str:
    last, low, high = scale(curves)
    left, top, wide, tall = 70, 40, 600, 320
    at = lambda step, value: (left + step / last * wide, top + (high - value) / (high - low) * tall)  # noqa: E731
    parts = [f'<text x="{left}" y="22" font-weight="bold">{measure.replace("_", " ")} by training step</text>']
    for i in range(5):
        value = low + (high - low) * i / 4
        y = at(0, value)[1]
        parts.append(f'<line x1="{left}" x2="{left + wide}" y1="{y:.1f}" y2="{y:.1f}" stroke="#ddd"/><text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end">{value:.3g}</text>')
        parts.append(f'<text x="{left + wide * i / 4}" y="{top + tall + 20}" text-anchor="middle">{round(last * i / 4)}</text>')
    for i, (name, curve) in enumerate(zip(names, curves)):
        colour, path = COLOURS[i], " ".join(f"{x:.1f},{y:.1f}" for x, y in (at(*p) for p in curve))
        y = top + tall + 44 + 20 * i
        parts.append(f'<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="2"/>')
        parts.append(f'<rect x="{left}" y="{y - 10}" width="12" height="12" fill="{colour}"/><text x="{left + 20}" y="{y}">{html.escape(name)}</text>')
    size = f"{left + wide + 30} {top + tall + 50 + 20 * len(names)}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size}" font-family="sans-serif" font-size="13"><rect width="100%" height="100%" fill="white"/>{"".join(parts)}</svg>\n'


def seed_groups(runs: list[dict[str, str]], score: str) -> list[tuple[list[dict[str, str]], list[int]]]:
    groups: dict[tuple[str, ...], list[dict[str, str]]] = {}
    for run in runs:
        if run[score]:
            groups.setdefault(tuple(run[column] for column in RECIPE), []).append(run)
    several = [sorted(group, key=lambda run: int(run["seed"])) for group in groups.values() if len(group) > 1]
    return [(group, [int(run[score]) for run in group]) for group in several]


def ranks(values: list[float]) -> list[float]:
    """The place of each value in the sorted list. Equal values share the middle place."""
    order = sorted(values)
    return [order.index(v) + (order.count(v) - 1) / 2 for v in values]


def rank_agreement(first: list[float], second: list[float]) -> float:
    """1 when both lists put the runs in one order, 0 when the orders are unrelated, -1 when they are opposite."""
    a, b = ranks(first), ranks(second)
    mean_a, mean_b = statistics.fmean(a), statistics.fmean(b)
    shared = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
    return shared / math.sqrt(sum((x - mean_a) ** 2 for x in a) * sum((y - mean_b) ** 2 for y in b))


def do_list(args: argparse.Namespace) -> None:
    runs = select(load_runs(), args.where)
    if args.sort:
        runs = ordered(runs, args.sort, args.desc)
    columns = args.columns.split(",") if args.columns else DEFAULT_COLUMNS + ([args.sort] if args.sort and args.sort not in DEFAULT_COLUMNS else [])
    missing = [column for column in columns if column not in runs[0]]
    if missing:
        raise SystemExit(f"there is no column {missing[0]!r}. The columns are: {', '.join(runs[0])}")
    print(table(columns, [[run[column] for column in columns] for run in runs]))
    print(f"\n{len(runs)} runs")


def do_show(args: argparse.Namespace) -> None:
    for column, value in pick(load_runs(), [args.run])[0].items():
        print(f"{column:>18}  {value or '(not recorded)'}")


def do_curve(args: argparse.Namespace) -> None:
    pick(load_runs(), [args.run])
    history = [h for h in load("history.csv") if h["run"] == args.run]
    rows, before = [], None
    for i, h in enumerate(history):
        if not h["valid_loss"]:
            continue
        # The trainer logs the training loss every 10 steps and checks the validation loss on its own schedule.
        near = next((x for x in reversed(history[: i + 1]) if x["train_loss"]), None)
        change = f"{(float(h['valid_loss']) / before - 1) * 100:+.0f}%" if before else ""
        rows.append([h["step"], f"{float(h['epoch']):.2f}", h["valid_loss"], change, near["train_loss"] if near else "", near["learning_rate"] if near else ""])
        before = float(h["valid_loss"])
    print(table(["step", "epoch", "valid_loss", "change", "train_loss", "learning_rate"], rows))


def do_compare(args: argparse.Namespace) -> None:
    if len(args.runs) > len(MARKS):
        raise SystemExit(f"compare up to {len(MARKS)} runs at once")
    runs, history = pick(load_runs(), args.runs), load("history.csv")
    curves = [points(history, run["run"], args.measure) for run in runs]
    empty = [run["run"] for run, curve in zip(runs, curves) if not curve]
    if empty:
        raise SystemExit(f"{empty[0]} has no {args.measure}")
    names = [f"{run['run']}: {run['name']}" for run in runs]
    print(f"{args.measure} by training step\n\n{draw_text(names, curves)}\n")
    columns = ["run", "best_valid_loss", "best_step", "best_epoch", "steps_run", "steps_planned", "minutes", "public300_4bit", "public300_bf16"]
    print(table(columns, [[run[column] for column in columns] for run in runs]))
    if args.measure == "valid_loss" and len({run["valid_set"] for run in runs}) > 1:
        print("\nThese runs were checked on different validation rows. Compare the shapes, not the heights.")
    if args.svg:
        args.svg.write_text(draw_svg(names, curves, args.measure))
        print(f"\nwrote {args.svg}")


def do_seeds(args: argparse.Namespace) -> None:
    groups = seed_groups(select(load_runs(), args.where), args.score)
    if not groups:
        raise SystemExit(f"no two of these runs differ only in the seed and have a {args.score}")
    rows = []
    for group, scores in groups:
        first = group[0]
        recipe = f"{first['base_model']}, rows {first['train_set']}, {first['learning_rate']}, {first['epochs_asked']} epochs"
        rows.append([recipe, " ".join(map(str, scores)), str(max(scores) - min(scores)), f"{statistics.fmean(scores):.1f}", f"{statistics.stdev(scores):.1f}"])
    print(f"{args.score}, runs that differ only in the seed\n\n" + table(["recipe", "scores", "range", "mean", "standard deviation"], rows))


def do_loss_vs_score(args: argparse.Namespace) -> None:
    runs = [run for run in select(load_runs(), args.where) if run[args.score]]
    if not args.any_rows:
        runs = [run for run in runs if run["valid_set"] == args.valid_set]
    if len(runs) < 3:
        raise SystemExit("fewer than three of these runs have that score")
    runs = ordered(runs, "best_valid_loss", False)
    places = ranks([-float(run[args.score]) for run in runs])
    print(table(["loss place", "run", "best_valid_loss", args.score, "score place"], [[str(i + 1), run["run"], run["best_valid_loss"], run[args.score], f"{p + 1:g}"] for i, (run, p) in enumerate(zip(runs, places))]))
    agreement = rank_agreement([-float(run["best_valid_loss"]) for run in runs], [float(run[args.score]) for run in runs])
    print(f"\n{len(runs)} runs. Rank agreement between a low loss and a high score: {agreement:.2f}\n(1 is the same order, 0 is no relation, -1 is the opposite order)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, action, help_text: str) -> argparse.ArgumentParser:  # noqa: ANN001
        command = commands.add_parser(name, help=help_text)
        command.set_defaults(action=action)
        return command

    def add_where(command: argparse.ArgumentParser) -> None:
        command.add_argument("--where", action="append", default=[], metavar="COLUMN=VALUE", help="keep the runs with this value. Repeat it to narrow further")

    command = add("list", do_list, "list runs")
    add_where(command)
    command.add_argument("--sort", metavar="COLUMN")
    command.add_argument("--desc", action="store_true", help="largest first")
    command.add_argument("--columns", metavar="A,B,C", help="also: steps_per_minute, steps_left, minutes_saved, which are worked out")
    add("show", do_show, "everything about one run").add_argument("run")
    add("curve", do_curve, "each validation check of one run").add_argument("run")
    command = add("compare", do_compare, "draw the curves of some runs")
    command.add_argument("runs", nargs="+")
    command.add_argument("--measure", choices=MEASURES, default="valid_loss")
    command.add_argument("--svg", type=Path, metavar="FILE", help="write the drawing to a file too")
    command = add("seeds", do_seeds, "how much the score moves when only the seed changes")
    add_where(command)
    command.add_argument("--score", choices=SCORES, default="public300_4bit")
    command = add("loss-vs-score", do_loss_vs_score, "does the loss put the runs in the order of their scores?")
    add_where(command)
    command.add_argument("--score", choices=SCORES, default="public300_bf16")
    command.add_argument("--valid-set", default="oct", help="only runs that were checked on these validation rows (default: oct)")
    command.add_argument("--any-rows", action="store_true", help="ignore which validation rows were used")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    try:
        args.action(args)
    except BrokenPipeError:  # the reader closed the pipe, as `| head` does
        sys.stderr.close()


if __name__ == "__main__":
    main()
