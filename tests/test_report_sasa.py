"""Installed-path SASA report seams W/X/R (issue-25 S3).

Requires the optional ``[structure]`` extra. The module skips at collection
time when Biopython is absent, so the required no-extra ``make ci`` job
never executes these; the non-required ``structure-extra`` CI job does.

Independent expectations only: committed manifest SHA256 literals, the
captured P60615 literal values (Biopython 1.88 capture, spot-checked here),
the installed ``Bio.__version__``, the spec's CSV text (``43.4347`` /
``50.8060``), and the C-9 panel literals (247 / 38 / 19). Never a recompute
of the code under test.
"""

import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

Bio = pytest.importorskip("Bio")

from venomtriage.errors import InvariantError  # noqa: E402
from venomtriage.invariants.composition import resolve_mature  # noqa: E402
from venomtriage.invariants.parsers import parse_fasta, parse_uniprot_tsv  # noqa: E402
from venomtriage.report import build_report, write_report  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = str(REPO_ROOT / "src")
PANEL = REPO_ROOT / "data" / "fixtures" / "panel.tsv"
PANEL_REL = "data/fixtures/panel.tsv"
MANIFEST = REPO_ROOT / "data" / "fixtures" / "manifest.json"

PANEL_ORDER = ["P60615", "P01391", "P01398", "P45639"]
MATURE_LENGTHS = {"P60615": 74, "P01391": 71, "P01398": 66, "P45639": 36}
SASA_HEADER = ["accession", "position", "residue", "sasa"]

DATE_LIKE_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}|\b\d{2}:\d{2}:\d{2}\b|\b\d{4}/\d{2}/\d{2}\b"
)

# Spot checks from the captured P60615 chain A literal (test_adapters.py).
P60615_SPOT_ROWS = {
    1: ("I", "43.4347"),
    2: ("V", "42.6993"),
    3: ("C", "0.0000"),  # a zero SASA renders as fixed 4-decimal text
    6: ("T", "50.8060"),
    74: ("G", "146.2602"),
}


def _manifest_sha256():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {entry["pdb"]["path"]: entry["pdb"]["sha256"] for entry in manifest["fixtures"]}


@pytest.fixture(scope="module")
def data():
    """One build_report pass over the committed panel with the extra present."""
    return build_report(PANEL, REPO_ROOT)


@pytest.fixture(scope="module")
def present_out(data, tmp_path_factory):
    out = tmp_path_factory.mktemp("sasa-present") / "out"
    write_report(data, out)
    return out


def _read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def _cli(*args):
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + existing if existing else "")
    return subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", *args],
        capture_output=True, text=True, env=env, cwd=str(REPO_ROOT),
    )


def _artifact_map(out_dir):
    return {
        path.relative_to(out_dir).as_posix(): path.read_bytes()
        for path in sorted(out_dir.rglob("*"))
        if path.is_file()
    }


# ---- W: JSON section + provenance (FR-2, NFR-3) ------------------------------

def test_sasa_section_is_present_with_backend_provenance(data):
    sasa = data["sasa"]
    assert sasa["status"] == "present"
    assert sasa["hint"] == ""
    assert sasa["backend"] == {
        "name": "biopython",
        "version": Bio.__version__,
        "algorithm": "ShrakeRupley",
        "probe_radius": 1.4,
        "n_points": 100,
    }


def test_sasa_inputs_hash_the_committed_pdb_bytes(data):
    # One entry per panel PDB, path-sorted; hashes equal the manifest literals.
    inputs = data["sasa"]["inputs"]
    assert [entry["path"] for entry in inputs] == sorted(entry["path"] for entry in inputs)
    oracle = _manifest_sha256()
    assert {entry["path"]: entry["sha256"] for entry in inputs} == oracle
    assert sorted(entry["accession"] for entry in inputs) == sorted(PANEL_ORDER)


def test_sasa_rows_are_panel_order_by_ascending_position(data):
    rows = data["sasa"]["rows"]
    accessions = []
    for row in rows:
        if not accessions or accessions[-1] != row["accession"]:
            accessions.append(row["accession"])
    assert accessions == PANEL_ORDER
    for accession in PANEL_ORDER:
        positions = [r["position"] for r in rows if r["accession"] == accession]
        assert positions == sorted(positions)
        assert len(positions) == len(set(positions))


def test_sasa_covers_every_mature_position_once(data):
    # Each accession: resolved rows ∪ unresolved == 1..mature length.
    sasa = data["sasa"]
    for accession in PANEL_ORDER:
        length = MATURE_LENGTHS[accession]
        resolved = {r["position"] for r in sasa["rows"] if r["accession"] == accession}
        unresolved = next(
            p["unresolved"] for p in sasa["per_accession"] if p["accession"] == accession
        )
        assert resolved | set(unresolved) == set(range(1, length + 1)), accession
        assert resolved.isdisjoint(unresolved), accession


def test_sasa_rows_match_p60615_captured_spot_values(data):
    rows = {
        (r["accession"], r["position"]): r for r in data["sasa"]["rows"]
    }
    for position, (residue, sasa_text) in P60615_SPOT_ROWS.items():
        row = rows[("P60615", position)]
        assert row["residue"] == residue
        assert f"{row['sasa']:.4f}" == sasa_text


def test_core_payload_unchanged_with_extra_present(data):
    # FR-5: SASA never enters totals or reconciliation (C-9 literals).
    totals = data["totals"]
    assert totals["accessions"] == 4
    assert totals["mature_length_sum"] == 247
    assert totals["composition_counts_sum"] == 247
    assert totals["cys_count_sum"] == 38
    assert totals["intrachain_bonds"] == 19
    assert totals["interchain_bonds"] == 0
    assert all(check["equal"] is True for check in data["reconciliation"])
    assert not any("sasa" in check["check"].lower() for check in data["reconciliation"])


# ---- X: tables/sasa.csv bytes (FR-1, FR-7) -----------------------------------

def test_sasa_csv_header_and_fixed_decimal_values(present_out):
    rows = _read_csv(present_out / "tables" / "sasa.csv")
    assert rows[0] == SASA_HEADER
    by_key = {(r[0], int(r[1])): r for r in rows[1:]}
    for position, (residue, sasa_text) in P60615_SPOT_ROWS.items():
        row = by_key[("P60615", position)]
        assert row[2] == residue
        assert row[3] == sasa_text


def test_sasa_csv_row_count_matches_json_rows(present_out, data):
    rows = _read_csv(present_out / "tables" / "sasa.csv")
    assert len(rows) - 1 == len(data["sasa"]["rows"])
    assert len(rows) - 1 == sum(MATURE_LENGTHS.values()) - sum(
        len(p["unresolved"]) for p in data["sasa"]["per_accession"]
    )


def test_sasa_csv_is_lf_only(present_out):
    raw = (present_out / "tables" / "sasa.csv").read_bytes()
    assert b"\r" not in raw
    assert raw.endswith(b"\n")


def test_sasa_csv_and_json_free_of_dates_and_out_path(present_out):
    for name in ("tables/sasa.csv", "report.json", "report.md"):
        text = (present_out / name).read_text(encoding="utf-8")
        assert not DATE_LIKE_RE.search(text), name
        assert str(present_out) not in text, name


def test_report_md_sasa_section_shows_provenance(present_out, data):
    text = (present_out / "report.md").read_text(encoding="utf-8")
    assert "## SASA\n\n- status: present\n" in text
    assert (
        f"- backend: biopython {Bio.__version__} · ShrakeRupley "
        "(probe_radius=1.4, n_points=100)"
    ) in text
    for entry in data["sasa"]["inputs"]:
        assert f"- input: {entry['path']} {entry['sha256']}" in text
    assert text.index("## Adapters") < text.index("## SASA") < text.index("## Tables")
    assert "tables/sasa.csv" in text
    assert "SASA values are adapter-derived" in text


def test_present_write_emits_seven_artifacts(present_out):
    assert sorted(_artifact_map(present_out)) == [
        "report.json",
        "report.md",
        "tables/adapters.csv",
        "tables/chains.csv",
        "tables/composition.csv",
        "tables/disulfides.csv",
        "tables/sasa.csv",
    ]


# ---- W: schema gate before any write (FR-4, NFR-4) ---------------------------

def test_malformed_sasa_row_raises_before_out_dir_exists(monkeypatch, tmp_path):
    # Force one out-of-range SASA value at the adapter boundary; the build
    # must refuse, so nothing reaches disk.
    import venomtriage.report as report
    from venomtriage.adapters.sasa import ResidueSasa, SasaResult

    real = report.compute_sasa

    def corrupted(pdb_path, mature_seq, **kwargs):
        result = real(pdb_path, mature_seq, **kwargs)
        first = result.residues[0]
        bad = (ResidueSasa(first.position, first.residue, -1.0),) + result.residues[1:]
        return SasaResult(result.chain, bad, result.unresolved)

    monkeypatch.setattr(report, "compute_sasa", corrupted)
    out = tmp_path / "out"
    with pytest.raises(InvariantError, match="SASA table row 0"):
        write_report(build_report(PANEL, REPO_ROOT), out)
    assert not out.exists()


# ---- X: unresolved positions are data, never CSV rows (edge) ----------------

def test_seqres_only_pdb_emits_header_only_sasa_csv(tmp_path):
    # ATOM/HETATM stripped in tmp_path: present mode, zero residues, every
    # mature position unresolved, and a header-only sasa.csv (not missing).
    p60615_pdb = REPO_ROOT / "data/fixtures/pdb/P60615.pdb"
    seqres_only = tmp_path / "P60615_seqres_only.pdb"
    seqres_only.write_text(
        "".join(
            ln for ln in p60615_pdb.read_text(encoding="utf-8").splitlines(keepends=True)
            if not ln.startswith(("ATOM", "HETATM"))
        ),
        encoding="utf-8",
    )
    panel = tmp_path / "panel.tsv"
    panel.write_text(
        "accession\tprotein_name\torganism\tfasta_path\tpdb_path\n"
        f"P60615\tAlpha-bungarotoxin\tBungarus multicinctus\t"
        "data/fixtures/fasta/P60615.fasta\t"
        f"{seqres_only}\n",
        encoding="utf-8",
    )
    result = build_report(panel, REPO_ROOT)
    assert result["sasa"]["status"] == "present"
    assert result["sasa"]["rows"] == []
    assert result["sasa"]["per_accession"][0]["unresolved"] == list(range(1, 75))
    out = tmp_path / "out"
    write_report(result, out)
    assert _read_csv(out / "tables" / "sasa.csv") == [SASA_HEADER]


def test_zero_sasa_renders_as_fixed_decimal_in_csv_and_float_in_json(present_out):
    csv_row = next(
        r for r in _read_csv(present_out / "tables" / "sasa.csv")[1:]
        if r[0] == "P60615" and r[1] == "3"
    )
    assert csv_row[3] == "0.0000"
    parsed = json.loads((present_out / "report.json").read_text(encoding="utf-8"))
    json_row = next(
        r for r in parsed["sasa"]["rows"] if r["accession"] == "P60615" and r["position"] == 3
    )
    assert json_row["sasa"] == 0.0


# ---- R/X: CLI present run and two-run byte equality --------------------------

def test_cli_present_run_writes_seven_artifacts_and_stdout_line(tmp_path):
    out = tmp_path / "out"
    result = _cli("run", "--offline", "--panel", PANEL_REL, "--out", str(out))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "tables/sasa.csv" not in result.stdout  # stdout contract unchanged
    assert (
        f"run: wrote report — {out}/report.md, {out}/report.json, "
        f"{out}/tables/*.csv"
    ) in result.stdout
    assert (out / "tables" / "sasa.csv").is_file()
    assert len(_artifact_map(out)) == 7


def test_two_present_runs_are_byte_identical_including_sasa_csv(tmp_path):
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    assert _cli("run", "--offline", "--panel", PANEL_REL, "--out", str(out_a)).returncode == 0
    assert _cli("run", "--offline", "--panel", PANEL_REL, "--out", str(out_b)).returncode == 0
    files_a = _artifact_map(out_a)
    files_b = _artifact_map(out_b)
    assert sorted(files_a) == sorted(files_b)
    assert "tables/sasa.csv" in files_a
    for name in files_a:
        assert files_a[name] == files_b[name], name


def test_two_api_writes_are_byte_identical_including_sasa_csv(data, tmp_path):
    write_report(data, tmp_path / "a")
    write_report(data, tmp_path / "b")
    assert _artifact_map(tmp_path / "a") == _artifact_map(tmp_path / "b")


def test_report_rows_are_the_upstream_compute_sasa_residues(data):
    # Wiring (not re-derivation): every report row is the residue that the
    # unchanged compute_sasa returns for the same committed PDB + mature chain.
    from venomtriage.adapters.sasa import compute_sasa

    for accession in PANEL_ORDER:
        row = next(r for r in PANEL_ROWS if r["accession"] == accession)
        mature = resolve_mature(
            parse_fasta(REPO_ROOT / row["fasta_path"]),
            _offsets()[accession],
        )
        upstream = compute_sasa(REPO_ROOT / row["pdb_path"], mature)
        expected = [
            {"accession": accession, "position": r.position, "residue": r.residue, "sasa": r.sasa}
            for r in upstream.residues
        ]
        got = [r for r in data["sasa"]["rows"] if r["accession"] == accession]
        assert got == expected, accession


def _offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {e["accession"]: e["pdb"]["pdb_to_unp_offset"] for e in manifest["fixtures"]}


PANEL_ROWS = parse_uniprot_tsv(PANEL)
