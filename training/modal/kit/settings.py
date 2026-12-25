"""Names, prices, machine sizes and package pins. Change these before you change code."""
from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

KIT_DIR = Path(__file__).resolve().parents[1]           # training/modal
REPO = Path(__file__).resolve().parents[3] if len(Path(__file__).resolve().parents) > 3 else KIT_DIR   # shallower in a container

TRAIN_APP = "finetune-kit-train"
TEACHER_APP = "finetune-kit-teacher"
VOLUME = "finetune-kit"                                 # the disk that every job shares

# Paths inside a container.
VOL = "/vol"                                            # where the Volume is mounted
CODE = "/root/cuda"                                     # a copy of scripts/finetune/cuda
HF_HOME = f"{VOL}/hf"                                   # models are downloaded here once


class Machine(NamedTuple):
    gpu: str | None
    cpu: float                                          # physical cores
    memory_mib: int

    def for_modal(self) -> dict:
        """Arguments for `@app.function`. A container without work stops after 5 s. Modal's default is 60 s, and it bills them."""
        size = {"cpu": self.cpu, "memory": self.memory_mib, "scaledown_window": 5}
        return {"gpu": self.gpu, **size} if self.gpu else size


# Ask for CPU and memory by name. Modal's default is 0.125 of a core. The CPU has to launch every GPU kernel, and with
# only 2 cores our first run averaged 41.6 s a step.
TRAIN_MACHINE = Machine("H100", 8, 32768)
TEACHER_MACHINE = Machine("H100", 8, 32768)
FETCH_MACHINE = Machine(None, 4, 8192)

# US dollars per second from modal.com/pricing, read on 25 December 2026. `modal billing rates` prints today's.
GPU_PER_S = {"H100": 0.001192}
CPU_CORE_PER_S = 0.0000131
MEMORY_GIB_PER_S = 0.00000222
START_STOP_S = 120                                      # billed around the function. We measured 96 s and 132 s.

# Exact versions of the training image. check_versions.py stops the build when one of them moves.
TRAIN_PINS = {
    "torch": "2.11.0+cu128", "transformers": "5.17.0", "peft": "0.21.0", "accelerate": "1.15.0", "datasets": "5.0.1",
    "safetensors": "0.8.0", "huggingface_hub": "1.33.0", "bitsandbytes": "0.50.2", "numpy": "2.5.3", "pyyaml": "6.0.3",
    "flash-linear-attention": "0.5.2", "fla-core": "0.5.2", "causal_conv1d": "1.7.0", "liger-kernel": "0.8.4",
    "kernels": "0.16.2", "triton": "3.7.1",
}
# vllm accepts newer versions of the last two. These are the ones we used with it.
TEACHER_PINS = {"vllm": "0.30.0", "transformers": "5.17.0", "huggingface_hub": "1.33.0"}

TEACHER_MODEL = "Qwen/Qwen3.8-27B-FP8"                  # Apache-2.0, 30.9 GB
TEACHER_CONTEXT = 8192                                  # prompt and answer together, in tokens
TEACHER_PARALLEL = 256                                  # requests in flight. A full batch is what makes a teacher cheap.
