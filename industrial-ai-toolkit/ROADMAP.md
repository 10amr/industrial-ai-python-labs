# Industrial AI Toolkit roadmap

## Current baseline
- Dependency-free median/MAD scoring, CSV/JSONL CLI, synthetic examples, CI, and an AI4I evaluation script.
- Strict CSV shape and numeric validation, with CLI regression coverage.
- No industrial deployment, adoption or failure forecasting performance is established.

## Next milestones
1. Extend the [recorded AI4I baseline](benchmarks/README.md) with failure-mode breakdowns and compare alternative thresholds without tuning on held-out data.
2. Add time-window features with explicit timestamp and missing-data policies; prove split isolation with tests before introducing optional models.
3. Evaluate on independently licensed measured data and report false alarms and applicability limits. Only introduce remaining-useful-life estimates when degradation labels support them.

Contributions should solve a reproducible problem and document their limits. See [Contributing](CONTRIBUTING.md).
