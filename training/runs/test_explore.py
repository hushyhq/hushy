#!/usr/bin/env python3
"""python3 -m unittest test_explore.py, from this folder. The last class holds the numbers that the lesson prints."""

import contextlib
import io
import math
import re
import shlex
import statistics
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import explore

sys.path.insert(0, str(Path(__file__).resolve().parent / "how-built"))
import check_private  # noqa: E402


def run(*argv: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        explore.main(list(argv))
    return out.getvalue()


class Tool(unittest.TestCase):
    def test_list_filters_and_sorts(self):
        lines = run("list", "--where", "train_set=r4d", "--where", "base_model=Qwen3.5-2B", "--sort", "best_valid_loss").splitlines()
        self.assertTrue(lines[2].startswith("2b-lr2e-4-s23"))
        self.assertEqual(lines[-1], "15 runs")

    def test_runs_without_a_value_come_last(self):
        for descending in (True, False):
            runs = explore.ordered(explore.load_runs(), "public300_4bit", descending)
            self.assertTrue(runs[0]["public300_4bit"])
            self.assertFalse(runs[-1]["public300_4bit"])

    def test_unknown_names_say_what_exists(self):
        with self.assertRaisesRegex(SystemExit, "Did you mean: 2b-4ep-s7, 2b-4ep-s11"):
            run("show", "2b-4ep")
        with self.assertRaisesRegex(SystemExit, "the columns are|The columns are"):
            run("list", "--sort", "speed")
        with self.assertRaisesRegex(SystemExit, "no train_loss"):
            run("compare", "smoke-4b", "--measure", "train_loss")

    def test_compare_draws_every_run_and_warns_about_different_rows(self):
        text = run("compare", "sep-v54-2b", "2b-lr2e-4-s7")
        chart = [line for line in text.splitlines() if " |" in line]
        self.assertTrue(any("o" in line for line in chart) and any("x" in line for line in chart))
        self.assertIn("Compare the shapes, not the heights", text)
        self.assertNotIn("Compare the shapes", run("compare", "2b-4ep-s7", "2b-lr2e-4-s7"))

    def test_svg_is_valid_and_has_one_line_for_each_run(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.svg"
            run("compare", "2b-4ep-s7", "2b-lr2e-4-s7", "--measure", "learning_rate", "--svg", str(path))
            lines = ET.parse(path).getroot().findall("{http://www.w3.org/2000/svg}polyline")
        self.assertEqual(len(lines), 2)

    def test_rank_agreement(self):
        self.assertAlmostEqual(explore.rank_agreement([1, 2, 3], [10, 20, 30]), 1)
        self.assertAlmostEqual(explore.rank_agreement([1, 2, 3], [30, 20, 10]), -1)


class Files(unittest.TestCase):
    def setUp(self):
        self.runs, self.history = explore.load("runs.csv"), explore.load("history.csv")

    def test_every_run_has_a_curve_that_ends_at_its_last_step(self):
        self.assertEqual(len(self.runs), 74)
        for r in self.runs:
            curve = explore.points(self.history, r["run"], "valid_loss")
            self.assertEqual(curve[-1][0], int(r["steps_run"]), r["run"])
            self.assertEqual(min(v for _, v in curve), float(r["best_valid_loss"]), r["run"])

    def test_the_learning_rate_follows_warm_up_and_a_cosine(self):
        runs = {r["run"]: r for r in self.runs}
        for h in self.history:
            if not h["learning_rate"]:
                continue
            r = runs[h["run"]]
            planned, done, peak = int(r["steps_planned"]), int(h["step"]) - 1, float(r["learning_rate"])
            warm = max(1, int(0.05 * planned))
            share = done / warm if done < warm else 0.5 * (1 + math.cos(math.pi * (done - warm) / (planned - warm)))
            self.assertAlmostEqual(peak * share, float(h["learning_rate"]), delta=peak * 1e-4, msg=f"{h['run']} step {h['step']}")

    def test_nothing_private(self):
        for name in check_private.PATTERNS:
            self.assertEqual(check_private.bad_cells(name, check_private.RUNS / name), [])


LESSON = Path(__file__).resolve().parents[2] / "docs/src/content/docs/learn/run-logs.mdx"


class Lesson(unittest.TestCase):
    """If a file changes, these say which answer in docs/src/content/docs/learn/run-logs.mdx to change with it."""

    def setUp(self):
        self.runs = {r["run"]: r for r in explore.load_runs()}
        self.history = explore.load("history.csv")

    def of(self, **where):
        return [r for r in self.runs.values() if all(r[k] == v for k, v in where.items())]

    def test_every_command_in_the_lesson_runs(self):
        text = LESSON.read_text().replace("\\\n", " ")
        commands = re.findall(r"^python3 explore\.py (.+)$", text, re.M)
        self.assertGreater(len(commands), 15)
        for command in commands:
            with self.subTest(command):
                self.assertTrue(run(*shlex.split(command)))

    def test_1_two_clocks_are_wrong(self):
        fastest = explore.ordered(self.of(base_model="Qwen3.5-2B", max_row_tokens="512"), "steps_per_minute", True)
        self.assertEqual((fastest[0]["run"], fastest[0]["steps_per_minute"], fastest[1]["steps_per_minute"]), ("sep-v4-2b", "88.5", "23.4"))
        voice = {r["run"]: r["steps_per_minute"] for r in self.of(group="voice actions")}
        self.assertEqual(voice, {"act-v1": "42.6", "act-plain": "8.7", "act-4bit": "8.8", "act-4bit-less": "9.2"})

    def test_2_the_learning_rate_rises_then_falls(self):
        rate = explore.points(self.history, "2b-lr2e-4-s7", "learning_rate")
        self.assertEqual([v for _, v in rate[:5]], [4.1860e-05, 8.8372e-05, 1.3488e-04, 1.8140e-04, 1.9997e-04])
        self.assertEqual(rate[-1], (870, 3.4846e-08))

    def test_3_every_third_epoch_starts_with_a_jump(self):
        jumps = {}
        for r in self.runs.values():
            checks = [(float(h["epoch"]), float(h["valid_loss"])) for h in self.history if h["run"] == r["run"] and h["valid_loss"]]
            before, after = [v for e, v in checks if e <= 2.001], [v for e, v in checks if e > 2.001]
            if after:
                jumps[r["run"]] = round((after[0] / before[-1] - 1) * 100)
        self.assertEqual(jumps, {"gemma-guide": 14, "2b-3ep-s7": 20, "2b-4ep-s7": 36, "4b-3ep-s7": 25, "2b-3ep-rank64": 27, "2b-5ep": 18, "2b-4ep-s11": 19, "2b-lr2e-4-3ep": 25})

    def test_4_no_finished_model_saw_a_row_three_times(self):
        self.assertEqual(max(float(r["best_epoch"]) for r in self.runs.values()), 2.0)
        at_870 = {name: dict(explore.points(self.history, name, "learning_rate"))[870] for name in ("2b-base-s7", "2b-3ep-s7", "2b-4ep-s7", "2b-5ep")}
        self.assertEqual({k: f"{v:.1e}" for k, v in at_870.items()}, {"2b-base-s7": "1.7e-08", "2b-3ep-s7": "2.8e-05", "2b-4ep-s7": "5.5e-05", "2b-5ep": "7.1e-05"})

    def test_5_the_loss_does_not_pick_the_model(self):
        scored = [r for r in self.runs.values() if any(r[s] for s in explore.SCORES)]
        self.assertEqual(len(scored), 48)
        self.assertEqual(min(scored, key=lambda r: float(r["best_valid_loss"]))["run"], "sep-v54-2b")
        rows = [r for r in self.of(base_model="Qwen3.5-2B", valid_set="oct") if r["public300_bf16"]]
        self.assertEqual(len(rows), 26)
        by_loss = sorted(rows, key=lambda r: float(r["best_valid_loss"]))
        self.assertEqual([i + 1 for i, r in enumerate(by_loss) if r["public300_bf16"] == "235"], [11, 21])
        self.assertEqual((by_loss[0]["public300_bf16"], max(int(r["public300_bf16"]) for r in rows)), ("229", 235))
        good = [int(r["public300_4bit"]) for r in self.of(base_model="Qwen3.5-2B", valid_set="oct") if r["public300_4bit"] and r["run"] != "pilot-2b"]
        self.assertEqual(round(statistics.fmean(good)), 225)
        self.assertAlmostEqual(explore.rank_agreement([-float(r["best_valid_loss"]) for r in rows], [float(r["public300_bf16"]) for r in rows]), 0.26, places=2)

    def test_6_luck(self):
        groups = {tuple(s): g for g, s in explore.seed_groups(list(self.runs.values()), "public300_4bit")}
        seven = next(s for s in groups if len(s) == 7)
        self.assertEqual(seven, (220, 234, 231, 226, 222, 230, 219))
        self.assertAlmostEqual(statistics.stdev(seven), 5.9, places=1)
        self.assertEqual(max(max(s) - min(s) for s in groups), 18)

    def test_7_doubling_the_rate(self):
        score = lambda bits, *names: [int(self.runs[n][f"public300_{bits}"]) for n in names]  # noqa: E731
        slow, fast = ["2b-base-s7", "2b-base-s11"], ["2b-lr2e-4-s7", "2b-lr2e-4-s11", "2b-lr2e-4-s23"]
        self.assertEqual((score("4bit", *slow), score("4bit", *fast)), ([217, 220], [234, 229, 220]))
        self.assertEqual((score("bf16", *slow), score("bf16", *fast)), ([215, 222], [228, 227, 226]))

    def test_7_rounding_moves_scores_both_ways(self):
        rows = [r for r in self.of(base_model="Qwen3.5-2B") if r["public300_4bit"] and r["public300_bf16"]]
        moves = [int(r["public300_4bit"]) - int(r["public300_bf16"]) for r in rows]
        self.assertEqual((sum(m > 0 for m in moves), sum(m < 0 for m in moves), max(map(abs, moves))), (13, 13, 9))
        self.assertEqual([self.runs[r]["best_valid_loss"] for r in ("2b-lr2e-4-s11", "2b-base-s11")], ["0.11608", "0.11353"])

    def test_8_time_and_money(self):
        saved = [int(r["steps_left"]) * float(r["minutes"]) / int(r["steps_run"]) for r in self.runs.values() if int(r["steps_left"]) > 20]
        self.assertEqual((len(saved), round(sum(saved) / 60)), (29, 11))
        self.assertEqual(self.runs["4b-3ep-s11"]["minutes_saved"], "92")
        self.assertEqual(self.runs["4b-r9"]["minutes"], "82.6")
        self.assertEqual(round(sum(float(r["minutes"]) for r in self.runs.values()) / 60), 84)

    def test_9_the_arms_of_round_4(self):
        self.assertEqual([self.runs[r]["public300_4bit"] for r in ("4b-r3-s7", "4b-r3-s11", "4b-r4a", "4b-r4b", "4b-r4c", "4b-r4d-s7", "4b-r4d-s11")], ["232", "221", "213", "216", "210", "218", "219"])


if __name__ == "__main__":
    unittest.main()
