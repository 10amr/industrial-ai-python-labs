# Industrial AI Toolkit roadmap

## Current baseline
- Dependency-free median/MAD scoring, CSV/JSONL CLI, synthetic examples, CI, and an AI4I evaluation script.
- Strict CSV shape and numeric validation, with CLI regression coverage.
- [AI4I synthetic benchmark](benchmarks/README.md) with a no-alert baseline, an optional Random Forest comparison, and failure-mode counts.
- [Measured Bosch CNC pilot](benchmarks/BOSCH_CNC.md) with time-separated fit, calibration, and evaluation on one machine and operation.
- [Windows reproduction](https://github.com/10amr/industrial-ai-python-labs/actions/runs/48779577046) verified the same Bosch input and confusion counts on Python 3.12, separate from ordinary CI.
- No industrial deployment, independent adoption or failure forecasting performance is established.

## Next milestones
1. Keep measured-data validation explicit and use the standalone Windows workflow when reproducing the Bosch baseline.
2. Add time-window features with explicit timestamp and missing-data policies; prove split isolation with tests before introducing optional models.
3. Check transfer on additional measured operations or machines, holding entire groups out and fixing thresholds before scoring. Only introduce remaining-useful-life estimates when degradation labels support them.

Contributions should solve a reproducible problem and document their limits. See [Contributing](CONTRIBUTING.md).
