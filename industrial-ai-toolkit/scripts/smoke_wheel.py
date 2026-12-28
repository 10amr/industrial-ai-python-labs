"""Portable, standard-library smoke of one local wheel; no network install."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

p = argparse.ArgumentParser()
p.add_argument("wheel", type=Path)
p.add_argument("fixtures", type=Path)
p.add_argument("--sha256", required=True)
p.add_argument("--version", required=True)
args = p.parse_args()
wheel = args.wheel.resolve()
fixtures = args.fixtures.resolve()
digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
if digest != args.sha256:
    raise SystemExit("wheel checksum mismatch")
def require(condition, message):
    if not condition:
        raise SystemExit(message)

with tempfile.TemporaryDirectory(prefix="toolkit smoke ") as work:
    root = Path(work)
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env["PYTHONNOUSERSITE"] = "1"
    venv.EnvBuilder(with_pip=True).create(root / "venv")
    scripts = root / "venv" / ("Scripts" if os.name == "nt" else "bin")
    py = scripts / ("python.exe" if os.name == "nt" else "python")
    cli = scripts / ("industrial-ai.exe" if os.name == "nt" else "industrial-ai")

    def run(argv, *, check=True):
        return subprocess.run(argv, cwd=root, env=env, text=True, capture_output=True, check=check)

    run([py, "-m", "pip", "install", "--no-index", "--no-deps", wheel])
    run([py, "-m", "pip", "check"])
    version = run([py, "-c", "from importlib.metadata import version; print(version('industrial-ai-labs-toolkit'))"]).stdout.strip()
    require(version == args.version, f"installed version {version!r}, expected {args.version!r}")
    for name in ("healthy.csv", "monitoring.csv"):
        shutil.copyfile(fixtures / name, root / name)
    legacy = run([cli, "--baseline", "healthy.csv", "--input", "monitoring.csv",
                  "--sensor", "temperature=0.1", "--sensor", "vibration=0.01"])
    rows = [json.loads(line) for line in legacy.stdout.splitlines()]
    require([r["anomalous"] for r in rows] == [False, False, True, True], "legacy flags changed")
    require(all("timestamp" not in r for r in rows), "legacy JSON contains timestamps")
    (root / "fit.csv").write_text("temp,ts\n" + "".join(
        f"20,2026-01-01T10:00:0{i}Z\n" for i in range(5)), encoding="utf-8")
    first = "temp,ts\n21,2026-01-01T11:00:05+01:00\n"
    command = [cli, "--baseline", "fit.csv", "--input", "timed.csv", "--sensor", "temp=0.1",
               "--timestamp-column", "ts", "--max-gap-seconds", "1"]
    (root / "timed.csv").write_text(first + "21,2026-01-01T10:00:06Z\n", encoding="utf-8")
    exact = run(command)
    require([json.loads(line)["timestamp"] for line in exact.stdout.splitlines()] == [
        "2026-01-01T10:00:05Z", "2026-01-01T10:00:06Z"], "exact boundary or UTC normalization changed")
    (root / "timed.csv").write_text(first + "21,2026-01-01T10:00:06.000001Z\n", encoding="utf-8")
    over = run(command, check=False)
    require(over.returncode == 2 and "timed.csv:3:" in over.stderr, "expected exit 2 at timed.csv:3")
    require("exceeds --max-gap-seconds limit" in over.stderr, "gap diagnostic missing")
    partial = [json.loads(line) for line in over.stdout.splitlines()]
    require(len(partial) == 1 and partial[0]["timestamp"] == "2026-01-01T10:00:05Z", "unexpected partial output")
    # Verify the boundary between the baseline and the monitoring files.
    for timestamp, label, diagnostic in (
        ("2026-01-01T11:00:04+01:00", "duplicate UTC instant", "timestamp"),
        ("2026-01-01T11:00:03+01:00", "backwards UTC instant", "timestamp"),
        ("2026-01-01T11:00:05.000001+01:00", "gap above limit", "exceeds --max-gap-seconds limit"),
    ):
        (root / "timed.csv").write_text(f"temp,ts\n21,{timestamp}\n", encoding="utf-8")
        failed = run(command, check=False)
        require(failed.returncode == 2 and not failed.stdout
                and "timed.csv:2:" in failed.stderr and diagnostic in failed.stderr,
                f"expected {label} at timed.csv:2 with no output ({failed.stderr.strip()})")
    print("cross-file UTC duplicate, backwards time, and excessive gap rejected: PASS")
    # Installation gate: same physical file must fail without timestamps.
    alias = root / "fit_alias.csv"
    os.link(root / "fit.csv", alias)
    alias_command = [cli, "--baseline", "fit.csv", "--input", "fit_alias.csv",
                     "--sensor", "temp=0.1"]
    rejected = run(alias_command, check=False)
    require(rejected.returncode == 2 and not rejected.stdout
            and "Use separate baseline and monitoring files" in rejected.stderr,
            f"hardlink identity check failed: {rejected.stderr.strip()}")
    alias.unlink()
    shutil.copyfile(root / "fit.csv", alias)
    copy = run(alias_command)
    require(len(copy.stdout.splitlines()) == 5, "distinct identical CSVs rejected")
    # Use the actual documented example files rather than regenerated data.
    for name in ("timed_healthy.csv", "timed_monitoring.csv"):
        shutil.copyfile(fixtures / name, root / name)
    documented = run([cli, "--baseline", "timed_healthy.csv", "--input", "timed_monitoring.csv",
                      "--sensor", "temp=0.1", "--timestamp-column", "ts", "--max-gap-seconds", "1"])
    rows = [json.loads(line) for line in documented.stdout.splitlines()]
    require([r["timestamp"] for r in rows] == ["2026-01-01T10:00:05Z", "2026-01-01T10:00:06Z"]
            and all(r["anomalous"] and r["sensors"][0]["score"] == 10 for r in rows),
            "documented timestamp example differs")
    print("installed alias guard and documented fixture: PASS")
    print(f"{sys.platform} {sys.version.split()[0]} | {version} | {digest}")
    print("legacy flags, UTC exact boundary, one-microsecond rejection and partial output: PASS")
