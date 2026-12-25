"""The teacher app: serve an open 27B model with vLLM on one H100 and let it answer a file of prompts.

    modal deploy -m kit.teacher      # from training/modal; then use `python -m kit teach`

Input rows:  {"id": ..., "system": ..., "user": ..., "max_tokens": 1024}
Output rows: {"id": ..., "text": ..., "finish": "stop" | "length" | "error", "tokens": ...}
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import time
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor, wait
from pathlib import Path

import modal

from .images import fetch_image, teacher_image
from .remote import download_model, recorded, saved_often
from .settings import (FETCH_MACHINE, TEACHER_APP, TEACHER_CONTEXT, TEACHER_MACHINE, TEACHER_MODEL, TEACHER_PARALLEL, VOL,
                       VOLUME)

app = modal.App(TEACHER_APP)
volume = modal.Volume.from_name(VOLUME, create_if_missing=True)
SERVER = "http://127.0.0.1:8008"                        # only this container can reach the server
SERVER_LOG = "/tmp/vllm.log"


@app.function(image=fetch_image(), volumes={VOL: volume}, timeout=2400, retries=1, **FETCH_MACHINE.for_modal())
def fetch(repo: str = TEACHER_MODEL) -> dict:
    return download_model(volume, repo, FETCH_MACHINE)


@app.function(image=teacher_image(), volumes={VOL: volume}, timeout=3 * 3600, retries=0, **TEACHER_MACHINE.for_modal())
def teach(name: str, deadline: float, repo: str = TEACHER_MODEL) -> dict:
    """Answer /vol/teacher/in/<name> into /vol/teacher/out/<name>. Rows that already have an answer are skipped."""
    from huggingface_hub import snapshot_download

    volume.reload()
    rows = read_rows(Path(VOL) / "teacher" / "in" / name)
    out = Path(VOL) / "teacher" / "out" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    answers = {row["id"]: row for row in read_rows(out) if row["finish"] != "error"} if out.exists() else {}
    todo = [row for row in rows if row["id"] not in answers]
    if todo:
        key = secrets.token_hex(16)
        with saved_often(volume), recorded(f"teach {name}", TEACHER_MACHINE), open(SERVER_LOG, "wb") as log:
            server = subprocess.Popen(server_command(snapshot_download(repo, local_files_only=True)), stdout=log,
                                      stderr=subprocess.STDOUT, env={**os.environ, "VLLM_API_KEY": key})
            try:
                wait_until_ready(server, deadline)
                answer_all(todo, answers, out, key, deadline)
            finally:
                server.kill()
                server.wait()
    return report(rows, answers)


def server_command(model_dir: str) -> list[str]:
    return ["vllm", "serve", model_dir, "--served-model-name", "teacher", "--host", "127.0.0.1", "--port", "8008",
            "--dtype", "bfloat16", "--language-model-only", "--generation-config", "vllm",
            "--max-model-len", str(TEACHER_CONTEXT), "--gpu-memory-utilization", "0.92", "--max-num-seqs", str(TEACHER_PARALLEL),
            "--enable-prefix-caching", "--disable-uvicorn-access-log", "--seed", "0"]


def wait_until_ready(server: subprocess.Popen, deadline: float) -> None:
    started = time.time()
    while time.time() < min(deadline, started + 1200):
        if server.poll() is not None:
            raise RuntimeError(f"vLLM stopped with exit code {server.returncode}:\n{Path(SERVER_LOG).read_text(errors='replace')[-3000:]}")
        try:
            with urllib.request.urlopen(f"{SERVER}/health", timeout=3):
                print(f"[teacher] ready after {time.time() - started:.0f} s", flush=True)
                return
        except OSError:                                 # not up yet
            time.sleep(3)
    raise TimeoutError("vLLM was not ready in time")


def answer_all(todo: list[dict], answers: dict[str, dict], out: Path, key: str, deadline: float) -> None:
    """Send every row at once, so that the server's batch stays full. Save and report once a minute."""
    started = time.time()
    pool = ThreadPoolExecutor(max_workers=TEACHER_PARALLEL)
    waiting: set[Future] = {pool.submit(ask, row, key, deadline) for row in todo}
    try:
        while waiting and time.time() < deadline:
            done, waiting = wait(waiting, timeout=min(60, max(0.1, deadline - time.time())))
            answers.update({answer["id"]: answer for answer in (future.result() for future in done)})
            write_rows(out, answers.values())
            print(f"[teacher] {len(answers)} answered, {len(waiting)} to go, {time.time() - started:.0f} s", flush=True)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def ask(row: dict, key: str, deadline: float) -> dict:
    """One greedy answer with thinking off. Three tries, then the row is marked as an error and a later run repeats it."""
    body = json.dumps({"model": "teacher", "temperature": 0, "max_tokens": int(row.get("max_tokens", 1024)),
                       "chat_template_kwargs": {"enable_thinking": False},
                       "messages": [{"role": "system", "content": row["system"]}, {"role": "user", "content": row["user"]}]}).encode()
    problem = "no time left"
    for attempt in range(3):
        if time.time() > deadline:
            break
        try:
            request = urllib.request.Request(f"{SERVER}/v1/chat/completions", body,
                                             {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(request, timeout=600) as response:
                data = json.load(response)
            choice = data["choices"][0]
            return {"id": row["id"], "text": (choice["message"]["content"] or "").strip(), "finish": choice["finish_reason"],
                    "tokens": data["usage"]["completion_tokens"]}
        except Exception as error:  # noqa: BLE001 - kept in the row, so that one bad prompt does not end the file
            problem = f"{type(error).__name__}: {str(error)[:200]}"
            time.sleep(1 + attempt)
    return {"id": row["id"], "text": None, "finish": "error", "tokens": 0, "error": problem}


def report(rows: list[dict], answers: dict[str, dict]) -> dict:
    ends = [answers[row["id"]]["finish"] if row["id"] in answers else "missing" for row in rows]
    return {"rows": len(rows), **{end: ends.count(end) for end in sorted(set(ends))}}


def read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_rows(path: Path, rows) -> None:
    """Write beside the file and then swap, so that a reader never sees half a file."""
    part = path.with_suffix(".part")
    part.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    part.replace(path)
