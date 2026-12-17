"""Protect the synthetic timing contract without using any frozen input."""

import json
import subprocess
import sys
import unittest

import pandas as pd

from src.part8.label_maturity import build_matured_outcome_view
from src.part8_public.simulate_label_delay import demonstration, simulate_at_cutoff


def score(frame, cutoff="2026-01-01T04:00:00Z", delay=2, min_support=1):
    return simulate_at_cutoff(frame, as_of=cutoff, delay_hours=delay,
                              min_fraud_support=min_support)


class SyntheticLabelDelay(unittest.TestCase):
    def test_cutoff_split_differs_from_tag_only_view(self):
        frame = demonstration()
        old_view = build_matured_outcome_view(frame, "SIMULATED_DELAY")
        self.assertEqual(len(old_view), 6)  # Old tagging does not enforce an observation cutoff.
        result = score(frame)
        self.assertEqual(result["metrics"]["label_mode"], "SIMULATED_DELAY")
        self.assertEqual(result["metrics"]["support"], 3)
        self.assertEqual(result["metrics"]["fraud_support"], 1)
        self.assertEqual(result["future_event_rows"], 1)
        self.assertEqual(result["pending_outcome_rows"], 2)
        self.assertEqual(result["due_outcome_rows"], 3)
        self.assertEqual(result["metrics"]["pr_auc"], 1.0)
        self.assertEqual(score(frame, "2026-01-01T11:00:00+07:00"), result)

    def test_unseen_outcomes_cannot_change_scores(self):
        frame = demonstration()
        baseline = score(frame)
        frame["fraud_label"] = frame["fraud_label"].astype(object)
        frame.loc[3:, "fraud_label"] = ["late", 999, None]
        frame.loc[3:, "risk_score"] = float("inf")
        self.assertEqual(score(frame), baseline)
        self.assertEqual(score(frame.sample(frac=1, random_state=7)), baseline)

    def test_exact_zero_delay_and_tied_score_repeatability(self):
        frame = demonstration()
        frame["risk_score"] = .5
        result = score(frame, delay=0)
        self.assertEqual(result["due_outcome_rows"], 5)
        self.assertEqual(result["pending_outcome_rows"], 0)
        self.assertEqual(result["future_event_rows"], 1)
        self.assertEqual(result, score(frame.sample(frac=1, random_state=5), delay=0))

    def test_support_and_missingness_do_not_invent_negative_labels(self):
        frame = demonstration()
        frame.loc[0, "fraud_label"] = pd.NA
        frame.loc[2, "risk_score"] = pd.NA
        result = score(frame)
        self.assertEqual(result["due_missing_label_rows"], 1)
        self.assertEqual(result["due_labeled_missing_score_rows"], 1)
        self.assertEqual(result["metrics"]["support"], 1)
        self.assertEqual(result["metrics"]["status"], "INSUFFICIENT_SUPPORT")
        self.assertIsNone(result["metrics"]["pr_auc"])
        early = score(frame, cutoff="2025-12-31T23:00:00Z")
        self.assertEqual(early["metrics"]["support"], 0)
        self.assertEqual(early["future_event_rows"], 6)
        self.assertIsNone(early["metrics"]["prevalence"])

    def test_validation_and_cli(self):
        frame = demonstration()
        for cutoff, delay in [("2026-01-01", 2), ("2026-01-01T04:00:00Z", -1),
                              ("2026-01-01T04:00:00Z", True)]:
            with self.assertRaises(ValueError):
                score(frame, cutoff=cutoff, delay=delay)
        frame["fraud_label"] = frame["fraud_label"].astype(float)
        frame.loc[0, "fraud_label"] = .25
        with self.assertRaisesRegex(ValueError, "binary"):
            score(frame)
        cmd = [sys.executable, "-B", "-m", "src.part8_public.simulate_label_delay"]
        ran = subprocess.run(cmd, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(ran.stdout), score(demonstration()))
