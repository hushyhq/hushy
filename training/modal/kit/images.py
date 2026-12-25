"""The container images. Modal builds each one once, on CPU, and reuses it until a line here changes."""
from __future__ import annotations

import modal

from .settings import CODE, HF_HOME, KIT_DIR, REPO, TEACHER_PINS, TRAIN_PINS, VOL

ENV = {"HF_HOME": HF_HOME, "HF_HUB_DISABLE_TELEMETRY": "1", "PYTHONUNBUFFERED": "1"}


def fetch_image() -> modal.Image:
    """Small image that only downloads models, so that no GPU waits for a download."""
    pin = f"huggingface_hub=={TRAIN_PINS['huggingface_hub']}"
    return modal.Image.debian_slim(python_version="3.12").pip_install(pin).env(ENV).add_local_python_source("kit")


def train_image() -> modal.Image:
    torch, build = TRAIN_PINS["torch"].split("+")
    from_pypi = [f"{name}=={version}" for name, version in TRAIN_PINS.items() if name not in ("torch", "causal_conv1d", "triton")]
    return (
        modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu22.04", add_python="3.12")
        .apt_install("git", "build-essential", "ninja-build")
        .pip_install(f"torch=={torch}", index_url=f"https://download.pytorch.org/whl/{build}")
        .pip_install(*from_pypi, "packaging", "wheel", "setuptools", "ninja")
        .env({**ENV, "CUDA_HOME": "/usr/local/cuda", "TORCH_CUDA_ARCH_LIST": "9.0"})
        # Compiled for the H100 and H200 only (sm_90). On an A100 or an L40S it stops with "no kernel image".
        .add_local_file(KIT_DIR / "build_causal_conv1d.sh", "/tmp/build_causal_conv1d.sh", copy=True)
        .run_commands("bash /tmp/build_causal_conv1d.sh")
        # Last, because the other packages pull triton back to 3.6.0, which gives wrong gradients on this GPU family.
        .run_commands(f"python -m pip install --no-deps --force-reinstall triton=={TRAIN_PINS['triton']}")
        .add_local_file(KIT_DIR / "check_versions.py", "/tmp/check_versions.py", copy=True)
        .run_commands("python /tmp/check_versions.py " + " ".join(f"{name}=={version}" for name, version in TRAIN_PINS.items()))
        # With telemetry off, kernels 0.16.2 sends a user agent that the Hub rejects. An origin tag gives it a valid one.
        .env({"HF_HUB_USER_AGENT_ORIGIN": "finetune-kit"})
        # The code goes on top at start-up, so that an edit to the trainer does not rebuild the image.
        .add_local_dir(REPO / "scripts" / "finetune" / "cuda", CODE, ignore=["**/__pycache__", "tests", "configs"])
        .add_local_python_source("kit")
    )


def teacher_image() -> modal.Image:
    return (
        modal.Image.debian_slim(python_version="3.12")
        .uv_pip_install(*[f"{name}=={version}" for name, version in TEACHER_PINS.items()])
        .env({**ENV, "HF_HUB_OFFLINE": "1", "VLLM_NO_USAGE_STATS": "1", "DO_NOT_TRACK": "1", "VLLM_USE_FLASHINFER_SAMPLER": "0",
              "VLLM_CACHE_ROOT": f"{VOL}/cache/vllm", "TRITON_CACHE_DIR": "/tmp/triton",
              # This just-in-time compiler needs a CUDA toolkit, which this image does not have.
              "VLLM_USE_DEEP_GEMM": "0"})
        .add_local_python_source("kit")
    )
