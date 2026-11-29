"""Smoke test — package loads, version exits 0."""

import subprocess
import sys


def test_version_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", "--version"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout


def test_import():
    from venomtriage import __version__
    assert __version__ == "0.1.0"
