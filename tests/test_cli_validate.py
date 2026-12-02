"""Seam R — `venomtriage validate` at the CLI process boundary (issue-5 S4).

Subprocess contract (`python -m venomtriage.cli …`) with the
`PYTHONPATH=<repo>/src` env-injection idiom from tests/test_smoke.py
(findings.md §2.9: pytest's `pythonpath` ini does not reach subprocess
children). Asserts exit codes (FR-3), the stdout line formats of this
spec's CLI contract, and determinism (FR-6). Broken-panel data is
test-local (`tmp_path`); committed fixtures stay untouched (DEC-a).
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = str(REPO_ROOT / "src")
PANEL = "data/fixtures/panel.tsv"  # repo-root-relative; runs use cwd=REPO_ROOT


def _env_with_src():
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + existing if existing else "")
    return env


def _cli(*args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", *args],
        capture_output=True, text=True, env=_env_with_src(), cwd=str(cwd),
    )


def _broken_panel(tmp_path):
    """One-row panel whose FASTA carries an unknown residue 'X' at a
    non-Cys position (test-local bytes; same breach shape as seam S)."""
    lines = (
        REPO_ROOT / "data" / "fixtures" / "fasta" / "P01391.fasta"
    ).read_text(encoding="utf-8").splitlines()
    mature = "".join(ln.strip() for ln in lines if not ln.startswith(">"))
    index = next(i for i, r in enumerate(mature) if r != "C")
    broken = mature[:index] + "X" + mature[index + 1:]
    fasta = tmp_path / "P01391.fasta"
    fasta.write_text(f">sp|P01391|broken\n{broken}\n", encoding="utf-8")
    panel = tmp_path / "panel.tsv"
    panel.write_text(
        "accession\tprotein_name\torganism\tfasta_path\tpdb_path\n"
        f"P01391\tAlpha-cobratoxin\tNaja kaouthia\t{fasta}\t"
        "data/fixtures/pdb/P01391.pdb\n",
        encoding="utf-8",
    )
    return panel


# ---- AC-1 pass branch ---------------------------------------------------------

def test_validate_committed_panel_exits_zero_with_pass_line():
    result = _cli("validate", "--panel", PANEL)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "validate: PASS — 4 accessions × 3 families" in result.stdout
    assert "(composition, disulfides, pdb-chains)" in result.stdout
    assert "ERROR" not in result.stdout


# ---- AC-1 fail branch ---------------------------------------------------------

def test_validate_broken_panel_exits_one_with_specific_error(tmp_path):
    panel = _broken_panel(tmp_path)
    result = _cli("validate", "--panel", str(panel))
    assert result.returncode == 1, result.stdout + result.stderr
    # FR-4: one line naming accession + family + underlying message.
    assert "validate: ERROR — P01391: composition: unknown residue" \
        in result.stdout
    assert "validate: FAIL — 1 error(s)" in result.stdout
    assert "PASS" not in result.stdout


# ---- FR-10: missing panel is a specific error, never a traceback --------------

def test_validate_missing_panel_names_the_path(tmp_path):
    result = _cli("validate", "--panel", "nonexistent.tsv")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "validate: ERROR — panel not found: nonexistent.tsv" \
        in result.stdout
    assert "Traceback" not in result.stdout + result.stderr


# ---- FR-3: argparse branch — missing required flag is rc 2 (stderr) -----------

def test_validate_without_panel_exits_two_with_stderr_usage():
    result = _cli("validate")
    assert result.returncode == 2
    assert "usage:" in result.stderr.lower()
    assert result.stdout == ""


# ---- FR-6 determinism: identical checkout ⇒ identical stdout ------------------

def test_validate_output_is_deterministic():
    first = _cli("validate", "--panel", PANEL)
    second = _cli("validate", "--panel", PANEL)
    assert first.returncode == second.returncode == 0
    assert first.stdout == second.stdout
