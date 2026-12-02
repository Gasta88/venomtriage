"""Seam R — `venomtriage run` at the CLI process boundary (issue-5 S5).

AC-2: `run --offline --panel … --out …` executes the validate pipeline,
then prints a stub-report notice. D-3: `--out` is **declarative** in this
slice — run writes and creates NOTHING (the report slice owns that
contract), so the out dir must still not exist afterwards (R-3 guard).
Subprocess + PYTHONPATH idiom per findings.md §2.9.
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = str(REPO_ROOT / "src")
PANEL = "data/fixtures/panel.tsv"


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


# ---- AC-2 pass branch: validate block + stub line, zero side effects ----------

def test_run_committed_panel_exits_zero_and_stubs_report(tmp_path):
    out = tmp_path / "out"
    result = _cli("run", "--offline", "--panel", PANEL, "--out", str(out))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "validate: PASS — 4 accessions × 3 families" in result.stdout
    assert "report generation is stubbed" in result.stdout
    assert str(out) in result.stdout
    # D-3 / R-3: run creates nothing — the out dir must not exist.
    assert not out.exists()


# ---- AC-2 fail branch: stub line absent, validate gate enforced ---------------

def test_run_broken_panel_exits_one_without_stub_line(tmp_path):
    panel = _broken_panel(tmp_path)
    out = tmp_path / "out"
    result = _cli("run", "--offline", "--panel", str(panel), "--out", str(out))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "validate: ERROR — P01391: composition: unknown residue" \
        in result.stdout
    assert "run: FAILED — validate errors; report stub not reached" \
        in result.stdout
    assert "stubbed" not in result.stdout
    assert not out.exists()


# ---- FR-3: required-flag branches are argparse rc 2 ----------------------------

def test_run_without_out_exits_two():
    result = _cli("run", "--offline", "--panel", PANEL)
    assert result.returncode == 2
    assert "usage:" in result.stderr.lower()


def test_run_without_panel_exits_two():
    result = _cli("run", "--offline", "--out", "/tmp/unused-out-dir")
    assert result.returncode == 2
    assert "usage:" in result.stderr.lower()
