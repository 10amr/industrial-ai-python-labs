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
**does not include `--timestamp-column` or `--max-gap-seconds`**. Those options are available in this matching local 0.2.0rc9 candidate when installed from its matching source or wheel. This candidate is not released.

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

Both CSV files must have unique, nonblank headers and at least one observation. Every record must match the header width, with finite numeric values in configured sensor columns. NUL characters are rejected in all headers and fields, including unselected fields. Physical line numbers identify malformed records (the last line for a multiline record). Empty physical rows are ignored. If a later monitoring record fails, previously emitted JSON lines are not rolled back; treat exit status 2 as a failed input.

**Version note:** `--timestamp-column` is available in source starting at
[commit `d452314`](https://github.com/10amr/industrial-ai-python-labs/commit/d45231486afd34e5dd24d8cd2434e4779c00754a).
Timestamp checking alone is in main from that commit. The gap option and same-file-alias check require the newer candidate; do not assume main includes them.

For a single chronologically ordered stream, add `--timestamp-column ts` to validate the `ts` column in both files. Use ISO 8601 timestamps with seconds, up to six fractional digits, and a known offset, e.g. `2026-01-01T15:00:00+05:00` or `2026-01-01T10:00:00Z`. The CLI rejects missing or invalid timestamps, duplicates (including the same instant expressed with different offsets), and out-of-order rows. The first monitoring observation must be strictly later than the last baseline observation. Monitoring JSON includes a UTC `timestamp` when this option is enabled; without it the output is unchanged.

For a continuous stream with a known sampling tolerance, optionally add
`--max-gap-seconds 1.5` alongside `--timestamp-column ts` (matching local candidate, not the v0.1.0 preview wheel). The limit is a positive decimal in seconds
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

### Optional complete-file output (local candidate)

The default still streams JSON Lines to stdout; if a later row fails, discard
all earlier output from that invocation. To publish only a completely validated
result and refuse overwriting an existing file, add `--output results.jsonl`.
The containing directory must exist and support hard links. The temporary file
is closed before publication, and ordinary validation errors remove it. This
is a new-file-only operation, not a crash-durability guarantee (a process kill
can leave a hidden temporary file). Use a trusted output directory. No output
file is created on a validation error. Do not pipe partial stdout into an
automated decision system.

The exact median/MAD baseline keeps samples in memory. An optional
`--max-baseline-rows 10000` rejects larger baselines instead of truncating,
sampling or silently refitting. This caps row count, not total process memory.
The Python API's `fit(..., max_rows=10000)` follows the same rule. A failed
refit invalidates the previously fitted detector; re-fit successfully before
scoring again. No change to the default threshold or ordinary score semantics.

Local candidate: `--max-monitoring-rows N` independently caps scored
monitoring rows. Excess rows fail rather than truncating; with `--output` no
complete file is published, while default stdout remains partial and must be
discarded. This is a row limit, not a byte or disk-space quota. If a valid
new output was successfully published but the hidden staging file could not
be removed, the command returns success and prints a cleanup warning; inspect
the warning and remove only the named staging file when safe. If publication
itself failed, the original error is retained and a cleanup warning is separate.

### Additional input and output checks (local RC9 candidate only)

The CSV inputs must be regular files. The CLI opens both before comparing
their actual file identities and keeps those descriptors through scoring.
Symlinks to separate regular files remain usable; FIFOs/devices and aliases
of the same opened file are not supported. Use trusted input directories and
do not modify file contents while scoring; this is not a snapshot or a
complete defense against hostile concurrent filesystem changes.

Add `--match-headers` to reject header-name drift between the baseline and
monitoring CSV, including missing or extra unselected columns. Column order
may differ. Without the option, other columns may differ as before.

Add `--max-csv-record-chars 4096` to reject a logical CSV record (including
its header and line endings, including multiline quoted records) above that
explicit decoded-character budget. It is not a byte or memory quota and
does not replace the per-file row limits or CSV parser's field-size limit.
The option is independent of timestamps. Oversized records fail instead of
being truncated. An earlier stdout row can already have been emitted; use
`--output` to publish only a wholly successful result.

To check the candidate output contract before consuming results:

```bash
industrial-ai --baseline examples/healthy.csv --input examples/monitoring.csv --sensor temperature=0.1 --sensor vibration=0.01 --output results.jsonl
industrial-ai-validate --input results.jsonl --expected-rows 4 --threshold 3.5
```

The example validator should report four rows, two anomalous rows,
`expected_rows_checked: true`, and `threshold_checked: true`. The validator
rejects malformed, duplicate-key or nonfinite JSON, nonconsecutive row IDs,
sensor order or timestamp changes, and inconsistent flags. Supply the actual
threshold used and an **independently known** expected row count; without
these it only tests the observable structure and flag aggregation. It cannot
establish completeness without an external count, authenticity, baseline
quality, score correctness from the original CSVs, or suitability for
automatic control. For unusually large or untrusted JSONL files, supply
`--max-jsonl-line-chars CHARS` to reject any physical line over the chosen
decoded-character budget, including a CRLF or LF terminator when present.
This bounds the line read before JSON parsing; it is not a byte limit or
a whole-process memory quota. The default has no explicit line cap.
Do not ignore a nonzero exit from the scoring command.
