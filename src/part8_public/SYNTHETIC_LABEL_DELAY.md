# Part 8: delayed outcomes on a synthetic observation clock

From the repo root, after installing the Part 8 dependencies:

    python -m src.part8_public.simulate_label_delay --as-of 2026-01-01T04:00:00Z --delay-hours 2

The CLI uses six artificial rows and produces aggregate JSON only. It does not
read any transaction files or frozen scores, train a model, or write artifacts.
A row is scored only if its event timestamp plus the explicitly simulated delay
falls on or before the UTC cutoff. The chosen example has five observed events,
one future event, two pending outcomes and three available outcomes. Pending
outcomes are not labeled legitimate. Due missing labels and scored support are
tracked separately. Ranking metrics and top-k tie sorting use only eligible
scored outcomes; insufficient support leaves performance unavailable.

The existing SIMULATED_DELAY marker in the frozen runtime is only a label; it is
not an as-of filter. This optional demo deliberately does not route through that
marker or modify the frozen runtime, source hashes, monitoring replay, evidence
or thresholds. It does not establish actual operational label delays or
production model performance. Applying this to real outcomes would require
point-in-time arrival evidence and separate approval/validation.
