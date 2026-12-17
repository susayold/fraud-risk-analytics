"""Test synthetic metrics, explicit rejection and a stdout-only CLI."""

import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from src.part8_public.calibration_shadow import run_fixture


ROOT = Path(__file__).resolve().parents[2]


class CalibrationShadowTests(unittest.TestCase):
    def cli(self, directory, *args):
        code = "import sys;sys.path.insert(0,sys.argv.pop(1));from src.part8_public.calibration_shadow import main;raise SystemExit(main())"
        return subprocess.run(
            [sys.executable, "-B", "-c", code, str(ROOT), *args],
            cwd=directory,
            check=False,
            capture_output=True,
            text=True,
        )

    def test_valid_result_matches_independent_calculation(self):
        expected_log_loss = -(math.log(0.75) + math.log(0.50) + math.log(0.25)) / 5
        for bins, ece in ((1, 0.10), (2, 0.10), (10, 0.30)):
            with self.subTest(bins=bins):
                preview = run_fixture("valid", bins)
                self.assertEqual(preview["status"], "PASS")
                self.assertEqual((preview["input_rows"], preview["support"]), (7, 5))
                self.assertAlmostEqual(preview["brier"], 0.175)
                self.assertAlmostEqual(preview["log_loss"], expected_log_loss)
                self.assertAlmostEqual(preview["ece"], ece)
                self.assertEqual(
                    sum(x["count"] for x in preview["reliability_bins"]), 5
                )
                self.assertEqual(preview["reliability_bins"][-1]["bin_right"], 1)
                self.assertFalse(preview["runtime_lineage_verified"])
                self.assertFalse(preview["production_authorized"])

    def test_ranking_only_and_missing_pairs_do_not_claim_metrics(self):
        for name, status, support in (
            ("ranking-only", "NOT_APPLICABLE", 2),
            ("no-valid-pairs", "INSUFFICIENT_SUPPORT", 0),
        ):
            result = run_fixture(name)
            self.assertEqual((result["status"], result["support"]), (status, support))
            self.assertEqual(
                tuple(result[k] for k in ("brier", "log_loss", "ece")),
                (None, None, None),
            )

    def test_malformed_fixture_reports_rejection_without_metrics(self):
        for name in (
            "outside-range",
            "infinite-score",
            "fractional-label",
            "nonnumeric-label",
        ):
            with self.subTest(name=name):
                self.assertEqual(run_fixture(name)["status"], "REJECTED")
                self.assertNotIn("brier", run_fixture(name))
        self.assertEqual(run_fixture("valid", 0)["status"], "REJECTED")

    def test_cli_never_accepts_files_or_creates_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            before = list(Path(tmp).iterdir())
            success = self.cli(tmp, "--fixture", "valid")
            failure = self.cli(tmp, "--fixture", "fractional-label")
            no_file = self.cli(tmp, "--input", "data.csv")
            self.assertEqual(
                (success.returncode, failure.returncode, no_file.returncode), (0, 1, 2)
            )
            self.assertEqual(
                json.loads(success.stdout)["claim_class"],
                "SYNTHETIC_CALIBRATION_SHADOW",
            )
            self.assertEqual(json.loads(failure.stdout)["status"], "REJECTED")
            self.assertIn("unrecognized arguments", no_file.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), before)


if __name__ == "__main__":
    unittest.main()
