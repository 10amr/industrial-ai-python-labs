# Changelog

## 0.2.0rc4 (local rehearsal, unpublished)

- Optional chronological UTC timestamps and exact maximum sampling-gap validation; reject malformed timestamps, overlap, and excess gaps rather than filling observations.
- Reject baseline/input aliases of the same physical file, including hard links; report unreadable/missing or looping paths without a traceback. This is not a guarantee of statistical independence.
- Pin reviewed CI action versions and stop persisting checkout credentials.
- Clarify old wheel versus candidate-source compatibility and include a runnable timestamp/gap example. Modernize MIT license metadata without changing license text.
- Add held-out Bosch M03-to-M01 retrospective screening, documenting false alarms and limited anomaly count. No production threshold or prediction claim.

## 0.1.0

- Dependency-free baseline detector and CSV-to-JSONL CLI for educational sensor analysis.
- Validate CSV record widths, headers, and finite readings; report source lines on malformed input.
- Include reproducible synthetic examples, an AI4I benchmark and recorded baseline results, Python 3.10/3.12 CI, and contribution guidance.
