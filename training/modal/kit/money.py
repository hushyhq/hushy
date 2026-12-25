"""What a job should cost, and when it has to stop. Pure functions, so the tests can check them."""
from __future__ import annotations

import math
import time

from .settings import CPU_CORE_PER_S, GPU_PER_S, MEMORY_GIB_PER_S, START_STOP_S, Machine

# Measured on an H100 in October 2026.
SECONDS_PER_MICRO_BATCH = 1.5       # Qwen3.5-4B: 1.50 s for 16 rows of 1,024 tokens, 1.26 s for 8 rows of up to 4,096
PACKED_TOKENS_PER_SECOND = 15_000   # Qwen3.5-4B in packs of 10,240 tokens ran at 15,770
SECONDS_PER_PACK_FLOOR = 0.6        # a small pack still pays for launching its kernels. An assumption, not a measurement.
TRAIN_FIXED_S = 360                 # load the model, compile kernels, evaluate, merge
TEACHER_LOAD_S = 430                # start vLLM and load 31 GB. An assumption.
TEACHER_SECONDS_PER_ROW = 0.4       # the slowest of three labelling sessions. The fastest took 0.07.
CHARS_PER_TOKEN = 3.5               # English with Qwen's tokenizer. Our tutorial rows have 3.75.


def rate(machine: Machine) -> float:
    """Dollars per second."""
    gpu = GPU_PER_S[machine.gpu] if machine.gpu else 0.0
    return gpu + machine.cpu * CPU_CORE_PER_S + machine.memory_mib / 1024 * MEMORY_GIB_PER_S


def cost(machine: Machine, seconds: float) -> float:
    """Dollars for one container whose function runs for `seconds`, with its start and stop."""
    return (seconds + START_STOP_S) * rate(machine)


def train_seconds(config: dict, rows: int, chars: int) -> float:
    """How long a training run should take. Early stopping can end it sooner."""
    train = config["train"]
    epochs = float(train.get("epochs", 2))
    if train.get("packing"):
        width = int(train.get("pack_tokens", 16384))
        packs = math.ceil(chars / CHARS_PER_TOKEN / width)
        working = packs * epochs * max(width / PACKED_TOKENS_PER_SECOND, SECONDS_PER_PACK_FLOOR)
    else:
        working = math.ceil(rows / int(train.get("batch_size", 8))) * epochs * SECONDS_PER_MICRO_BATCH
    return working + TRAIN_FIXED_S


def teacher_seconds(rows: int) -> float:
    return TEACHER_LOAD_S + rows * TEACHER_SECONDS_PER_ROW


def approve(machine: Machine, seconds: float, cap: float, label: str) -> float:
    """Print the estimate, refuse a job that would pass the cap, and return the time at which the job must stop.

    The stop is a clock time and not a duration, so a retried or moved container gets what is left and not a new
    allowance. Time spent waiting for a free GPU also counts, although Modal does not bill it."""
    estimate = cost(machine, seconds)
    print(f"{label}: about {seconds / 60:.0f} minutes, ${estimate:.2f} (cap ${cap:.2f})")
    if estimate > cap:
        raise SystemExit(f"not started: the estimate ${estimate:.2f} is above the cap ${cap:.2f}. Raise --cap or make the job smaller.")
    return time.time() + cap / rate(machine) - START_STOP_S
