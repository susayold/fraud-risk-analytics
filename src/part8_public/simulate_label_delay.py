"""Synthetic delayed-label audit, isolated from the frozen Part 8 replay."""

from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from src.part8.performance_monitor import evaluate_performance


def _utc(value):
    if not isinstance(value, (str, pd.Timestamp)):
        raise ValueError("Use timezone-aware event and cutoff timestamps")
    try:
        parsed = pd.Timestamp(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid event or cutoff timestamp") from exc
    if pd.isna(parsed) or parsed.tzinfo is None:
        raise ValueError("Use timezone-aware event and cutoff timestamps")
    return parsed.tz_convert("UTC")


def simulate_at_cutoff(
    frame: pd.DataFrame,
    *,
    as_of,
    delay_hours: int,
    min_fraud_support: int = 30,
) -> dict:
    """Measure scores whose synthetic outcomes are available by the UTC cutoff."""
    if type(delay_hours) is not int or not 0 <= delay_hours <= 24 * 365:
        raise ValueError("Delay must be a whole number of hours from 0 through 8760")
    if type(min_fraud_support) is not int or min_fraud_support < 1:
        raise ValueError("Minimum fraud support must be a positive integer")
    required = {"source_row_id", "transaction_timestamp", "risk_score", "fraud_label"}
    if not required <= set(frame.columns):
        raise ValueError("Missing synthetic temporal evaluation columns")
    if frame.source_row_id.isna().any() or not frame.source_row_id.is_unique:
        raise ValueError("Synthetic row identifiers must be present and unique")

    cutoff = _utc(as_of)
    events = pd.Series([_utc(value) for value in frame.transaction_timestamp],
                       index=frame.index, dtype="datetime64[ns, UTC]")
    seen = events <= cutoff
    # Equivalent to event + delay <= cutoff without adding to individual timestamps.
    aged = events <= cutoff - pd.Timedelta(hours=delay_hours)
    due = frame.loc[aged, ["source_row_id", "risk_score", "fraud_label"]].copy()
    due["event_utc"] = events.loc[aged]
    # Pick a reproducible order for capped top-k diagnostics when scores tie.
    due = due.sort_values(["event_utc", "source_row_id"], kind="mergesort")
    labels = pd.to_numeric(due.fraud_label, errors="coerce")
    if (due.fraud_label.notna() & ~labels.isin([0, 1])).any():
        raise ValueError("Available fraud labels must be binary or missing")
    scores = pd.to_numeric(due.risk_score, errors="coerce")
    if (due.risk_score.notna() & ~np.isfinite(scores)).any():
        raise ValueError("Available ranking scores must be finite or missing")
    due["risk_score"], due["fraud_label"] = scores, labels
    metrics = evaluate_performance(due, min_fraud_support=min_fraud_support)
    metrics["label_mode"] = "SIMULATED_DELAY"
    return {
        "claim_class": "SYNTHETIC_DELAY_EXPERIMENT",
        "as_of_utc": cutoff.isoformat(),
        "simulated_delay_hours": delay_hours,
        "input_rows": len(frame),
        "future_event_rows": int((~seen).sum()),
        "observed_event_rows": int(seen.sum()),
        "pending_outcome_rows": int((seen & ~aged).sum()),
        "due_outcome_rows": len(due),
        "due_missing_label_rows": int(labels.isna().sum()),
        "due_labeled_missing_score_rows": int((labels.notna() & scores.isna()).sum()),
        "metrics": metrics,
        "actual_label_arrival_inferred": False,
        "policy_or_threshold_tuning": False,
    }


def demonstration() -> pd.DataFrame:
    """Six artificial observations; main() never accepts a row-level input file."""
    return pd.DataFrame({
        "source_row_id": [f"demo-{i}" for i in range(6)],
        "transaction_timestamp": pd.date_range("2026-01-01", periods=6, freq="h", tz="UTC"),
        "risk_score": [.10, .90, .30, .99, .75, .85],
        "fraud_label": [0, 1, 0, 1, 0, 1],
    })


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default="2026-01-01T04:00:00Z")
    parser.add_argument("--delay-hours", type=int, default=2)
    args = parser.parse_args(argv)
    try:
        result = simulate_at_cutoff(
            demonstration(), as_of=args.as_of, delay_hours=args.delay_hours, min_fraud_support=1,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
