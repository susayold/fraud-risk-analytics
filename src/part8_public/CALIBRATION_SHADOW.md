# Calibration shadow (synthetic only)

From the repository root:

```sh
python -B -m src.part8_public.calibration_shadow --fixture valid --bins 10
python -B -m src.part8_public.calibration_shadow --fixture fractional-label
python -B -m unittest discover -s tests/part8_public -p 'test_calibration_shadow.py'
```

The first command reports aggregate diagnostics for five usable score/label
pairs. Two missing pairs stay out of the metric denominator. With ten bins,
Brier is 0.175 and ECE is 0.300. The second command deliberately rejects its
artificial malformed label with a nonzero exit. The built-in ranking-only
fixture never claims calibration metrics.

This independent shadow does not read input files, import or write to the
frozen Part 8 runtime, recreate frozen evidence, or certify private lineage.
It produces synthetic results on stdout only. The existing calibration-runtime
proposal and frozen gates stay separate; this is not approval for a runtime
change, a private replay or a production claim.
