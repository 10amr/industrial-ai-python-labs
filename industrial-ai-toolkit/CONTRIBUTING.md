# Contributing

We welcome meaningful contributions from independent developers and researchers.

## Choose how to help

- **Try the benchmark:** Use the [AI4I walkthrough](benchmarks/README.md#independent-reproduction). Matching and differing results are both useful; follow its feedback link and share aggregate results only. You do not need to fork the project or install the optional Random Forest dependencies.
- **Make a first change:** Browse [good first issues](https://github.com/10amr/industrial-ai-python-labs/labels/good%20first%20issue). Check for an assignee or recent discussion before starting, and leave a brief comment if you plan to work on an open task. Discuss larger changes first.

## Run tests before opening a pull request

Fork the repository, clone your fork, and create a feature branch. From the repository root, using Python 3.10 or later:

```text
cd industrial-ai-toolkit
python -m venv .venv
```

On Linux or macOS:

```bash
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
```

On Windows PowerShell (no activation required):

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

These tests do not need the UCI dataset or optional benchmark dependencies. Add tests for changed behavior. In your pull request, explain the problem, changes, limitations, and what you tested. For dataset work, cite the source, verify redistribution rights, document train/test separation, and avoid leakage.

Do not upload proprietary factory data, credentials, personal data or fabricated evaluation results. Synthetic data must be explicitly labeled. AI-assisted work is welcome when the contributor reviews, understands and can maintain it. By submitting a contribution to the toolkit you agree to its MIT license.

Potential work: CLI integration tests, reproducible public benchmark, time-aware validation, sensor regime segmentation and documentation examples.
