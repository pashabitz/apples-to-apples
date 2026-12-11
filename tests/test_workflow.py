import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import run_workflow


class CombinedWorkflowTests(unittest.TestCase):
    def test_batch_uses_shared_samples_and_saves_combined_outputs(self):
        samples = [["shared"] + [f"{prefix} {i}" for i in range(29)] for prefix in ("first", "second")]
        calls = []
        barriers = {adjective: threading.Barrier(2, timeout=5) for adjective in ("awkward", "cowardly")}
        pass_counts = {}
        lock = threading.Lock()

        def aspects(adjective, nouns):
            calls.append(("aspects", adjective, list(nouns)))
            return "first", "second"

        def generate(adjective, nouns, aspect):
            calls.append((aspect, adjective, list(nouns)))
            if aspect == "first":
                return {i: f"First {i}\nline" for i in range(1, 6)}, f"first prompt: {adjective}\n\nsample\n"
            return {i: f"Alternative {i}" for i in range(1, 6)}, f"second prompt: {adjective}\n\nsample\n"

        def grade(criteria, adjective, nouns, model):
            calls.append(("grade", adjective, list(nouns)))
            self.assertEqual(model, "haiku")
            rubric = criteria[1]
            with lock:
                key = (adjective, rubric)
                pass_counts[key] = pass_counts.get(key, 0) + 1
                pass_number = pass_counts[key]
            barriers[adjective].wait()
            score = (1 if adjective == "awkward" else 2) if criteria[1].startswith("First") else (
                5 if adjective == "awkward" else 3
            )
            if pass_number == 2:
                score = score + 1 if score < 5 else 4
            return {noun: score for noun in nouns}

        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                stdout = io.StringIO()
                with (
                    patch("sys.argv", ["run_workflow.py", "--count", "2"]),
                    patch("run_workflow.sample_nouns", side_effect=samples),
                    patch("criteria_gen.generate_criteria.generate_aspects", side_effect=aspects),
                    patch("criteria_gen.generate_criteria.generate_grading_criteria_with_prompt", side_effect=generate),
                    patch("scoring.score_nouns.score_nouns", side_effect=grade),
                    patch("run_workflow.datetime") as clock,
                    contextlib.redirect_stdout(stdout),
                ):
                    clock.now.return_value = datetime(2026, 12, 9, 19, 30, tzinfo=ZoneInfo("America/Los_Angeles"))
                    run_workflow.main()
                root = Path("output/20261209T193000")
                for adjective in ("awkward", "cowardly"):
                    for message in (
                        "Processing...",
                        "Selected 30 nouns for calibration and scoring.",
                        "Choosing distinct aspects with Claude...",
                        "Generating first criteria with Claude...",
                        "Generating alternative criteria with Claude...",
                        "Scoring both criteria with haiku...",
                        "Score analysis:",
                        f"Wrote results to {(root / adjective).resolve()}",
                    ):
                        self.assertIn(f"[{adjective}] {message}", stdout.getvalue())
                    adjective_calls = [call for call in calls if call[1] == adjective]
                    nouns = adjective_calls[0][2]
                    self.assertIn(nouns, samples)
                    directory = root / adjective
                    self.assertEqual(
                        {path.name for path in directory.iterdir()},
                        {"criteria_1.json", "criteria_2.json", "analysis.json", "analysis.md"},
                    )
                    first_score, second_score = (1, 5) if adjective == "awkward" else (2, 3)
                    for index, name, score in ((1, "first", first_score), (2, "second", second_score)):
                        data = json.loads((directory / f"criteria_{index}.json").read_text())
                        self.assertEqual(data["prompt"], [f"{name} prompt: {adjective}", "", "sample", ""])
                        self.assertEqual("\n".join(data["prompt"]), f"{name} prompt: {adjective}\n\nsample\n")
                        self.assertEqual(data["scores"], {noun: score for noun in nouns})
                        second_pass = score + 1 if score < 5 else 4
                        self.assertEqual(data["scores_2"], {noun: second_pass for noun in nouns})
                        self.assertEqual(data["agreement"]["mean_absolute_difference"], 1)
                        self.assertEqual(data["criteria"]["1"], ["First 1", "line"] if index == 1 else ["Alternative 1"])
                    analysis = json.loads((directory / "analysis.json").read_text())
                    self.assertEqual(analysis["noun_count"], 30)
                    self.assertEqual(analysis["mean_absolute_difference"], abs(first_score - second_score))
                    report = (directory / "analysis.md").read_text()
                    self.assertTrue(report.startswith("Score analysis (30 nouns)\n"))
                    self.assertIn(report.rstrip("\n"), stdout.getvalue())
                    self.assertEqual([call[0] for call in adjective_calls[:3]], ["aspects", "first", "second"])
                    self.assertEqual(len(adjective_calls), 7)
                    self.assertTrue(all(call[2] == nouns for call in adjective_calls))
                global_analysis = json.loads((root / "analysis.json").read_text())
                self.assertEqual(global_analysis["noun_count"], 60)
                self.assertEqual(global_analysis["mean_absolute_difference"], 2.5)
                for key, mean, std, score_values in (
                    ("criteria_1", 1.5, 0.5, (1, 2)),
                    ("criteria_2", 4.0, 1.0, (3, 5)),
                ):
                    distribution = global_analysis[key]
                    self.assertEqual(distribution["mean"], mean)
                    self.assertEqual(distribution["population_standard_deviation"], std)
                    self.assertAlmostEqual(distribution["total_variation_from_uniform"], 0.6)
                    for score in range(1, 6):
                        count = 30 if score in score_values else 0
                        self.assertEqual(
                            distribution["counts_by_score"][str(score)],
                            {"count": count, "percent": count * 100 / 60},
                        )
                global_report = (root / "analysis.md").read_text()
                self.assertTrue(global_report.startswith("Score analysis (60 adjective-noun pairs)\n"))
                self.assertIn("Average difference per adjective-noun pair", global_report)
                self.assertIn("Bar (50 # =", global_report)
                bars = [line.split()[-1] for line in global_report.splitlines()
                        if line.split() and set(line.split()[-1]) == {'#'}]
                self.assertEqual(max(map(len, bars)), 50)
                self.assertIn(global_report.rstrip("\n"), stdout.getvalue())
            finally:
                os.chdir(original)

    def test_single_adjective_and_invalid_counts(self):
        self.assertEqual(run_workflow.select_adjectives(2), ["awkward", "cowardly"])
        card_count = len(run_workflow.GREEN_CARDS_PATH.read_text().splitlines())
        for value in (0, -1, card_count + 1):
            with self.subTest(value=value), self.assertRaises(ValueError):
                run_workflow.select_adjectives(value)

    def test_single_adjective_samples_and_scores_same_nouns(self):
        criteria = {i: f"Level {i}" for i in range(1, 6)}
        generated = [(criteria, "prompt 1"), (criteria, "prompt 2")]
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                with (
                    patch("sys.argv", ["run_workflow.py", "--adjective", "rare", "--model", "jev",
                                       "--strategy", "literal_vs_tongue_in_cheek"]),
                    patch("run_workflow.generate_rubrics", return_value=generated) as generate,
                    patch("run_workflow.score_rubrics") as score,
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    score.side_effect = lambda rubrics, adjective, nouns, model: [
                        ({noun: value for noun in nouns}, {noun: value for noun in nouns}) for value in (1, 5)
                    ]
                    run_workflow.main()
                adjective, nouns, strategy = generate.call_args.args
                self.assertEqual(adjective, "rare")
                self.assertEqual(strategy, "literal_vs_tongue_in_cheek")
                self.assertEqual(len(set(nouns)), 30)
                self.assertEqual(score.call_args.args, ([criteria, criteria], adjective, nouns, "jev"))
                directory = next(Path("output").iterdir()) / "rare"
                self.assertEqual(set(json.loads((directory / "criteria_1.json").read_text())["scores"]), set(nouns))
                self.assertEqual(
                    json.loads((directory / "analysis.json").read_text()),
                    json.loads((directory.parent / "analysis.json").read_text()),
                )
            finally:
                os.chdir(original)

    def test_completed_adjectives_survive_later_failure(self):
        criteria = {i: f"Level {i}" for i in range(1, 6)}
        completed = threading.Event()
        write_analysis = run_workflow.write_score_analysis

        def generate(adjective, nouns, strategy):
            if adjective == "cowardly":
                if not completed.wait(timeout=5):
                    raise TimeoutError("First adjective did not finish")
                raise RuntimeError("API failed")
            return [(criteria, "a"), (criteria, "b")]

        def write_and_signal(directory, analysis, report):
            write_analysis(directory, analysis, report)
            completed.set()

        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                with (
                    patch("sys.argv", ["run_workflow.py", "--count", "2"]),
                    patch("run_workflow.generate_rubrics", side_effect=generate),
                    patch("run_workflow.score_rubrics", side_effect=lambda rubrics, adjective, nouns, model: [
                        ({noun: 3 for noun in nouns}, {noun: 3 for noun in nouns}),
                        ({noun: 4 for noun in nouns}, {noun: 4 for noun in nouns}),
                    ]),
                    patch("run_workflow.write_score_analysis", side_effect=write_and_signal),
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(io.StringIO()),
                    self.assertRaisesRegex(RuntimeError, "API failed"),
                ):
                    run_workflow.main()
                root = next(Path("output").iterdir())
                self.assertTrue((root / "awkward" / "analysis.json").is_file())
                self.assertFalse((root / "cowardly").exists())
                self.assertFalse((root / "analysis.json").exists())
                self.assertFalse((root / "analysis.md").exists())
            finally:
                os.chdir(original)

    def test_incomplete_second_pass_is_rejected_before_writing(self):
        criteria = {i: f"Level {i}" for i in range(1, 6)}
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            directory = Path(temporary) / "rare"
            with (
                patch("run_workflow.sample_nouns", return_value=["a", "b"]),
                patch("run_workflow.generate_rubrics", return_value=[(criteria, "a"), (criteria, "b")]),
                patch("run_workflow.score_rubrics", return_value=[
                    ({"a": 1, "b": 2}, {"a": 1}),
                    ({"a": 1, "b": 2}, {"a": 1, "b": 2}),
                ]),
                contextlib.redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(ValueError, "same non-empty set of nouns"),
            ):
                run_workflow.process_adjective("rare", directory)
            self.assertFalse(directory.exists())

    def test_at_most_five_adjectives_run_concurrently(self):
        barrier = threading.Barrier(5, timeout=5)
        lock = threading.Lock()
        active = 0
        peak = 0
        started = []

        def process(adjective, directory, model, strategy):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
                started.append(adjective)
                first_five = len(started) <= 5
            if first_five:
                barrier.wait()
            with lock:
                active -= 1
            return {"shared": 1}, {"shared": 2}

        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                with (
                    patch("sys.argv", ["run_workflow.py", "--count", "6"]),
                    patch("run_workflow.process_adjective", side_effect=process),
                ):
                    run_workflow.main()
                self.assertEqual(peak, 5)
                self.assertEqual(set(started), set(run_workflow.select_adjectives(6)))
                self.assertEqual(len(started), 6)
            finally:
                os.chdir(original)

    def test_reports_all_in_flight_failures(self):
        barrier = threading.Barrier(2, timeout=5)

        def process(adjective, directory, model, strategy):
            barrier.wait()
            raise RuntimeError(f"{adjective} failed")

        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                stderr = io.StringIO()
                with (
                    patch("sys.argv", ["run_workflow.py", "--count", "2"]),
                    patch("run_workflow.process_adjective", side_effect=process),
                    contextlib.redirect_stderr(stderr),
                    self.assertRaises(RuntimeError),
                ):
                    run_workflow.main()
                self.assertIn("Failed to process awkward: awkward failed", stderr.getvalue())
                self.assertIn("Failed to process cowardly: cowardly failed", stderr.getvalue())
            finally:
                os.chdir(original)

    def test_command_help(self):
        result = subprocess.run(
            [sys.executable, str(Path(run_workflow.__file__).resolve()), "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--adjective", result.stdout)
        self.assertIn("--count", result.stdout)
        self.assertIn("--model {haiku,jev}", result.stdout)
        self.assertIn("--strategy {different_aspects,literal_vs_tongue_in_cheek}", result.stdout)

    def test_requires_exactly_one_valid_option(self):
        cases = (
            [],
            ["rare"],
            ["--adjective", "rare", "--count", "2"],
            ["--count", "rare"],
            ["--count", "0"],
            ["--count", "-1"],
            ["--count", "9999"],
            ["--adjective", "../escape"],
            ["--adjective", ""],
            ["--adjective", "ANALYSIS.JSON"],
            ["--adjective", "analysis.md"],
            ["--adjective", "rare", "--model", "unknown"],
            ["--adjective", "rare", "--strategy", "unknown"],
        )
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                for args in cases:
                    with (
                        self.subTest(args=args),
                        patch("sys.argv", ["run_workflow.py", *args]),
                        patch("run_workflow.process_adjective") as process,
                        contextlib.redirect_stderr(io.StringIO()),
                        self.assertRaises(SystemExit) as error,
                    ):
                        run_workflow.main()
                    self.assertEqual(error.exception.code, 2)
                    process.assert_not_called()
                    self.assertFalse(Path("output").exists())
            finally:
                os.chdir(original)

    def test_numeric_adjective_is_not_treated_as_count(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                with (
                    patch("sys.argv", ["run_workflow.py", "--adjective", "2"]),
                    patch("run_workflow.process_adjective", return_value=({"noun": 1}, {"noun": 2})) as process,
                ):
                    run_workflow.main()
                self.assertEqual(process.call_count, 1)
                self.assertEqual(process.call_args.args[0], "2")
                self.assertEqual(process.call_args.args[1].name, "2")
            finally:
                os.chdir(original)

    def test_existing_run_directory_fails_before_api_calls(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                Path("output/20261209T193000").mkdir(parents=True)
                with (
                    patch("sys.argv", ["run_workflow.py", "--adjective", "rare"]),
                    patch("run_workflow.datetime") as clock,
                    patch("run_workflow.generate_rubrics") as generate,
                ):
                    clock.now.return_value = datetime(2026, 12, 9, 19, 30, tzinfo=ZoneInfo("America/Los_Angeles"))
                    with self.assertRaises(FileExistsError):
                        run_workflow.main()
                    generate.assert_not_called()
            finally:
                os.chdir(original)


if __name__ == "__main__":
    unittest.main()
