"""Seam R — `venomtriage fetch` stub + preserved-contract re-pins (issue-5 S6).

AC-3/FR-7: `fetch` prints a stub message, performs no network I/O and
exits 0 — even for a nonexistent panel (decision entry (5): the stub
never reads panel bytes; the real-fetch slice owns that semantics).
Belt-and-braces re-pins of the two C-5 contracts (`--version`, no-args)
at this seam; `tests/test_smoke.py` stays untouched as the regression
anchor. Hermeticity (R-4) is also asserted statically: the CLI and
pipeline sources import no network stdlib.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
PANEL = "data/fixtures/panel.tsv"

_NETWORK_MODULES = ("urllib", "socket", "http", "requests")


def _env_with_src():
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(SRC_DIR) + (os.pathsep + existing if existing else "")
    return env


def _cli(*args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", *args],
        capture_output=True, text=True, env=_env_with_src(), cwd=str(cwd),
    )


# ---- AC-3: fetch stub ----------------------------------------------------------

def test_fetch_exits_zero_with_stub_message():
    result = _cli("fetch", "--panel", PANEL)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "fetch: stub" in result.stdout
    assert "no network" in result.stdout
    assert PANEL in result.stdout


def test_fetch_never_reads_the_panel(tmp_path):
    # Edge case (FR-7 scoping): a nonexistent panel still exits 0 with the
    # stub line — parsing the panel would pre-implement the real fetch.
    result = _cli("fetch", "--panel", "nonexistent.tsv")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "fetch: stub" in result.stdout


def test_fetch_modules_import_no_network():
    # R-4 static hermeticity guard (grep-style assertion per the spec).
    for name in ("cli.py", "pipeline.py"):
        source = (SRC_DIR / "venomtriage" / name).read_text(encoding="utf-8")
        for module in _NETWORK_MODULES:
            assert not re.search(
                rf"^\s*(import|from)\s+{module}\b", source, re.MULTILINE
            ), f"{name} imports {module}"


# ---- C-5 regression re-pins at seam R (test_smoke.py stays untouched) ---------

def test_version_still_exits_zero():
    result = _cli("--version")
    assert result.returncode == 0
    assert "0.1.0" in result.stdout


def test_no_args_still_exits_one_with_stdout_usage():
    result = _cli()
    assert result.returncode == 1
    assert result.stdout.startswith("Usage:")


def test_unknown_subcommand_exits_two():
    # FR-3 documented branch, distinct from the preserved no-args rc 1.
    result = _cli("bogus")
    assert result.returncode == 2
    assert "usage:" in result.stderr.lower()
