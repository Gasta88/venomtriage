"""Seam R — `venomtriage run` at the CLI process boundary (issue-5 S5,
issue-7 S2 supersession).

`run --offline --panel … --out …` executes the validate pipeline, then
writes the deterministic report artifacts. Issue-5 pinned `--out` as
declarative ("writes nothing"); DEC-l rule (4) transferred that contract
to the report slice, so the stub pins were deliberately replaced by
artifact pins (issue-7 C-1 / R-1). The fail branch keeps its "no files,
no dirs on validate error" guarantee (FR-6). Subprocess + PYTHONPATH
idiom per findings.md §2.9.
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


def _cli(*args, cwd=REPO_ROOT, env=None):
    return subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", *args],
        capture_output=True, text=True,
        env=env if env is not None else _env_with_src(), cwd=str(cwd),
    )


def _no_extra_env(tmp_path):
    """Env with the [structure] extra forced absent (issue-25 AC-6).

    A shadow ``Bio`` package on PYTHONPATH raises ``ModuleNotFoundError``,
    so the six-artifact contract holds whether or not Biopython is installed.
    """
    shadow = tmp_path / "no_extra_shadow" / "Bio"
    shadow.mkdir(parents=True)
    (shadow / "__init__.py").write_text(
        "raise ModuleNotFoundError(\"No module named 'Bio'\", name='Bio')\n",
        encoding="utf-8",
    )
    env = _env_with_src()
    env["PYTHONPATH"] = str(shadow.parent) + os.pathsep + env["PYTHONPATH"]
    return env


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


# ---- AC-1/AC-2 pass branch: validate block + artifact writes -------------------
# Deliberate supersession of the issue-5 stub pins (DEC-l rule 4): this slice
# owns the `--out` write contract — the run now writes the report artifacts.

def test_run_committed_panel_exits_zero_and_writes_report(tmp_path):
    out = tmp_path / "out"
    result = _cli(
        "run", "--offline", "--panel", PANEL, "--out", str(out),
        env=_no_extra_env(tmp_path),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "validate: PASS — 4 accessions × 3 families" in result.stdout
    assert "stubbed" not in result.stdout
    assert (
        f"run: wrote report — {out}/report.md, {out}/report.json, "
        f"{out}/tables/*.csv"
    ) in result.stdout
    assert (out / "report.json").is_file()
    assert (out / "report.md").is_file()
    tables = sorted(p.name for p in (out / "tables").iterdir())
    assert tables == [
        "adapters.csv",
        "chains.csv",
        "composition.csv",
        "disulfides.csv",
    ]


# ---- AC-2 fail branch: report line absent, validate gate enforced --------------

def test_run_broken_panel_exits_one_without_report(tmp_path):
    panel = _broken_panel(tmp_path)
    out = tmp_path / "out"
    result = _cli("run", "--offline", "--panel", str(panel), "--out", str(out))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "validate: ERROR — P01391: composition: unknown residue" \
        in result.stdout
    assert "run: FAILED — validate errors; no report written" in result.stdout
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
