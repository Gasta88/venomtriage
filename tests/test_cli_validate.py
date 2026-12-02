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


# ---- NOTE channel at the process boundary (FR-8/DEC-i, exit-code-neutral) -----

_ONE_TO_THREE = {
    "A": "ALA", "R": "ARG", "N": "ASN", "D": "ASP", "C": "CYS",
    "Q": "GLN", "E": "GLU", "G": "GLY", "H": "HIS", "I": "ILE",
    "L": "LEU", "K": "LYS", "M": "MET", "F": "PHE", "P": "PRO",
    "S": "SER", "T": "THR", "W": "TRP", "Y": "TYR", "V": "VAL",
}


def test_validate_prints_note_lines_without_failing(tmp_path):
    # SEQRES-only mini-PDB for P45639 (no ATOM records): every position is
    # unresolved → NOTE line on stdout, exit stays 0 (DEC-i).
    lines = (
        REPO_ROOT / "data" / "fixtures" / "fasta" / "P45639.fasta"
    ).read_text(encoding="utf-8").splitlines()
    mature = "".join(ln.strip() for ln in lines if not ln.startswith(">"))
    names = [_ONE_TO_THREE[r] for r in mature]
    pdb_lines = [f"DBREF  TST A 1 {len(names)} UNP P45639 1 {len(names)}"]
    for ser, start in enumerate(range(0, len(names), 13), start=1):
        block = "".join(f"{n:<4}" for n in names[start:start + 13])
        pdb_lines.append(f"SEQRES {ser:>3} A {len(names):>4}  {block}".rstrip())
    pdb = tmp_path / "gap.pdb"
    pdb.write_text("\n".join(pdb_lines) + "\n", encoding="utf-8")
    panel = tmp_path / "panel.tsv"
    panel.write_text(
        "accession\tprotein_name\torganism\tfasta_path\tpdb_path\n"
        f"P45639\tChlorotoxin\tLeiurus quinquestriatus\t"
        f"data/fixtures/fasta/P45639.fasta\t{pdb}\n",
        encoding="utf-8",
    )

    result = _cli("validate", "--panel", str(panel))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "validate: NOTE — P45639: pdb-chains: 36 unresolved " \
        "mature positions" in result.stdout
    assert "validate: PASS — 1 accessions × 3 families" in result.stdout
    assert "ERROR" not in result.stdout
