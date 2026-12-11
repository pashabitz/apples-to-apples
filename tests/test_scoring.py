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
from typing import cast
from unittest.mock import patch
from zoneinfo import ZoneInfo

import httpx2
from anthropic import Anthropic
from pydantic import ValidationError
from typesafe_sdk import TypeSafeClient

from scoring import score_nouns as driver
from scoring.analysis import analyze_scores, format_score_analysis
from scoring.grading import NounScore, ScoringModel, score_nouns, validate_criteria


class ScoringTests(unittest.TestCase):
    def test_requests_each_noun_with_ordered_criteria_and_translates_scores(self):
        requests = []

        def respond(request):
            body = json.loads(request.content)
            requests.append(body)
            score = 0.0 if len(requests) == 1 else 3.5
            return httpx2.Response(200, json={
                "model": "jev-1.14.0",
                "answers": {
                    "fit": {
                        "type": "score",
                        "score": score,
                        "confidence": 0.8,
                        "legend": {str(i): f"Level {i + 1}" for i in range(5)},
                        "probabilities": {"0": 1.0, "1": 0.0, "2": 0.0, "3": 0.0, "4": 0.0},
                    },
                },
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        client = TypeSafeClient(
            api_key="test-key", model="jev-latest", transport=httpx2.MockTransport(respond)
        )
        criteria = {str(i): f"Level {i}" for i in range(5, 0, -1)}
        with patch("scoring.grading.TypeSafeClient", return_value=client):
            result = score_nouns(criteria, "mysterious", ["clock", "room"], "jev")

        self.assertEqual(result, {"clock": 1, "room": 5})
        self.assertEqual(len(requests), 2)
        for request, noun in zip(requests, ["clock", "room"]):
            self.assertEqual(request["model"], "jev-latest")
            self.assertEqual(request["state"], {"noun": noun, "adjective": "mysterious"})
            self.assertEqual(request["questions"]["fit"]["type"], "score")
            instructions = request["questions"]["fit"]["instructions"]
            self.assertIn("using the rubric's thresholds", instructions)
            self.assertIn("Select the highest score when its criterion is met", instructions)
            self.assertEqual(
                request["questions"]["fit"]["criteria"], [f"Level {i}" for i in range(1, 6)]
            )

    def test_invalid_inputs_do_not_call_api(self):
        valid = {i: f"Level {i}" for i in range(1, 6)}
        cases = [
            ({}, "bright", ["clock"]),
            ({**valid, 5: ""}, "bright", ["clock"]),
            ({str(i): [] for i in range(1, 6)}, "bright", ["clock"]),
            ({str(i): ["text", 7] for i in range(1, 6)}, "bright", ["clock"]),
            (valid, " ", ["clock"]),
            (valid, "bright", []),
            (valid, "bright", ["clock", "clock"]),
        ]
        with patch("scoring.grading.TypeSafeClient") as client, patch("scoring.grading.structured_output") as haiku:
            for criteria, adjective, nouns in cases:
                with self.subTest(criteria=criteria, adjective=adjective, nouns=nouns):
                    with self.assertRaises(ValueError):
                        score_nouns(criteria, adjective, nouns)
            with self.assertRaisesRegex(ValueError, "Unknown scoring model"):
                score_nouns(valid, "bright", ["clock"], cast(ScoringModel, "other"))
            client.assert_not_called()
            haiku.assert_not_called()

    def test_haiku_requests_one_structured_score_per_noun_by_default(self):
        criteria = {str(i): [f"Level {i}", "detail"] for i in range(5, 0, -1)}
        with patch(
            "scoring.grading.structured_output",
            side_effect=[NounScore(score=1), NounScore(score=5)],
        ) as haiku:
            result = score_nouns(criteria, "mysterious", ["clock", "room"])
        self.assertEqual(result, {"clock": 1, "room": 5})
        self.assertEqual(haiku.call_count, 2)
        for call, noun in zip(haiku.call_args_list, ["clock", "room"]):
            prompt, schema = call.args
            self.assertIs(schema, NounScore)
            self.assertIn("Select the highest score when its criterion is met", prompt)
            payload = json.loads(prompt.split("\n", 2)[2])
            self.assertEqual(payload["criteria"], {str(i): f"Level {i}\ndetail" for i in range(1, 6)})
            self.assertEqual(payload["adjective"], "mysterious")
            self.assertEqual(payload["noun"], noun)

    def test_haiku_score_validation_and_api_errors(self):
        for value in (0, 6, 1.5, True, "3"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                NounScore(score=value)
        with patch("scoring.grading.structured_output", side_effect=RuntimeError("API failed")):
            with self.assertRaisesRegex(RuntimeError, "API failed"):
                score_nouns({i: str(i) for i in range(1, 6)}, "bright", ["clock"])

    def test_haiku_sends_structured_schema_and_rejects_out_of_range_response(self):
        requests = []
        scores = iter((2, 6, 6, 6))

        def respond(request):
            requests.append(json.loads(request.content))
            return httpx2.Response(200, json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": "claude-haiku-4-5-20251001",
                "content": [{"type": "text", "text": json.dumps({"score": next(scores)})}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        def client():
            return Anthropic(
                api_key="test-key",
                http_client=httpx2.Client(transport=httpx2.MockTransport(respond)),
            )

        criteria = {i: f"Level {i}" for i in range(1, 6)}
        with patch("claude.Anthropic", side_effect=client):
            self.assertEqual(score_nouns(criteria, "bright", ["clock"]), {"clock": 2})
            with self.assertLogs("claude", "WARNING"), self.assertRaises(ValidationError):
                score_nouns(criteria, "bright", ["clock"])
        self.assertEqual(len(requests), 4)
        request = requests[0]
        self.assertEqual(request["model"], "claude-haiku-4-5-20251001")
        output_format = request["output_config"]["format"]
        self.assertEqual(output_format["type"], "json_schema")
        self.assertEqual(output_format["schema"]["properties"]["score"]["type"], "integer")

    def test_new_and_legacy_criteria_reconstruct_same_text(self):
        lines = {str(i): [f"Level {i}", "Examples:", "- example"] for i in range(1, 6)}
        legacy = {key: "\n".join(value) for key, value in lines.items()}
        self.assertEqual(validate_criteria(lines), validate_criteria(legacy))

    def test_rounding_boundaries_and_invalid_scores(self):
        scores = iter([0.0, 0.499, 0.5, 3.5, 4.0, 4.1])

        def respond(request):
            return httpx2.Response(200, json={
                "model": "jev-1.14.0",
                "answers": {
                    "fit": {
                        "type": "score",
                        "score": next(scores),
                        "confidence": 0.8,
                        "legend": {str(i): f"Level {i + 1}" for i in range(5)},
                        "probabilities": {"0": 1.0, "1": 0.0, "2": 0.0, "3": 0.0, "4": 0.0},
                    },
                },
                "usage": {"input_tokens": 1, "output_tokens": 1},
            })

        client = TypeSafeClient(
            api_key="test-key", model="jev-latest", transport=httpx2.MockTransport(respond)
        )
        invalid_client = TypeSafeClient(
            api_key="test-key", model="jev-latest", transport=httpx2.MockTransport(respond)
        )
        criteria = {i: f"Level {i}" for i in range(1, 6)}
        with patch("scoring.grading.TypeSafeClient", side_effect=[client, invalid_client]):
            result = score_nouns(criteria, "bright", ["a", "b", "c", "d", "e"], "jev")
            self.assertEqual(result, {"a": 1, "b": 1, "c": 2, "d": 5, "e": 5})
            with self.assertRaises(ValueError):
                score_nouns(criteria, "bright", ["invalid"], "jev")


class DriverTests(unittest.TestCase):
    def test_analysis_matches_nouns_and_reports_distribution(self):
        first = {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5}
        second = {"e": 1, "d": 2, "c": 3, "b": 4, "a": 5}
        analysis = analyze_scores(first, second)
        self.assertAlmostEqual(analysis["mean_absolute_difference"], 2.4)
        for key in ("criteria_1", "criteria_2"):
            distribution = analysis[key]
            self.assertEqual(distribution["mean"], 3.0)
            self.assertAlmostEqual(distribution["population_standard_deviation"], 2 ** 0.5)
            self.assertAlmostEqual(distribution["total_variation_from_uniform"], 0.0)
            self.assertEqual(
                distribution["counts_by_score"],
                {str(i): {"count": 1, "percent": 20.0} for i in range(1, 6)},
            )

    def test_analysis_constant_scores_and_mismatched_nouns(self):
        analysis = analyze_scores({"a": 2, "b": 2}, {"b": 5, "a": 5})
        self.assertEqual(analysis["mean_absolute_difference"], 3.0)
        self.assertAlmostEqual(analysis["criteria_1"]["total_variation_from_uniform"], 0.8)
        self.assertEqual(analysis["criteria_1"]["counts_by_score"]["2"], {"count": 2, "percent": 100.0})
        self.assertEqual(analysis["criteria_1"]["counts_by_score"]["1"], {"count": 0, "percent": 0.0})
        for first, second in (({}, {}), ({"a": 1}, {"b": 1}), ({"a": 1.5}, {"a": 2})):
            with self.subTest(first=first, second=second), self.assertRaises(ValueError):
                analyze_scores(first, second)
        self.assertEqual(analyze_scores({"a": 1}, {"a": 2})["mean_absolute_difference"], 1.0)
        self.assertEqual(analyze_scores({"a": 3}, {"a": 3})["mean_absolute_difference"], 0.0)
        self.assertEqual(analyze_scores({"a": 1}, {"a": 5})["mean_absolute_difference"], 4.0)

    def test_analysis_format_displays_both_distributions_and_difference(self):
        first = {"a": 1, "b": 2, "c": 2}
        second = {"a": 5, "b": 4, "c": 4}
        report = format_score_analysis(analyze_scores(first, second))
        self.assertIn("Score analysis (3 nouns)", report)
        self.assertIn("Mean absolute difference: 2.67", report)
        self.assertIn("0 means identical scores; 4 is the maximum difference", report)
        self.assertNotIn("Pearson", report)
        self.assertIn("higher means stronger fit to the adjective", report)
        self.assertIn("higher means more spread, lower means less", report)
        self.assertIn("0 means evenly distributed; higher means less even", report)
        self.assertIn("1 is the weakest fit and 5 the strongest; higher counts mean more nouns", report)
        self.assertIn("Criteria 1:\n  Mean: 1.67", report)
        self.assertIn("Criteria 2:\n  Mean: 4.33", report)
        self.assertIn("Population standard deviation: 0.47", report)
        self.assertIn("Total variation from uniform: 0.60", report)
        self.assertIn("Bar (# = 1 noun)", report)
        self.assertIn("      1      1    33.3%  #\n", report)
        self.assertIn("      2      2    66.7%  ##\n", report)
        self.assertIn("      3      0     0.0%\n", report)
        self.assertIn("      5      1    33.3%  #", report)

    def test_pooled_bars_use_shared_scale_and_round_counts(self):
        first = {i: 1 if i < 100 else 2 if i < 150 else 3 if i < 199 else 4 for i in range(200)}
        second = {i: 5 if i < 120 else 4 for i in range(200)}
        report = format_score_analysis(analyze_scores(first, second), pooled=True)
        self.assertIn("Bar (50 # = 120 adjective-noun pairs; rounded)", report)
        self.assertIn(f"      1    100    50.0%  {'#' * 42}\n", report)
        self.assertIn(f"      2     50    25.0%  {'#' * 21}\n", report)
        self.assertIn("      4      1     0.5%\n", report)
        self.assertIn(f"      5    120    60.0%  {'#' * 50}", report)

    def test_pooled_bars_scale_small_counts(self):
        report = format_score_analysis(analyze_scores({'a': 1}, {'a': 5}), pooled=True)
        self.assertIn("Bar (50 # = 1 adjective-noun pair; rounded)", report)
        self.assertEqual(report.count('#' * 50), 2)

    def test_direct_script_help(self):
        result = subprocess.run(
            [sys.executable, str(Path(driver.__file__).resolve()), "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--criteria-dir", result.stdout)
        self.assertIn("--model {haiku,jev}", result.stdout)
        invalid = subprocess.run(
            [sys.executable, str(Path(driver.__file__).resolve()), "rare", "--model", "unknown"],
            capture_output=True, text=True,
        )
        self.assertEqual(invalid.returncode, 2)

    def test_parallel_scoring_and_exact_criteria_copies(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                root = Path("criteria")
                earlier = root / "20261101T013000-0700" / "rare"
                latest = root / "20261101T010000-0800" / "rare"
                earlier.mkdir(parents=True)
                latest.mkdir(parents=True)
                contents = [
                    ('{\n' + ',\n'.join(f'  "{i}": ["first {i}", "more"]' for i in range(1, 6)) + '\n}\n').encode(),
                    ('{' + ', '.join(f'"{i}": "second {i}"' for i in range(1, 6)) + '}').encode(),
                ]
                (latest / "criteria.json").write_bytes(contents[0])
                (latest / "criteria_2.json").write_bytes(contents[1])
                barrier = threading.Barrier(2, timeout=5)
                calls = []
                pass_counts = {}
                lock = threading.Lock()

                def grade(criteria, adjective, nouns, model):
                    calls.append((criteria, adjective, list(nouns), model))
                    rubric = "first" if criteria["1"] == ["first 1", "more"] else "second"
                    with lock:
                        pass_counts[rubric] = pass_counts.get(rubric, 0) + 1
                        pass_number = pass_counts[rubric]
                    barrier.wait()
                    score = (1 if pass_number == 1 else 2) if rubric == "first" else (5 if pass_number == 1 else 3)
                    result = {noun: score for noun in nouns}
                    if rubric == "first" and pass_number == 2:
                        result[nouns[0]] = 1
                    return result

                stdout = io.StringIO()
                Path("scores/20261209T164000/bright").mkdir(parents=True)
                with (
                    patch("sys.argv", ["score_nouns.py", "rare"]),
                    patch("scoring.score_nouns.score_nouns", side_effect=grade),
                    patch("scoring.score_nouns.datetime") as clock,
                    contextlib.redirect_stdout(stdout),
                ):
                    clock.strptime.side_effect = datetime.strptime
                    clock.now.return_value = datetime(
                        2026, 12, 9, 16, 40, tzinfo=ZoneInfo("America/Los_Angeles")
                    )
                    driver.main()
                output = Path("scores/20261209T164000/rare")
                self.assertEqual((output / "criteria.json").read_bytes(), contents[0])
                self.assertEqual((output / "criteria_2.json").read_bytes(), contents[1])
                self.assertEqual(len(calls), 4)
                self.assertTrue(all(call[1:] == calls[0][1:] for call in calls))
                self.assertEqual(calls[0][1], "rare")
                self.assertEqual(len(set(calls[0][2])), 30)
                self.assertEqual(calls[0][3], "haiku")
                first = json.loads((output / "scores.json").read_text())
                second = json.loads((output / "scores_2.json").read_text())
                self.assertEqual(set(first["scores"]), set(calls[0][2]))
                self.assertEqual(set(second["scores"]), set(first["scores"]))
                self.assertEqual(set(first["scores"].values()), {1})
                self.assertEqual(first["scores_2"][calls[0][2][0]], 1)
                self.assertEqual(set(first["scores_2"].values()), {1, 2})
                self.assertAlmostEqual(first["agreement"]["mean_absolute_difference"], 29 / 30)
                self.assertEqual(set(second["scores"].values()), {5})
                self.assertEqual(set(second["scores_2"].values()), {3})
                self.assertEqual(second["agreement"]["mean_absolute_difference"], 2)
                analysis_text = (output / "analysis.json").read_text()
                analysis = json.loads(analysis_text)
                report = stdout.getvalue().split("Score analysis (30 nouns)\n", 1)[1]
                report = "Score analysis (30 nouns)\n" + report.split("\nWriting scores and criteria to ", 1)[0]
                self.assertEqual((output / "analysis.md").read_text(), f"{report}\n")
                self.assertIn("Score analysis (30 nouns)", stdout.getvalue())
                self.assertIn("Mean absolute difference: 4.00", stdout.getvalue())
                self.assertIn("Criteria 1:", stdout.getvalue())
                self.assertIn("Criteria 2:", stdout.getvalue())
                self.assertIn("      1     30   100.0%  " + "#" * 30 + "\n", stdout.getvalue())
                self.assertNotIn(analysis_text, stdout.getvalue())
                self.assertEqual(analysis["noun_count"], 30)
                self.assertEqual(analysis["mean_absolute_difference"], 4.0)
                self.assertNotIn("pearson_correlation", analysis)
                self.assertEqual(analysis["criteria_1"]["counts_by_score"]["1"]["count"], 30)
                self.assertEqual(analysis["criteria_2"]["counts_by_score"]["5"]["percent"], 100)
            finally:
                os.chdir(original)

    def test_latest_directory_supports_old_and_new_timestamp_formats(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            root = Path(temporary).resolve()
            for name in (
                "20261209T120000-0800", "20261209T130000", "not-a-timestamp",
            ):
                (root / name / "rare").mkdir(parents=True)
            (root / "20261209T150000" / "bright").mkdir(parents=True)
            self.assertEqual(
                driver._latest_criteria_directory(root, "rare"), root / "20261209T130000" / "rare"
            )
            (root / "20261209T140000-0800" / "rare").mkdir(parents=True)
            self.assertEqual(
                driver._latest_criteria_directory(root, "rare"), root / "20261209T140000-0800" / "rare"
            )
            with self.assertRaises(FileNotFoundError):
                driver._latest_criteria_directory(root, "absent")

    def test_latest_directory_handles_fall_back_with_offset_free_timestamp(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            root = Path(temporary).resolve()
            (root / "20261101T013000-0700" / "rare").mkdir(parents=True)
            (root / "20261101T010000" / "rare").mkdir(parents=True)
            self.assertEqual(
                driver._latest_criteria_directory(root, "rare"), root / "20261101T010000" / "rare"
            )

    def test_latest_directory_rejects_adjective_symlink_outside_timestamp(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            root = Path(temporary).resolve()
            outside = root / "outside"
            outside.mkdir()
            timestamp = root / "20261209T120000"
            timestamp.mkdir()
            (timestamp / "rare").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                driver._latest_criteria_directory(root, "rare")

    def test_explicit_and_missing_directories(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as temporary:
            original = Path.cwd()
            try:
                os.chdir(temporary)
                Path("criteria/20261209T040000/rare").mkdir(parents=True)
                explicit = Path("selected")
                explicit.mkdir()
                for name in ("criteria.json", "criteria_2.json"):
                    (explicit / name).write_text(json.dumps({str(i): str(i) for i in range(1, 6)}))
                with (
                    patch("sys.argv", ["score_nouns.py", "rare", "--criteria-dir", str(explicit), "--model", "jev"]),
                    patch("scoring.score_nouns.score_nouns", return_value={"noun": 3}) as grade,
                    contextlib.redirect_stdout(io.StringIO()),
                ):
                    driver.main()
                    self.assertEqual(grade.call_count, 4)
                    self.assertTrue(all(call.args[3] == "jev" for call in grade.call_args_list))
                for args in (
                    ["score_nouns.py", "absent", "--criteria-dir", str(explicit)],
                    ["score_nouns.py", "rare", "--criteria-dir", "missing"],
                    ["score_nouns.py", "absent"],
                ):
                    with patch("sys.argv", args), self.assertRaises(FileNotFoundError):
                        driver.main()
            finally:
                os.chdir(original)


if __name__ == "__main__":
    unittest.main()
