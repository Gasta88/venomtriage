"""Seam-D contract tests for committed fixture data (issue-1 S2).

Offline-only by constraint: these tests read committed files and never touch
the network. Expected values come from independent sources — AC-4 accession
literals, the manifest literals written at retrieval time (hashes), the
DEC-a panel schema, and documented FASTA/PDB format conventions — never
re-derived from production code.
"""

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PANEL = FIXTURES / "panel.tsv"
MANIFEST = FIXTURES / "manifest.json"

# AC-4 literal (findings.md §1): exactly these four accessions.
EXPECTED_ACCESSIONS = {"P60615", "P01391", "P01398", "P45639"}

# DEC-a panel.tsv schema (header order is part of the contract).
PANEL_COLUMNS = ["accession", "protein_name", "organism", "fasta_path", "pdb_path"]

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# PDB SEQRES uses three-letter residue names; FASTA uses one-letter codes.
THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
}


def _panel():
    lines = PANEL.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    rows = []
    for ln in lines[1:]:
        if not ln.strip():
            continue
        fields = ln.split("\t")
        assert len(fields) == len(PANEL_COLUMNS), (
            f"row {ln!r} has {len(fields)} fields, expected {len(PANEL_COLUMNS)}"
        )
        rows.append(dict(zip(header, fields)))
    return header, rows


def _manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _fixture_entries():
    """Yield (accession, kind, record) for all 8 manifest file records."""
    for entry in _manifest()["fixtures"]:
        yield entry["accession"], "fasta", entry["fasta"]
        yield entry["accession"], "pdb", entry["pdb"]


def _is_iso_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


# ---- panel.tsv (AC-4) -------------------------------------------------------

def test_panel_has_exact_four_accessions():
    header, rows = _panel()
    assert header == PANEL_COLUMNS
    assert {r["accession"] for r in rows} == EXPECTED_ACCESSIONS


def test_panel_no_extra_rows():
    # Exact count: a 5th row fails (AC-4 "four rows").
    _, rows = _panel()
    assert len(rows) == 4


def test_panel_paths_resolve_to_accession_files():
    # Each fasta_path/pdb_path must exist and its stem must equal the row's
    # accession, so a relocated block cannot masquerade under another row.
    _, rows = _panel()
    for r in rows:
        for col in ("fasta_path", "pdb_path"):
            path = REPO_ROOT / r[col]
            assert path.is_file(), f"{col} missing for {r['accession']}: {r[col]}"
            assert path.stem == r["accession"], (col, r["accession"], r[col])


# ---- manifest.json (AC-5 x AC-6 cross-check) --------------------------------

def test_manifest_covers_all_fixture_paths():
    m = _manifest()
    entries = m["fixtures"]
    assert {e["accession"] for e in entries} == EXPECTED_ACCESSIONS
    assert len(entries) == 4

    manifest_paths = set()
    for acc, kind, rec in _fixture_entries():
        path = REPO_ROOT / rec["path"]
        assert path.is_file(), f"manifest path missing on disk: {rec['path']}"
        manifest_paths.add(rec["path"])

    # No fixture file on disk lacks a manifest entry (both directions).
    on_disk = {
        p.relative_to(REPO_ROOT).as_posix()
        for sub, ext in (("fasta", ".fasta"), ("pdb", ".pdb"))
        for p in (FIXTURES / sub).glob(f"*{ext}")
    }
    assert on_disk == manifest_paths


def test_manifest_no_dangling_paths():
    # Provenance invariant: a manifest path pointing to a missing file fails here.
    for acc, kind, rec in _fixture_entries():
        assert (REPO_ROOT / rec["path"]).is_file(), (
            f"dangling manifest path for {acc}/{kind}: {rec['path']}"
        )


def test_manifest_sha256_matches_files():
    # Recompute hashes from committed bytes — the independent integrity check
    # against the literals recorded at retrieval time (manifest wins as source).
    for acc, kind, rec in _fixture_entries():
        raw = (REPO_ROOT / rec["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == rec["sha256"], (
            f"SHA256 drift for {acc} {kind} ({rec['path']})"
        )


def test_manifest_fields_wellformed():
    m = _manifest()
    assert m["schema_version"] == "1"
    assert _is_iso_date(m["generated"])
    assert len(m["fixtures"]) == 4
    _, panel_rows = _panel()
    panel_by_acc = {r["accession"]: r for r in panel_rows}
    for acc, kind, rec in _fixture_entries():
        assert rec["source_url"].startswith("https://"), acc
        assert _is_iso_date(rec["retrieved"]), (acc, kind)
        assert SHA256_RE.match(rec["sha256"]), (acc, kind)
        assert rec["path"], (acc, kind)
        assert Path(rec["path"]).stem == acc, (acc, kind, rec["path"])
        if kind == "fasta":
            assert Path(rec["path"]).suffix == ".fasta", (acc, kind, rec["path"])
            assert rec["path"] == panel_by_acc[acc]["fasta_path"], (
                acc, kind, rec["path"], panel_by_acc[acc]["fasta_path"]
            )
        elif kind == "pdb":
            assert Path(rec["path"]).suffix == ".pdb", (acc, kind, rec["path"])
            assert rec["path"] == panel_by_acc[acc]["pdb_path"], (
                acc, kind, rec["path"], panel_by_acc[acc]["pdb_path"]
            )
            assert rec["pdb_id"], acc
            assert rec["pdb_id"] in rec["source_url"]


def test_manifest_annotations_fields_wellformed():
    # DEC-a provenance applies to annotation fixtures too: every annotation
    # record carries the per-file {path, source_url, retrieved, sha256} keys
    # with the same types as the fasta/pdb records.
    annotations = _manifest()["annotations"]
    assert annotations, "no annotation records in manifest"
    for rec in annotations:
        for key in ("path", "source_url", "retrieved", "sha256"):
            assert key in rec, (key, rec)
        assert isinstance(rec["path"], str) and rec["path"], rec
        assert isinstance(rec["source_url"], str), rec
        assert rec["source_url"].startswith("https://"), rec
        assert isinstance(rec["retrieved"], str), rec
        assert _is_iso_date(rec["retrieved"]), rec
        assert isinstance(rec["sha256"], str), rec
        assert SHA256_RE.match(rec["sha256"]), rec


# ---- fixture file sanity (AC-5, format conventions) --------------------------

@pytest.mark.parametrize("acc", sorted(EXPECTED_ACCESSIONS))
def test_fasta_files_selfconsistent(acc):
    text = (FIXTURES / "fasta" / f"{acc}.fasta").read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if ln]
    assert lines[0].startswith(">"), acc
    assert acc in lines[0], f"FASTA header lacks accession {acc}: {lines[0]}"
    assert len(lines) >= 2, f"no sequence lines for {acc}"


@pytest.mark.parametrize("acc", sorted(EXPECTED_ACCESSIONS))
def test_pdb_files_nonempty_with_atom_records(acc):
    text = (FIXTURES / "pdb" / f"{acc}.pdb").read_text(encoding="utf-8")
    atom_lines = [ln for ln in text.splitlines() if ln.startswith("ATOM")]
    assert atom_lines, f"no ATOM records in {acc}.pdb (truncated or error page?)"


@pytest.mark.parametrize("acc", sorted(EXPECTED_ACCESSIONS))
def test_pdb_dbref_carries_accession(acc):
    # Content identity: the DBREF record must name this UniProt accession.
    text = (FIXTURES / "pdb" / f"{acc}.pdb").read_text(encoding="utf-8")
    dbref_lines = [ln for ln in text.splitlines() if ln.startswith("DBREF")]
    assert dbref_lines, f"no DBREF records in {acc}.pdb"
    assert any(acc in ln.split() for ln in dbref_lines), (
        f"DBREF in {acc}.pdb lacks accession {acc}: {dbref_lines}"
    )


@pytest.mark.parametrize("acc", sorted(EXPECTED_ACCESSIONS))
def test_pdb_seqres_matches_fasta_at_offset(acc):
    # SEQRES (for the chain DBREF maps to this accession) must equal the FASTA
    # precursor starting at the recorded pdb_to_unp_offset (0-indexed).
    pdb_text = (FIXTURES / "pdb" / f"{acc}.pdb").read_text(encoding="utf-8")
    fasta_text = (FIXTURES / "fasta" / f"{acc}.fasta").read_text(encoding="utf-8")
    fasta_seq = "".join(
        ln.strip() for ln in fasta_text.splitlines() if ln and not ln.startswith(">")
    )

    dbref = next(
        (ln.split() for ln in pdb_text.splitlines()
         if ln.startswith("DBREF") and acc in ln.split()),
        None,
    )
    assert dbref is not None, f"no DBREF for {acc} in {acc}.pdb"
    chain = dbref[2]

    seqres = []
    for ln in pdb_text.splitlines():
        if ln.startswith("SEQRES"):
            fields = ln.split()
            if fields[2] == chain:
                seqres.extend(THREE_TO_ONE[r] for r in fields[4:])
    seqres_seq = "".join(seqres)

    entry = next(e for e in _manifest()["fixtures"] if e["accession"] == acc)
    offset = entry["pdb"]["pdb_to_unp_offset"]
    assert seqres_seq == fasta_seq[offset:], (
        f"SEQRES for {acc} chain {chain} != FASTA[{offset}:]"
    )
