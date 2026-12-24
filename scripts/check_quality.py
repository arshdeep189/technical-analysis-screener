"""Run all tests and require at least 90% statement coverage in each core package."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ("indicators", "screening", "analytics", "data")
MIN_COVERAGE = 90


def main():
    with TemporaryDirectory() as tmp:
        env = {**os.environ, "COVERAGE_FILE": str(Path(tmp) / ".coverage")}

        def coverage(*args):
            return subprocess.run(
                [sys.executable, "-m", "coverage", *args], cwd=ROOT, env=env, check=False
            ).returncode

        source = ",".join(f"src/quantlens/{name}" for name in PACKAGES)
        status = coverage("run", f"--source={source}", "-m", "pytest", "-q", "--tb=short")
        if status:
            return status
        for name in PACKAGES:
            failed = coverage(
                "report",
                "-m",
                "--precision=2",
                f"--include=*/quantlens/{name}/*",
                f"--fail-under={MIN_COVERAGE}",
            )
            status = status or failed
        if not status:
            print(f"Coverage passed for all four packages (minimum {MIN_COVERAGE}% each).")
        return status


if __name__ == "__main__":
    raise SystemExit(main())
