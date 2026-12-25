"""Tests for the rented-GPU kit. They need no GPU and no Modal account, and nothing here contacts Modal.

    pip install -r training/modal/requirements.txt
    python -m unittest discover -s training/modal/tests
"""
from __future__ import annotations

import contextlib
import importlib.metadata
import io
import json
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

KIT_DIR = Path(__file__).resolve().parents[1]
REPO = KIT_DIR.parents[1]
sys.path[:0] = [str(KIT_DIR), str(REPO / "scripts" / "finetune"), str(REPO / "training")]

import chat_rows  # noqa: E402
import licence_filter  # noqa: E402

import check_versions  # noqa: E402
import teacher_rows  # noqa: E402
from kit import __main__ as cli  # noqa: E402
from kit import config as cfg  # noqa: E402
from kit import money, remote, settings, teacher, train  # noqa: E402

PUBLIC_RECIPES = sorted((REPO / "training" / "configs").glob("*.yaml"))
KIT_CONFIGS = sorted((KIT_DIR / "configs").glob("*.yaml"))


def chat_line(text: str) -> str:
    return json.dumps({"messages": [{"role": "user", "content": text}, {"role": "assistant", "content": text.upper()}]})


class TempCase(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def write(self, name: str, *lines: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        return path


class MoneyTests(unittest.TestCase):
    def test_estimates_are_close_to_two_real_runs(self) -> None:
        padded = {"train": {"epochs": 1, "batch_size": 8}}            # 1,800 steps of 2 x 8 rows took 5,106 s
        self.assertAlmostEqual(money.train_seconds(padded, 28_800, 0) / 5106, 1, delta=0.2)
        packed = {"train": {"epochs": 1, "packing": True, "pack_tokens": 10240}}     # 61 minutes at 15,758 tokens a second, 3,876 s in all
        chars = int(61 * 60 * 15_758 * money.CHARS_PER_TOKEN)
        self.assertAlmostEqual(money.train_seconds(packed, 0, chars) / 3876, 1, delta=0.2)

    def test_a_job_above_the_cap_does_not_start(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            money.approve(settings.TRAIN_MACHINE, 3600, 1.0, "job")
        self.assertIn("not started", str(stopped.exception))

    def test_a_job_that_runs_until_its_deadline_costs_the_cap(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            deadline = money.approve(settings.TRAIN_MACHINE, 600, 3.0, "job")
        self.assertAlmostEqual(money.cost(settings.TRAIN_MACHINE, deadline - time.time()), 3.0, places=2)


class ConfigTests(TempCase):
    def test_every_recipe_loads_and_keeps_its_own_learning_settings(self) -> None:
        self.assertEqual((len(PUBLIC_RECIPES), len(KIT_CONFIGS)), (2, 2))
        for path in PUBLIC_RECIPES + KIT_CONFIGS:
            with self.subTest(path.name):
                before = cfg.load(path)
                after, _ = cfg.for_h100(before)
                self.assertEqual(before, cfg.load(path))                           # the input is not modified
                self.assertEqual(after["quantization"], "none")
                self.assertEqual(after["lora"], before["lora"])
                self.assertEqual({**after["train"], **before["train"]}, after["train"])   # nothing you set is replaced

    def test_padded_widths_are_set_unless_the_rows_are_packed(self) -> None:
        by_name = {path.stem: cfg.for_h100(cfg.load(path))[0]["train"] for path in PUBLIC_RECIPES + KIT_CONFIGS}
        self.assertEqual(by_name["meeting-extract-public"]["pad_multiple"], 256)
        self.assertEqual(by_name["first-job-2b"]["pad_multiple"], 128)
        self.assertNotIn("pad_multiple", by_name["cleanup-public-packed-4b"])

    def test_container_paths_are_on_the_volume(self) -> None:
        config = cfg.for_container(cfg.load(KIT_DIR / "configs" / "first-job-2b.yaml"))
        self.assertEqual((config["data_dir"], config["output_dir"]), ("/vol/data/first-job-2b", "/vol/runs/first-job-2b"))

    def test_a_row_that_the_trainer_cannot_use_is_named_by_line(self) -> None:
        self.write("valid.jsonl", chat_line("a"))
        bad = {"not json": "needs", '{"messages": [{"role": "user", "content": "x"}]}': "last message",
               '{"messages": [{"role": "user", "content": " "}, {"role": "assistant", "content": "x"}]}': "needs text"}
        for line, reason in bad.items():
            self.write("train.jsonl", chat_line("ok"), line)
            with self.assertRaises(SystemExit) as stopped:
                cfg.check_data(self.dir)
            self.assertIn("line 2", str(stopped.exception))
            self.assertIn(reason, str(stopped.exception))

    def test_validation_rows_that_are_also_training_rows_are_counted(self) -> None:
        self.write("train.jsonl", chat_line("a"), chat_line("b"))
        self.write("valid.jsonl", chat_line("b"), chat_line("c"))
        self.assertEqual(cfg.check_data(self.dir)["valid_rows_also_in_train"], 1)


class RemoteTests(TempCase):
    def test_a_command_is_stopped_at_the_deadline(self) -> None:
        started = time.time()
        with self.assertRaises(remote.OutOfTime):
            remote.run_logged([sys.executable, "-c", "import time; time.sleep(30)"], ".", self.dir / "log", time.time() + 0.5)
        self.assertLess(time.time() - started, 10)

    def test_a_failed_command_raises_and_its_output_is_kept(self) -> None:
        command = [sys.executable, "-c", "print('the reason'); raise SystemExit(3)"]
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "exit code 3"):
            remote.run_logged(command, ".", self.dir / "log", time.time() + 30)
        self.assertIn("the reason", (self.dir / "log").read_text())

    def test_a_failed_attempt_is_recorded_too(self) -> None:
        with self.assertRaises(ValueError), remote.recorded("job", settings.TRAIN_MACHINE, str(self.dir)):
            raise ValueError
        (record,) = (self.dir / "usage").iterdir()
        row = json.loads(record.read_text())
        self.assertFalse(row["ok"])
        self.assertGreater(row["usd"], 0.1)                                         # the start and stop are billed as well


FAKE_TRAINER = """
import pathlib, sys, yaml, json, time
out = pathlib.Path(yaml.safe_load(open(sys.argv[2]))["output_dir"])
with open(out / "calls", "a") as calls: calls.write("train\\n")
(out / "checkpoints").mkdir(exist_ok=True)
if (out / "slow").exists(): time.sleep(30)
(out / "adapter").mkdir()
(out / "adapter" / "adapter_model.safetensors").write_text("x")
(out / "train_summary.json").write_text(json.dumps({"train_rows": 5, "final_eval_loss": 0.25}))
"""
FAKE_MERGE = """
import pathlib, sys, yaml
out = pathlib.Path(yaml.safe_load(open(sys.argv[2]))["output_dir"])
with open(out / "calls", "a") as calls: calls.write("merge\\n")
(out / "merged").mkdir()
(out / "merged" / "hushy-finetune.json").write_text("{}")
"""


class TrainFunctionTests(TempCase):
    """The body of the remote function, run here with stand-ins for the trainer and the merge."""

    def setUp(self) -> None:
        super().setUp()
        self.write("code/train_cuda.py", FAKE_TRAINER)
        self.write("code/merge.py", FAKE_MERGE)
        self.run_dir = self.dir / "runs" / "r1"
        self.config = f"output_dir: {self.run_dir}\n"
        for name, value in {"CODE": str(self.dir / "code"), "volume": mock.Mock(),
                            "recorded": lambda *a: contextlib.nullcontext()}.items():
            patch = mock.patch.object(train, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def call(self, seconds: float = 60, config: str | None = None) -> dict:
        with contextlib.redirect_stdout(io.StringIO()):
            return train.train.local(config or self.config, time.time() + seconds)

    def test_it_trains_then_merges_then_does_nothing_more(self) -> None:
        first = self.call()
        self.assertEqual((first["status"], first["final_eval_loss"]), ("finished", 0.25))
        self.assertFalse((self.run_dir / "checkpoints").exists())
        self.assertEqual(self.call()["status"], "already finished")
        self.assertEqual((self.run_dir / "calls").read_text().split(), ["train", "merge"])

    def test_a_run_stopped_at_the_cap_keeps_its_checkpoints_and_can_go_on(self) -> None:
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "slow").touch()
        self.assertIn("spend cap", self.call(seconds=2)["status"])
        self.assertTrue((self.run_dir / "checkpoints").exists())
        (self.run_dir / "slow").unlink()
        self.assertEqual(self.call()["status"], "finished")

    def test_it_does_not_resume_a_run_with_other_settings(self) -> None:
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "config.yaml").write_text("something else")
        self.assertIn("refused", self.call()["status"])
        self.assertFalse((self.run_dir / "calls").exists())


FAKE_VLLM = """
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body=b"{}"):
        self.send_response(code); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self): self.reply(200)
    def do_POST(self):
        user = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][1]["content"]
        if user == "bad": return self.reply(500)
        self.reply(200, json.dumps({"choices": [{"message": {"content": user.upper()}, "finish_reason": "stop"}], "usage": {"completion_tokens": 1}}).encode())
    def log_message(self, *a): pass
ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
"""


class TeacherTests(TempCase):
    """The teacher function against a small HTTP server that stands in for vLLM."""

    def setUp(self) -> None:
        super().setUp()
        import socket

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        command = [sys.executable, "-c", FAKE_VLLM.replace("PORT", str(port))]
        for name, value in {"VOL": str(self.dir), "SERVER": f"http://127.0.0.1:{port}", "SERVER_LOG": str(self.dir / "server.log"),
                            "volume": mock.Mock(), "server_command": lambda model: command,
                            "recorded": lambda *a: contextlib.nullcontext()}.items():
            patch = mock.patch.object(teacher, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        hub = mock.patch.dict(sys.modules, {"huggingface_hub": SimpleNamespace(snapshot_download=lambda repo, **k: "/model")})
        hub.start()
        self.addCleanup(hub.stop)
        naps = mock.patch.object(teacher.time, "sleep")                              # no real waiting between tries
        naps.start()
        self.addCleanup(naps.stop)

    def call(self) -> dict:
        with contextlib.redirect_stdout(io.StringIO()):
            return teacher.teach.local("rows.jsonl", time.time() + 60)

    def test_it_answers_every_row_and_a_second_run_only_repeats_the_errors(self) -> None:
        rows = [{"id": str(n), "system": "s", "user": user} for n, user in enumerate(("one", "two", "bad"))]
        self.write("teacher/in/rows.jsonl", *map(json.dumps, rows))
        self.assertEqual(self.call(), {"rows": 3, "error": 1, "stop": 2})
        with mock.patch.object(teacher, "ask", wraps=teacher.ask) as ask:
            self.call()
        self.assertEqual([call.args[0]["id"] for call in ask.call_args_list], ["2"])
        answers = teacher.read_rows(self.dir / "teacher" / "out" / "rows.jsonl")
        self.assertEqual({row["id"]: row["text"] for row in answers}, {"0": "ONE", "1": "TWO", "2": None})


class TeacherRowsTests(TempCase):
    def test_answers_become_rows_that_the_rest_of_the_recipe_reads(self) -> None:
        passages = [{"id": f"p{n}", "source": "ami", "meeting": f"m{n}", "spoken": f"um so point {n}"} for n in range(4)]
        prompts = teacher_rows.ask(passages)
        self.assertEqual(prompts[0]["system"], chat_rows.app_prompt())
        self.assertEqual(prompts[0]["user"], "Transcript: um so point 0\nOutput:")
        answers = [{"id": "p0", "finish": "stop", "text": '{"text": "Point 0."}'}, {"id": "p1", "finish": "stop", "text": "Point 1."},
                   {"id": "p2", "finish": "length", "text": '{"text": "Poi'}]
        kept, left_out = teacher_rows.join(passages, answers)
        self.assertEqual(left_out, {"wrong format": 1, "cut off": 1, "no answer": 1})
        self.assertEqual(kept, [{**passages[0], "typed": "Point 0."}])

        sources = {"ami": {"licence": "CC-BY-4.0", "commercial_safe": True, "attribution": "AMI"}}
        filtered = io.StringIO()
        licence_filter.run(sources, [json.dumps(row) + "\n" for row in kept], filtered)
        ((group, row),) = chat_rows.convert(filtered.getvalue().splitlines(), "prompt")
        self.assertEqual((group, json.loads(row["messages"][2]["content"])), ("m0", {"text": "Point 0."}))


class FakeVolume:
    def __init__(self, files: dict[str, bytes] | None = None) -> None:
        self.files = files or {}

    @contextlib.contextmanager
    def batch_upload(self, force: bool = False):
        yield SimpleNamespace(put_file=lambda local, name: self.files.__setitem__(name, Path(local).read_bytes()))

    def listdir(self, path: str, recursive: bool = False) -> list:
        return [SimpleNamespace(path=name, type=cli.modal.volume.FileEntryType.FILE) for name in self.files if name.startswith(path + "/")]

    def read_file_into_fileobj(self, name: str, handle) -> None:
        handle.write(self.files[name])


class CommandTests(TempCase):
    def setUp(self) -> None:
        super().setUp()
        self.volume, self.started = FakeVolume(), []
        for name, value in {"volume": lambda: self.volume, "spawn": lambda *args: self.started.append(args), "REPO": self.dir}.items():
            patch = mock.patch.object(cli, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.write("data/train.jsonl", *[chat_line(f"row {n}") for n in range(100)])
        self.write("data/valid.jsonl", chat_line("held"))
        self.write("data/private-notes.txt", "not for upload")
        self.config = self.write("job.yaml", "base_model: b/m", f"data_dir: {self.dir / 'data'}", "output_dir: out/job", "quantization: 4bit",
                                 "lora: {rank: 8}", "train: {epochs: 1, batch_size: 4}")

    def run_command(self, *args: str) -> str:
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            cli.main(list(args))
        return printed.getvalue()

    def test_upload_sends_the_two_data_files_and_nothing_else(self) -> None:
        self.run_command("upload", "--config", str(self.config))
        self.assertEqual(sorted(self.volume.files), ["data/job/train.jsonl", "data/job/valid.jsonl"])

    def test_a_dry_run_prints_the_estimate_and_starts_nothing(self) -> None:
        printed = self.run_command("train", "--config", str(self.config), "--cap", "5", "--dry-run")
        self.assertIn("changed for the H100: quantization: none", printed)
        self.assertRegex(printed, r"train job: about \d+ minutes, \$\d")
        self.assertEqual(self.started, [])

    def test_train_starts_the_deployed_function_with_a_config_for_the_container(self) -> None:
        self.run_command("train", "--config", str(self.config), "--cap", "5")
        ((app, function, text, deadline),) = self.started
        self.assertEqual((app, function), (settings.TRAIN_APP, "train"))
        self.assertIn("data_dir: /vol/data/job", text)
        self.assertGreater(deadline, time.time())

    def test_a_cap_below_the_estimate_starts_nothing(self) -> None:
        with self.assertRaises(SystemExit):
            self.run_command("train", "--config", str(self.config), "--cap", "0.10")
        self.assertEqual(self.started, [])

    def test_download_puts_the_merged_model_where_the_config_says(self) -> None:
        self.volume.files = {"runs/job/merged/config.json": b"{}", "runs/job/merged/model.safetensors": b"weights", "runs/job/config.yaml": b""}
        self.run_command("download", "--config", str(self.config))
        found = sorted(path.name for path in (self.dir / "out" / "job" / "merged").iterdir())
        self.assertEqual(found, ["config.json", "model.safetensors"])

    def test_teach_refuses_an_id_that_is_used_twice(self) -> None:
        row = json.dumps({"id": "a", "system": "s", "user": "u"})
        with self.assertRaisesRegex(SystemExit, "used twice"):
            self.run_command("teach", "--rows", str(self.write("rows.jsonl", row, row)), "--cap", "5")
        self.assertEqual(self.started, [])


class AppTests(TempCase):
    def test_the_commands_call_functions_that_exist(self) -> None:
        for function in (train.fetch, train.train, teacher.fetch, teacher.teach):
            self.assertIsInstance(function, cli.modal.Function)

    def test_the_apps_import_from_the_folder_layout_of_a_container(self) -> None:
        """In a container only the package itself exists, at /root/kit, without the rest of the repository."""
        shutil.copytree(KIT_DIR / "kit", self.dir / "kit", ignore=shutil.ignore_patterns("__pycache__"))
        done = subprocess.run([sys.executable, "-c", "import kit.train, kit.teacher"], cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_version_drift_is_reported(self) -> None:
        self.assertEqual(check_versions.drift({"modal": "0.0.1", "no-such-package": "1"}),
                         {"modal": (importlib.metadata.version("modal"), "0.0.1"), "no-such-package": ("missing", "1")})


if __name__ == "__main__":
    unittest.main()
