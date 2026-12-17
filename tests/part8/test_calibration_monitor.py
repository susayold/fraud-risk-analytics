import unittest

import pandas as pd

from src.part8.calibration_monitor import evaluate_calibration
from test_helpers import fixture_frame


class CalibrationTests(unittest.TestCase):
    def test_ranking_only_skips_calibration(self):
        self.assertEqual(evaluate_calibration(fixture_frame(10), score_status="RANKING_ONLY")["status"], "NOT_APPLICABLE")

    def test_probability_status_reports_ece(self):
        result = evaluate_calibration(fixture_frame(80), score_status="PROBABILITY_USABLE")
        self.assertIn("ece", result)

    def test_malformed_nonmissing_values_do_not_become_valid_observations(self):
        for column, bad in [("fraud_label", 0.5), ("fraud_label", 2), ("fraud_label", "bad"),
                            ("risk_score", -0.1), ("risk_score", 1.01), ("risk_score", float("inf")),
                            ("risk_score", "not a probability")]:
            with self.subTest(column=column, bad=bad):
                frame = pd.DataFrame({"fraud_label": [0, 1], "risk_score": [0.2, 0.8]}, dtype=object)
                frame.loc[0, column] = bad
                with self.assertRaises(ValueError):
                    evaluate_calibration(frame, score_status="PROBABILITY_USABLE")

    def test_endpoints_and_missing_pairs_preserve_support(self):
        frame = pd.DataFrame({"fraud_label": [0, 1, None, 1], "risk_score": [0.0, 1.0, 0.2, None]})
        result = evaluate_calibration(frame, score_status="PROBABILITY_USABLE")
        self.assertEqual(result["support"], 2)
        self.assertEqual(result["ece"], 0)
        self.assertEqual(result["brier"], 0)

    def test_empty_bin_configuration_is_not_a_zero_calibration_error(self):
        for bins in (0, -1, True, 1.5):
            with self.subTest(bins=bins), self.assertRaises(ValueError):
                evaluate_calibration(fixture_frame(10), score_status="PROBABILITY_USABLE", bins=bins)
