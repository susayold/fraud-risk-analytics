"""Aggregate-only calibration shadow on built-in synthetic fixtures."""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss


FIXTURES = (
    "valid",
    "ranking-only",
    "no-valid-pairs",
    "outside-range",
    "infinite-score",
    "fractional-label",
    "nonnumeric-label",
)


def _evaluate_fixture(frame, score_status, bins):
    if score_status == "RANKING_ONLY":
        return {
            "status": "NOT_APPLICABLE",
            "support": len(frame),
            "brier": None,
            "log_loss": None,
            "ece": None,
        }
    if score_status != "PROBABILITY_USABLE":
        raise ValueError("Unknown fixture score status")
    if not isinstance(bins, int) or isinstance(bins, bool) or bins < 1:
        raise ValueError("Bins must be a positive integer")

    labels = pd.to_numeric(frame["fraud_label"], errors="coerce")
    scores = pd.to_numeric(frame["risk_score"], errors="coerce")
    if (frame["fraud_label"].notna() & ~labels.isin([0, 1])).any():
        raise ValueError("Expected binary labels (0 or 1) or missing outcomes")
    if (frame["risk_score"].notna() & ~scores.between(0, 1).fillna(False)).any():
        raise ValueError("Expected finite scores in [0, 1] or missing scores")
    usable = labels.notna() & scores.notna()
    labels = labels[usable].astype(int)
    scores = scores[usable]

    if labels.empty:
        return {
            "status": "INSUFFICIENT_SUPPORT",
            "support": 0,
            "brier": None,
            "log_loss": None,
            "ece": None,
        }

    reliability = []
    ece = 0.0
    edges = np.linspace(0, 1, bins + 1)
    for left, right in zip(edges[:-1], edges[1:], strict=True):
        mask = scores.ge(left) & (scores.lt(right) if right < 1 else scores.le(right))
        if mask.any():
            mean_score, event_rate = (
                float(scores[mask].mean()),
                float(labels[mask].mean()),
            )
            ece += float(mask.mean()) * abs(mean_score - event_rate)
            reliability.append(
                {
                    "bin_left": float(left),
                    "bin_right": float(right),
                    "count": int(mask.sum()),
                    "mean_score": mean_score,
                    "observed_rate": event_rate,
                }
            )
    return {
        "status": "PASS",
        "support": len(labels),
        "brier": float(brier_score_loss(labels, scores)),
        "log_loss": float(log_loss(labels, scores, labels=[0, 1])),
        "ece": ece,
        "reliability_bins": reliability,
    }


def run_fixture(name, bins=10):
    """Run only the named, hard-coded fixture and return aggregate diagnostics."""
    if name not in FIXTURES:
        raise ValueError("Unknown built-in fixture")
    score_status = "PROBABILITY_USABLE"
    if name == "valid":
        frame = pd.DataFrame(
            {
                "risk_score": [0, 0.25, 0.50, 0.75, 1, None, 0.40],
                "fraud_label": [0, 0, 1, 0, 1, 1, None],
            }
        )
    elif name == "ranking-only":
        score_status = "RANKING_ONLY"
        frame = pd.DataFrame({"risk_score": [0.35, 0.80]})
    elif name == "no-valid-pairs":
        frame = pd.DataFrame({"risk_score": [None, 0.50], "fraud_label": [1, None]})
    else:
        score, label = {
            "outside-range": (1.01, 1),
            "infinite-score": (float("inf"), 0),
            "fractional-label": (0.35, 0.5),
            "nonnumeric-label": (0.35, "not-a-label"),
        }[name]
        frame = pd.DataFrame({"risk_score": [score], "fraud_label": [label]})

    preview = {
        "claim_class": "SYNTHETIC_CALIBRATION_SHADOW",
        "fixture": name,
        "score_status": score_status,
        "input_rows": len(frame),
        "runtime_lineage_verified": False,
        "production_authorized": False,
    }
    try:
        result = _evaluate_fixture(frame, score_status, bins)
    except ValueError as exc:
        return {**preview, "status": "REJECTED", "reason": str(exc), "support": None}
    return {**preview, **result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", choices=FIXTURES, default="valid")
    parser.add_argument("--bins", type=int, choices=(1, 2, 10), default=10)
    args = parser.parse_args(argv)
    result = run_fixture(args.fixture, args.bins)
    print(json.dumps(result, allow_nan=False, indent=2))
    return int(result["status"] == "REJECTED")


if __name__ == "__main__":
    raise SystemExit(main())
