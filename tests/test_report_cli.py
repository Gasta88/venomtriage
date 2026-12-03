"""Seam R/X — CLI `run` end-to-end + written-artifact bytes (issue-7 S5).

AC-1/AC-2/AC-4 at the process boundary: `venomtriage run --offline
--panel … --out …` produces exactly the six artifacts, and a second run
into a different directory is **byte-identical** (`diff -r` semantics,
compared file-by-file in Python — same guarantee, no shell dependency).
Artifact bytes are then inspected at seam X: version + all nine input
SHA256s present, no absolute paths, no `\\r`, no date-like strings.

Subprocess + PYTHONPATH idiom per DEC-c (findings.md §2.9). AC-5/seam T
is verified by the S6 `make ci` run-log, not by a pin in this file
(revision 2026-12-03, conflict 2).
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = str(REPO_ROOT / "src")
PANEL = "data/fixtures/panel.tsv"

SIX_ARTIFACTS = [
    "report.json",
    "report.md",
    "tables/adapters.csv",
    "tables/chains.csv",
    "tables/composition.csv",
    "tables/disulfides.csv",
]

DATE_LIKE_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}|\b\d{2}:\d{2}:\d{2}\b|\b\d{4}/\d{2}/\d{2}\b"
)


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
    """Env where the [structure] extra is absent, whatever is installed.

    issue-25 AC-6: a shadow ``Bio`` package is prepended to PYTHONPATH and
    raises ``ModuleNotFoundError`` on import, so the CLI's adapter probe
    classifies ``sasa`` missing (six artifacts). The real Biopython, when
    installed, is shadowed and never reached.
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


def _artifact_map(out_dir):
    """{relative posix path: bytes} for every file under out_dir."""
    return {
        path.relative_to(out_dir).as_posix(): path.read_bytes()
        for path in sorted(out_dir.rglob("*"))
        if path.is_file()
    }


def _expected_input_hashes():
    """Independent oracle: manifest literals for the 8 fixture files
    (findings.md §2.6) + stdlib hashlib for panel.tsv (no manifest
    entry — C-4)."""
    manifest = json.loads(
        (REPO_ROOT / "data" / "fixtures" / "manifest.json").read_text(
            encoding="utf-8"
        )
    )
    hashes = []
    for entry in manifest["fixtures"]:
        hashes.append(entry["fasta"]["sha256"])
        hashes.append(entry["pdb"]["sha256"])
    hashes.append(
        hashlib.sha256((REPO_ROOT / PANEL).read_bytes()).hexdigest()
    )
    return hashes


# ---- AC-1: exactly the six artifacts ----------------------------------------

def test_run_writes_exactly_six_artifacts(tmp_path):
    out = tmp_path / "out"
    result = _cli(
        "run", "--offline", "--panel", PANEL, "--out", str(out),
        env=_no_extra_env(tmp_path),
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert sorted(_artifact_map(out)) == SIX_ARTIFACTS
    assert (
        f"run: wrote report — {out}/report.md, {out}/report.json, "
        f"{out}/tables/*.csv"
    ) in result.stdout


# ---- AC-4: second run into out2/ is byte-identical (diff -r semantics) --------

def test_rerun_into_second_dir_is_byte_identical(tmp_path):
    out = tmp_path / "out"
    out2 = tmp_path / "out2"
    env = _no_extra_env(tmp_path)
    first = _cli("run", "--offline", "--panel", PANEL, "--out", str(out), env=env)
    second = _cli("run", "--offline", "--panel", PANEL, "--out", str(out2), env=env)
    assert first.returncode == 0, first.stdout + first.stderr
    assert second.returncode == 0, second.stdout + second.stderr
    files_a = _artifact_map(out)
    files_b = _artifact_map(out2)
    assert sorted(files_a) == sorted(files_b) == SIX_ARTIFACTS
    for name in files_a:
        assert files_a[name] == files_b[name], (
            f"byte-diff between reruns: {name}"
        )


# ---- AC-2 + FR-5 content rules at seam X --------------------------------------

def test_artifacts_carry_version_and_all_nine_input_hashes(tmp_path):
    out = tmp_path / "out"
    assert _cli("run", "--offline", "--panel", PANEL, "--out", str(out)).returncode == 0
    md = (out / "report.md").read_text(encoding="utf-8")
    js = (out / "report.json").read_text(encoding="utf-8")
    for digest in _expected_input_hashes():
        assert digest in md, digest
        assert digest in js, digest
    assert "0.1.0" in md and "0.1.0" in js


def test_artifacts_have_no_absolute_paths_no_cr_no_dates(tmp_path):
    out = tmp_path / "out"
    assert _cli("run", "--offline", "--panel", PANEL, "--out", str(out)).returncode == 0
    for name, raw in _artifact_map(out).items():
        assert b"\r" not in raw, name
        text = raw.decode("utf-8")
        assert str(tmp_path) not in text, name
        assert not DATE_LIKE_RE.search(text), name


def test_inputs_path_sorted_panel_between_fasta_and_pdb(tmp_path):
    # Edge case (seam X, conflict-3 revision): with the panel passed as
    # the relative repo path, path-sort places panel.tsv between the
    # fasta/ and pdb/ entries ("pa" < "pd").
    out = tmp_path / "out"
    assert _cli("run", "--offline", "--panel", PANEL, "--out", str(out)).returncode == 0
    data = json.loads((out / "report.json").read_text(encoding="utf-8"))
    paths = [entry["path"] for entry in data["inputs"]]
    assert paths == sorted(paths)
    panel_index = paths.index(PANEL)
    assert all(p.startswith("data/fixtures/fasta/") for p in paths[:panel_index])
    assert all(p.startswith("data/fixtures/pdb/") for p in paths[panel_index + 1:])


def test_chains_csv_unresolved_cell_empty_when_none(tmp_path):
    # Artifacts-table contract: ';' joined, empty cell when map_residues
    # reports none. Derived expectation (DEC-l rule 2 — not a zero pin):
    # the cell mirrors the count column of the same row.
    out = tmp_path / "out"
    assert _cli("run", "--offline", "--panel", PANEL, "--out", str(out)).returncode == 0
    chains = (out / "tables" / "chains.csv").read_text(encoding="utf-8").splitlines()
    assert chains[0] == (
        "accession,chain,seqres_length,resolved,unresolved,unresolved_positions"
    )
    for line in chains[1:]:
        fields = line.split(",")
        if fields[4] == "0":
            assert fields[5] == ""
        else:
            assert len(fields[5].split(";")) == int(fields[4])
