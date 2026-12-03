"""Smoke test — package loads, version exits 0."""

import os
import subprocess
import sys
from pathlib import Path

SRC_DIR = str(Path(__file__).resolve().parent.parent / "src")


def _env_with_src():
    """Ensure the src-layout package is importable by subprocesses
    even without an install (mirrors pytest's pythonpath=["src"])."""
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + existing if existing else "")
    return env


def test_version_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", "--version"],
        capture_output=True, text=True, env=_env_with_src(),
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout


def test_cli_no_args_exits_one():
    result = subprocess.run(
        [sys.executable, "-m", "venomtriage.cli"],
        capture_output=True, text=True, env=_env_with_src(),
    )
    assert result.returncode == 1
    assert result.stdout.startswith("Usage:")


def test_import():
    from venomtriage import __version__
    assert __version__ == "0.1.0"
