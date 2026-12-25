"""Helpers for the code that runs inside a container."""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from .money import cost
from .settings import VOL, Machine


class OutOfTime(Exception):
    """The job reached the stop that its spend cap sets."""


@contextlib.contextmanager
def saved_often(volume, every: float = 60.0):
    """Commit the Volume every minute. A file that is not committed is lost when Modal moves the container."""
    stop = threading.Event()

    def commit() -> None:
        try:
            volume.commit()
        except Exception as error:  # noqa: BLE001 - a failed commit must not end a paid run; the next one retries
            print(f"[volume] commit failed: {error}", flush=True)

    def loop() -> None:
        while not stop.wait(every):
            commit()

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=5)
        commit()


@contextlib.contextmanager
def recorded(job: str, machine: Machine, root: str = VOL):
    """Write one usage record per attempt, also for a failed one. `python -m kit bill` adds them up."""
    started, ok = time.time(), False
    try:
        yield
        ok = True
    finally:
        seconds = time.time() - started
        row = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "job": job, "gpu": machine.gpu or "-",
               "seconds": round(seconds), "usd": round(cost(machine, seconds), 4), "ok": ok}
        path = Path(root) / "usage" / f"{int(started)}-{uuid.uuid4().hex[:6]}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(row), encoding="utf-8")


def run_logged(command: list[str], cwd: str, log_path: str | Path, deadline: float, env: dict | None = None) -> None:
    """Run a command and copy its output to Modal's log and to a file. Stop it at `deadline`."""
    remaining = deadline - time.time()
    if remaining <= 0:
        raise OutOfTime
    timed_out = threading.Event()
    with open(log_path, "ab") as log, subprocess.Popen(command, cwd=cwd, env={**os.environ, **(env or {})},
                                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:

        def stop() -> None:
            timed_out.set()
            process.kill()

        timer = threading.Timer(remaining, stop)
        timer.start()
        try:
            while chunk := process.stdout.read1(65536):
                log.write(chunk)
                sys.stdout.write(chunk.decode("utf-8", "replace"))
                sys.stdout.flush()
            code = process.wait()
        finally:
            timer.cancel()
    if timed_out.is_set():
        raise OutOfTime
    if code != 0:
        raise RuntimeError(f"{' '.join(command[1:3])} failed with exit code {code}; its log is {log_path}")


def download_model(volume, repo: str, machine: Machine) -> dict:
    """Put a Hugging Face model on the Volume. A second call finds the files and returns in seconds."""
    from huggingface_hub import snapshot_download

    with saved_often(volume), recorded(f"fetch {repo}", machine):
        folder = Path(snapshot_download(repo))
        size = sum(file.stat().st_size for file in folder.rglob("*") if file.is_file())
    return {"model": repo, "gib": round(size / 2**30, 2)}
