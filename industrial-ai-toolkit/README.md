# Industrial AI Toolkit

A small educational Python toolkit for explainable industrial sensor anomaly detection, with no runtime dependencies. The initial method uses median and median absolute deviation (MAD) on a separate known-healthy baseline. It reports per-sensor deviations and flags; it does not predict remaining useful life or failure probability.

## Quick start

Python 3.10+.

**Try without cloning:** download the wheel and `SHA256SUMS.txt` from the
[v0.1.0 preview](https://github.com/10amr/industrial-ai-python-labs/releases/tag/v0.1.0).
From the download folder, verify the checksum (`sha256sum -c SHA256SUMS.txt`
on Linux), then install and check the command:

```bash
python -m pip install ./industrial_ai_labs_toolkit-0.1.0-py3-none-any.whl
industrial-ai --help
```

The wheel contains the toolkit only. Use the source checkout below for the
example CSV files, benchmark scripts, and tests. The v0.1.0 preview wheel
**does not include `--timestamp-column` or `--max-gap-seconds`**. Those options are available in this local 0.2.0rc4 candidate when installed from its matching source or wheel. This candidate is not released.

**Windows PowerShell: run the four-row example without cloning.** Save
the wheel and checksum from the release above, and save
[healthy.csv](https://raw.githubusercontent.com/10amr/industrial-ai-python-labs/v0.1.0/industrial-ai-toolkit/examples/healthy.csv)
and [monitoring.csv](https://raw.githubusercontent.com/10amr/industrial-ai-python-labs/v0.1.0/industrial-ai-toolkit/examples/monitoring.csv)
alongside them. This walkthrough deliberately uses the published v0.1.0 artifacts. From that folder, use Python 3.10 or later:

```powershell
$wheel = 'industrial_ai_labs_toolkit-0.1.0-py3-none-any.whl'
$expected = (Get-Content .\SHA256SUMS.txt -TotalCount 1).Split(' ')[0]
if ((Get-FileHash $wheel -Algorithm SHA256).Hash -ne $expected) { throw 'Wheel checksum mismatch' }
py -3 -m venv .venv-industrial-ai
if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment" }
.\.venv-industrial-ai\Scripts\python.exe -m pip install --no-deps ".\$wheel"
if ($LASTEXITCODE -ne 0) { throw "Could not install the wheel" }
.\.venv-industrial-ai\Scripts\industrial-ai.exe --baseline .\healthy.csv --input .\monitoring.csv --sensor temperature=0.1 --sensor vibration=0.01
```

Look for `anomalous` values `false, false, true, true`. If you reproduce
them or hit an install error, [share a short report](https://github.com/10amr/industrial-ai-python-labs/issues/new?template=reproduction-feedback.md)
with the OS, Python version, release tag or source commit, and first failing command if applicable.

**Try from source:**

```bash
cd industrial-ai-toolkit
python -m pip install -e .
industrial-ai --baseline examples/healthy.csv --input examples/monitoring.csv --sensor temperature=0.1 --sensor vibration=0.01
python -m unittest discover -s tests -v
```

The example CSVs are synthetic. Expect normal flags for rows 1 and 2, a temperature anomaly in row 3 and a vibration anomaly in row 4. Each output JSON line includes individual sensor scores and an overall flag.

### Timestamped example (candidate source only)

After installing **matching candidate source** using the preceding steps, run
from the toolkit directory (the v0.1.0 wheel does not support either flag):

```bash
industrial-ai --baseline examples/timed_healthy.csv --input examples/timed_monitoring.csv --sensor temp=0.1 --timestamp-column ts --max-gap-seconds 1
```

The example files are synthetic. Expect two JSON lines, both anomalous, with
UTC timestamps `2026-01-01T10:00:05Z` and `2026-01-01T10:00:06Z`,
each with score 10. The one-second gap between files and the one-second gap
between monitoring rows are accepted. To see the failure case, copy the
monitoring file, change its last timestamp to
`2026-01-01T10:00:06.000001Z`, and point `--input` at the copy.
Expect exit status 2 and a line-3 diagnostic, after the first valid JSON
line. Treat partial output as failed input; no missing observations are filled.
This is a validation example, not industrial calibration or forecast evidence.

## How it works

The score is absolute deviation from the baseline median divided by max(1.4826 × MAD, scale floor). The default threshold is 3.5. Set scale floors in each sensor's units based on its resolution and acceptable variation. Fit using known healthy data from a comparable operating regime, not the monitoring data. Five samples is an API minimum, not a recommendation for industrial deployment.

## Limitations

This is an experimental learning tool. It does not account for time dependencies, operating regimes, correlated sensors, sensor calibration or failure labels. Thresholds require calibration with independent validation data. No real-world performance or adoption is claimed. Never use flags as automatic shutdown or safety decisions; validate with qualified personnel and site-specific procedures.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The most useful next steps are labeled public dataset experiments, time-series features, and calibration/evaluation with documented splits. Contributions should include evidence, tests and reproducible instructions.

The toolkit files are MIT licensed. The repository's separate legacy userscript is outside this toolkit's license scope.

### CSV input validation

Use distinct baseline and monitoring files; aliases of the same physical file (including hard links) are rejected. This does not detect copied or statistically overlapping data.

Both CSV files must have unique, nonblank headers and at least one observation. Every record must match the header width, with finite numeric values in configured sensor columns. Physical line numbers identify malformed records (the last line for a multiline record). Empty physical rows are ignored. If a later monitoring record fails, previously emitted JSON lines are not rolled back; treat exit status 2 as a failed input.

**Version note:** `--timestamp-column` is available in source starting at
[commit `d452314`](https://github.com/10amr/industrial-ai-python-labs/commit/d45231486afd34e5dd24d8cd2434e4779c00754a).
Timestamp checking alone is in main from that commit. The gap option and same-file-alias check require the newer candidate; do not assume main includes them.

For a single chronologically ordered stream, add `--timestamp-column ts` to validate the `ts` column in both files. Use ISO 8601 timestamps with seconds, up to six fractional digits, and a known offset, e.g. `2026-01-01T15:00:00+05:00` or `2026-01-01T10:00:00Z`. The CLI rejects missing or invalid timestamps, duplicates (including the same instant expressed with different offsets), and out-of-order rows. The first monitoring observation must be strictly later than the last baseline observation. Monitoring JSON includes a UTC `timestamp` when this option is enabled; without it the output is unchanged.

For a continuous stream with a known sampling tolerance, optionally add
`--max-gap-seconds 1.5` alongside `--timestamp-column ts` (0.2.0rc4 candidate, not the v0.1.0 preview wheel). The limit is a positive decimal in seconds
with up to six fractional digits, using a leading digit (for example
`0.25`). A gap equal to the limit is allowed. Larger gaps fail at the
later row, including across the baseline/monitoring boundary. Leave the
option off for deliberately separated collection periods.

These checks do not infer a sampling interval, fill gaps, build windows,
or establish that your files are statistically independent. Missing or
non-finite sensor values still fail validation.

See the [roadmap](ROADMAP.md) for what is implemented and what remains unvalidated.

For a reproducible benchmark on synthetic AI4I data, see [AI4I benchmark and model comparison](benchmarks/README.md). The Random Forest experiment is optional and does not change the default detector or CLI. For measured vibration data, see the [small Bosch CNC pilot](benchmarks/BOSCH_CNC.md).

### Make a first contribution

Try the examples above, then browse the repository's [beginner-friendly contribution tasks](https://github.com/10amr/industrial-ai-python-labs/contribute). A small synthetic fixture and a reproducible test are more helpful than uploading operational data. See [Contributing](CONTRIBUTING.md) for what to include.

If you try the toolkit independently, use the repository's **Reproduction
feedback** issue template to share the exact command and what happened. Use
synthetic or redistributable examples only.
