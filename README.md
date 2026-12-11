# Industrial AI Python Labs

An educational repository for practical industrial sensor analysis and maintenance research.

## Try the toolkit

[Download the v0.1.0 preview](https://github.com/10amr/industrial-ai-python-labs/releases/tag/v0.1.0) with its installable wheel and SHA-256 checksum. [First-time contributor tasks](https://github.com/10amr/industrial-ai-python-labs/contribute) are open to independent contributors.

## Reproduce a benchmark

- [Measured Bosch CNC vibration pilot](https://github.com/10amr/industrial-ai-python-labs/blob/53035b2ead8ba47265dec677096fde10a702beed/industrial-ai-toolkit/benchmarks/BOSCH_CNC.md): reproduce a small one-machine, one-operation screening test from the pinned source checkout. This benchmark is not included in the v0.1.0 wheel.
- [Synthetic AI4I benchmark and model comparison](industrial-ai-toolkit/benchmarks/README.md): compare the healthy baseline against an optional Random Forest on synthetic data.

## Projects

- [Industrial AI Toolkit](industrial-ai-toolkit/README.md): a small, dependency-free Python toolkit for detecting deviations from a healthy sensor baseline.
- Existing ChatGPT Arabic RTL userscript: [chatgpt-rtl-fix.user.js](chatgpt-rtl-fix.user.js) (separate legacy project, preserved).

The toolkit is experimental, not a validated industrial safety or maintenance decision system. See its README for limitations and contributing instructions.

## License scope

The [MIT license](LICENSE) applies only to the contents of [`industrial-ai-toolkit/`](industrial-ai-toolkit/), which retains its original [license file](industrial-ai-toolkit/LICENSE). It grants no permissions for files outside that directory. The legacy Arabic RTL userscript and all other unrelated files retain their existing terms, if any. GitHub’s repository-level license label does not expand this scope.
