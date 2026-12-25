#!/usr/bin/env python3
"""Turn the raw logs of our H100 speed probes (26 October 2026) into training/runs/h100-probes.json.

    python3 training/runs/h100-probes.py --logs <folder with probe*-2026-10-26.log>

The raw logs are job output with account details in them, so only this summary is public. The script copies numbers out
of the logs and takes names, settings and findings from PHASES below. It never copies log text.

Speeds come from the trainer's own log lines, one for every 10 steps, after the first 10 steps. A profiler ran inside
three phases. The summary line that the probe printed at the time took a median over lines that the profiler had slowed
down. This script leaves those lines out, and keeps the old figure as `tokens_per_second_first_reported`.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

DAY = "2026-10-26"
PEAK = {"H100": 989, "L40S": 362, "A100 80GB": 312}             # teraflops in bf16, without sparsity (NVIDIA data sheets)
# US dollars a second on Modal that day: the GPU, 8 CPU cores at $0.0000131 and 32 GiB of memory at $0.00000222.
PRICE = {gpu: rate + 8 * 0.0000131 + 32 * 0.00000222 for gpu, rate in {"H100": 0.001097, "L40S": 0.000542, "A100 80GB": 0.000694}.items()}
LAYER_WEIGHTS = 3.57e9                                          # weights in the 32 layers of Qwen3.5-4B
OPS_PER_TOKEN = 4 * LAYER_WEIGHTS                               # what `tflops_4n` counts: 2 forward, 2 back

P8 = {"pack_tokens": 8192, "packs_per_step": 2, "gradient_checkpointing": False}
FUSED = {**P8, "liger": True, "lora_dropout": 0.0}
LEAN = {**FUSED, "lora_lean": True}


def phase(log: str, key: str, name: str, verdict: str, finding: str, settings: dict, **more) -> dict:  # noqa: ANN003
    return {"log": log, "key": key, "id": more.pop("id", key), "name": name, "verdict": verdict, "finding": finding,
            "settings": settings, "gpu": "H100", **more}


PHASES = [
    phase("probe4b", "p1-pack16-gc", "Pack the rows, with FlashAttention", "kept",
          "Rows lie end to end, so almost no work goes to padding. Every step has the same shape, so no kernel is compiled again. The step before is a full run, so the size of this gain is rough.",
          {"pack_tokens": 16384, "packs_per_step": 1, "gradient_checkpointing": True, "liger": False, "lora_dropout": 0.05}, id="pack"),
    phase("probe4b", "p2-pack8-nogc", "Stop computing results twice", "kept",
          "Gradient checkpointing is off. The GPU keeps the results of each layer in place of working them out again. Memory goes from 22 to 72 GB, so the packs had to get narrower.",
          {**P8, "liger": False, "lora_dropout": 0.05}, id="keep-results", profiled=(24, 25)),
    phase("probe4b", "p3-pack8-liger", "Fused kernels", "kept",
          "Liger does several small operations in one trip to memory. It also keeps fewer results, so memory falls.",
          {**P8, "liger": True, "lora_dropout": 0.05}, id="fused"),
    phase("probe4b", "p4-pack8-liger-nodrop", "No LoRA dropout", "kept",
          "Dropout made a changed copy of the input of every LoRA table. Without it there is no copy to write or keep.",
          FUSED, id="no-dropout"),
    phase("probe5", "nocast", "Leave LoRA's inputs in 16 bits", "kept",
          "The library turned each LoRA input into 32 bits, and the next operation turned it straight back. The result is the same without the detour.",
          {**FUSED, "lora_input_cast": False}, id="no-conversion"),
    phase("probe5", "lean", "Add LoRA's correction in one operation", "kept",
          "One kernel multiplies and adds, where there were several. The gain over the step before is too small for one run to prove.",
          LEAN, id="lean", profiled=(20, 21)),
    phase("probe5", "pack10x2", "Wider packs", "kept",
          "The memory we saved pays for 10,240 tokens in a pack. A step takes longer and does more. This is the setting we trained with.",
          {**LEAN, "pack_tokens": 10240}, id="wider"),

    phase("probe5", "p4", "No LoRA dropout, run again", "repeat",
          "The settings of an earlier phase in a new container, 5% slower than the first time. Treat smaller gaps as luck.",
          FUSED, id="no-dropout-again", profiled=(20, 21)),
    phase("probe4b", "p0-r9", "The starting point, for 20 steps only", "misleading",
          "Nearly every batch had a new width, so the clock mostly measured compiling. The full run did three times as well.",
          {"padded_to_multiple_of": 256, "rows_per_step": 16, "gradient_checkpointing": True, "liger": False, "lora_dropout": 0.05},
          id="start-short", warm=0),
    phase("probe4b", "p5-pack16-liger-nodrop", "One pack of 16,384", "out of memory",
          "It needed more than the 79 GB on the card.", {**FUSED, "pack_tokens": 16384, "packs_per_step": 1}, id="pack-16k"),
    phase("probe4b", "p6-pack16-liger-gc4", "One pack of 16,384, every fourth layer computed twice", "out of memory",
          "Recomputing a quarter of the layers did not save enough.",
          {**FUSED, "pack_tokens": 16384, "packs_per_step": 1, "gradient_checkpointing": "every 4th layer"}, id="pack-16k-quarter"),
    phase("probe5", "pack12x1", "One pack of 12,288", "out of memory",
          "It stopped after one step. What counts is the pack on the GPU at one time, not the tokens in a step.",
          {**LEAN, "pack_tokens": 12288, "packs_per_step": 1}, id="pack-12k"),
    phase("probe5", "compile-mlp", "Compile part of the model", "no gain",
          "torch.compile on one part of each layer. The same settings without it ran at 219 teraflops.", {**LEAN, "compile_regions": "mlp"}, id="compile", warm=15),
    phase("probe5", "fp8", "8-bit multiplication", "rejected",
          "It was the fastest, and it failed our packing check. A row alone and the same row in a pack differed by up to 0.08 in loss.",
          {**LEAN, "fp8_base": True}, id="fp8", check=("probe5", "check-fp8")),
    phase("probe5", "two-proc", "Two training runs on one GPU", "slower",
          "Together they did less than one run alone.",
          {**LEAN, "pack_tokens": 4096, "packs_per_step": 4, "processes": 2}, id="two-runs"),
    phase("probe5_unsloth", "unsloth", "Another trainer, Unsloth", "slower",
          "About 10% slower than ours at the same pack size, in a fifth of the memory. We did not confirm that it keeps packed rows apart on this model.",
          {**P8, "trainer": "unsloth 2026.10.8", "lora_dropout": 0.0}, id="unsloth", warm=15),
    phase("probe5_cards-c", "p4-l40s", "A cheaper GPU, the L40S", "costs more",
          "For 56% of the price of an H100 it did 34% of the work, at nearly the same settings.",
          {**FUSED, "pack_tokens": 4096, "packs_per_step": 4}, id="l40s", gpu="L40S"),
    phase("probe5_cards-c", "p4-a100-80gb", "A cheaper GPU, the A100", "no result",
          "It reached our time limit before its first ten steps were done.", FUSED, id="a100", gpu="A100 80GB"),
]
CHECKS = [
    ("probe4c", "check", "Packed rows, standard kernels, packs of 16,384"),
    ("probe4c", "check-liger", "Packed rows, fused kernels, packs of 16,384"),
    ("probe5_checkfinal", "check-final", "The final settings, packs of 10,240"),
    ("probe5", "check-fp8", "8-bit multiplication, packs of 8,192"),
]
START = {
    "id": "start", "name": "Where we started", "verdict": "kept", "gpu": "H100",
    "finding": "A full run of 1,800 steps. Rows were padded, results were computed twice, and many batches had a new width.",
    "settings": {"padded_to_multiple_of": 256, "rows_per_step": 16, "gradient_checkpointing": True, "liger": False, "lora_dropout": 0.05},
    "tokens_per_second": 6060, "basis": "one full run: 15,280 tokens and 2.52 seconds a step, without evaluation",
    "seconds_per_step": 2.52, "peak_memory_gib": 33.16,
}


def number(text: str, key: str) -> float | None:
    found = re.search(rf'"{key}": (-?[\d.]+)', text)
    return float(found.group(1)) if found else None


class Log:
    """One raw log, cut at its `[phase done]` lines."""

    def __init__(self, folder: Path, name: str) -> None:
        self.text = (folder / f"{name}-{DAY}.log").read_text(encoding="utf-8", errors="replace")
        self.phases: dict[str, tuple[list[dict], str]] = {}
        start = 0
        for done in re.finditer(r"^\[phase done\] (\S+): (.*)$", self.text, re.M):
            lines = [{k: float(v) for k, v in re.findall(r"'(tok_s|s_per_step|tflops_4n)': '?([\d.]+)'?", entry)}
                     for entry in re.findall(r"\{'loss'[^}]*\}", self.text[start:done.start()])]
            self.phases[done.group(1)] = (lines, done.group(2))
            start = done.end()


def measure(spec: dict, logs: dict[str, Log]) -> dict:
    """Speeds for one phase. `warm` is the last step that is left out."""
    lines, done = logs[spec["log"]].phases[spec["key"]]
    warm, profiled = spec.get("warm", 10), spec.get("profiled")
    if profiled and f"profiled steps ({profiled[0]}, {profiled[1]})" not in logs[spec["log"]].text:
        raise SystemExit(f"{spec['key']}: the log does not say that steps {profiled} were profiled")
    if spec["key"] == "two-proc":
        rates = [float(v) for v in re.findall(r'"tok_s_median": ([\d.]+)', done)]
        memory = [float(v) for v in re.findall(r'"peak_mem_gb": ([\d.]+)', done)]
        return {"tokens_per_second": sum(rates), "basis": "log lines of both runs, added up",
                "seconds_per_step": round(number(done, "s_per_step_median"), 3), "peak_memory_gib": round(sum(memory), 2)}
    usable = [line for i, line in enumerate(lines) if 10 * (i + 1) > warm
              and not (profiled and 10 * i < profiled[1] and profiled[0] <= 10 * (i + 1))]
    out: dict = {"seconds_per_step": number(done, "s_per_step_median"), "peak_memory_gib": number(done, "peak_mem_gb")}
    if usable:
        out |= {"tokens_per_second": statistics.median(line["tok_s"] for line in usable), "basis": "log lines"}
        if spec["key"] in ("p0-r9", "unsloth"):                       # their step time is not in the summary, or hides the compiling
            out["seconds_per_step"] = statistics.median(line["s_per_step"] for line in usable)
    elif profiled:
        # The profiler touched every line. `nocast` ran the same packs in the same container, so scale its speed by step time.
        twin_lines, twin = logs["probe5"].phases["nocast"]
        speed = number(twin, "tok_s_median") * number(twin, "s_per_step_median") / out["seconds_per_step"]
        out |= {"tokens_per_second": round(speed), "basis": "worked out from the time of the steps without the profiler"}
    elif spec["verdict"] not in ("out of memory", "no result"):
        raise SystemExit(f"{spec['key']}: no speed in the log")
    if out["seconds_per_step"]:
        out["seconds_per_step"] = round(out["seconds_per_step"], 3)
    reported = number(done, "tok_s_median")
    if reported and out.get("tokens_per_second") and abs(reported / out["tokens_per_second"] - 1) > 0.01:
        out["tokens_per_second_first_reported"] = reported
    if (number(done, "nvml_util_median") or -1) >= 0:                 # -1: the package that reads it was missing in probe 4
        out["utilisation_reading_percent"] = number(done, "nvml_util_median")
    if '"gpu_busy"' in done:
        out["profile"] = {"share_of_time_a_kernel_ran": number(done, "gpu_busy"), "share_of_that_spent_multiplying": number(done, "matmul_share_of_busy"),
                          "teraflops_while_multiplying": number(done, "matmul_tflops_while_running")}
    return out


def finish(record: dict) -> dict:
    """Add what follows from the speed: teraflops, share of the peak and cost."""
    speed = record.get("tokens_per_second")
    if speed:
        teraflops = speed * OPS_PER_TOKEN / 1e12
        record |= {"teraflops": round(teraflops, 1), "share_of_peak": round(teraflops / PEAK[record["gpu"]], 4),
                   "dollars_per_million_tokens": round(PRICE[record["gpu"]] / speed * 1e6, 4)}
    order = ("id", "name", "verdict", "finding", "gpu", "settings", "tokens_per_second", "basis", "tokens_per_second_first_reported", "teraflops",
             "share_of_peak", "seconds_per_step", "peak_memory_gib", "dollars_per_million_tokens", "utilisation_reading_percent",
             "profile", "packing_check")
    return {key: record.get(key) for key in order if record.get(key) is not None or key in ("tokens_per_second", "peak_memory_gib")}


def packing_check(logs: dict[str, Log], log: str, key: str) -> dict:
    done = logs[log].phases[key][1]
    return {"passed": '"pass": true' in done, "rows": int(number(done, "rows")), "largest_gap": number(done, "max_gap"),
            "mean_gap": number(done, "mean_gap"), "mean_gap_without_boundaries": number(done, "control_mean_gap")}


def build(folder: Path) -> dict:
    logs = {name: Log(folder, name) for name in {p["log"] for p in PHASES} | {c[0] for c in CHECKS}}
    for log in logs.values():                                         # the trainer's own teraflops must agree with OPS_PER_TOKEN
        for lines, _ in log.phases.values():
            for line in lines:
                if abs(line["tok_s"] * OPS_PER_TOKEN / 1e12 - line["tflops_4n"]) > 0.15:
                    raise SystemExit(f"tflops_4n does not match {OPS_PER_TOKEN:.3e} operations a token: {line}")
    records = [finish(dict(START))]
    for spec in PHASES:
        record = {k: spec[k] for k in ("id", "name", "verdict", "finding", "gpu", "settings")} | measure(spec, logs)
        if spec["verdict"] == "out of memory" and '"oom": true' not in logs[spec["log"]].phases[spec["key"]][1]:
            raise SystemExit(f"{spec['key']}: the log does not show an out-of-memory error")
        if spec.get("check"):
            record["packing_check"] = packing_check(logs, *spec["check"])
        records.append(finish(record))
    return {
        "what": "Speed of one training job, a LoRA fine-tune of Qwen3.5-4B at rank 32, under different settings. One run each.",
        "date": DAY,
        "operations_per_token": OPS_PER_TOKEN,
        "operations_per_token_note": "4 for each of the 3.57 billion weights in the layers: 2 in the forward pass and 2 in the backward pass. "
                                     "Left out: LoRA's own tables, attention scores, the linear-attention scan, word scores and anything computed twice.",
        "peak_teraflops": PEAK,
        "dollars_per_second": {gpu: round(price, 6) for gpu, price in PRICE.items()},
        "memory_unit": "GiB, 1,073,741,824 bytes",
        "phases": records,
        "packing_checks": [{"name": name, **packing_check(logs, log, key)} for log, key, name in CHECKS],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_suffix(".json"))
    args = parser.parse_args()
    args.out.write_text(json.dumps(build(args.logs), indent="\t") + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
