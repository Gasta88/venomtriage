"""Seam K/M — panel-wide disulfide invariants + numbering bridge (issue-3 S5).

End-to-end pipeline over the four committed panel fixtures:
``parse_fasta → resolve_mature → parse_pdb_ssbonds → validate_disulfides →
validate_disulfide_table`` (AC-7). Offline; expected values are independent
literals from specs/issue-3-findings.md §2.4 (Cys counts 10/10/10/8), §2.5
(SSBOND bond counts 5/5/5/4) and §2.7 (DBREF ranges 1–74 / 1–71 / 1–66 /
1–36) — never recomputed by the code under test. The mature chain comes
from issue-2's ``resolve_mature`` with the manifest offset (DEC-e, consumed
not re-derived). Seam M re-runs the `make ci` gate commands as CI does.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from venomtriage.invariants import (
    composition,
    cysteine_framework,
    interchain,
    intrachain,
    parse_fasta,
    parse_pdb_ssbonds,
    parse_uniprot_tsv,
    pdb_chain_for_accession,
    resolve_mature,
    validate_disulfide_table,
    validate_disulfides,
)
from venomtriage.invariants.disulfides import MATURE_CHAIN

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PANEL = FIXTURES / "panel.tsv"
MANIFEST = FIXTURES / "manifest.json"

# findings.md §2.4 Cys counts, §2.5 SSBOND bond counts, §2.7 DBREF range
# (chain selected for the accession) — independent literals.
PANEL_DISULFIDE_EXPECTATIONS = {
    "P60615": {"cys": 10, "bonds": 5, "dbref": (1, 74)},
    "P01391": {"cys": 10, "bonds": 5, "dbref": (1, 71)},
    "P01398": {"cys": 10, "bonds": 5, "dbref": (1, 66)},
    "P45639": {"cys": 8, "bonds": 4, "dbref": (1, 36)},
}


def _offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _run_pipeline(acc):
    """Mature chain (DEC-e) → SSBOND annotation → disulfide invariants."""
    precursor = parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta")
    mature = resolve_mature(precursor, _offsets()[acc])
    pdb_path = FIXTURES / "pdb" / f"{acc}.pdb"
    chain = pdb_chain_for_accession(pdb_path, acc)
    bonds = parse_pdb_ssbonds(pdb_path, chain)
    report = validate_disulfides(mature, bonds)
    return mature, chain, bonds, report


def _table_rows(acc, chain, report):
    """Report bonds emitted as table rows (FR-11 shape)."""
    rows = [
        {"accession": acc, "chain": chain,
         "start": bond.left.position, "end": bond.right.position,
         "kind": "intrachain"}
        for bond in report.intrachain_bonds
    ]
    for bond in report.interchain_bonds:
        if bond.left.chain == MATURE_CHAIN:
            mature_site, partner = bond.left, bond.right
        else:
            mature_site, partner = bond.right, bond.left
        rows.append({"accession": acc, "chain": partner.chain,
                     "start": mature_site.position, "end": partner.position,
                     "kind": "interchain"})
    return rows


def _dbref_range(acc, chain):
    """DBREF start/end read independently from the verbatim record bytes
    (§2.7) — the expected side of the numbering-bridge assertion."""
    text = (FIXTURES / "pdb" / f"{acc}.pdb").read_text(encoding="utf-8")
    for line in text.splitlines():
        if line.startswith("DBREF"):
            parts = line.split()
            if parts[2] == chain and parts[5:7] == ["UNP", acc]:
                return int(parts[3]), int(parts[4])
    raise AssertionError(f"no DBREF for {acc} chain {chain}")


# ---- seam K: numbering bridge (asserted, not assumed — FR-9/R-4) --------------

@pytest.mark.parametrize("acc", sorted(PANEL_DISULFIDE_EXPECTATIONS))
def test_ssbond_endpoints_are_cys_for_all_four(acc):
    # Two independent committed sources must agree: FASTA §2.4 framework
    # vs PDB §2.5 SSBOND endpoints.
    mature, _, bonds, _ = _run_pipeline(acc)
    framework = set(cysteine_framework(mature))
    for bond in bonds:
        assert bond.left.position in framework
        assert bond.right.position in framework


@pytest.mark.parametrize("acc", sorted(PANEL_DISULFIDE_EXPECTATIONS))
def test_dbref_range_length_matches_mature_length(acc):
    mature, chain, _, _ = _run_pipeline(acc)
    start, end = _dbref_range(acc, chain)
    assert end - start + 1 == len(mature)


# ---- seam K: panel-wide invariants (AC-7) --------------------------------------

@pytest.mark.parametrize("acc", sorted(PANEL_DISULFIDE_EXPECTATIONS))
def test_panel_fixtures_pass_disulfide_invariants(acc):
    # AC-7: no InvariantError on any committed fixture; counts and
    # confidence from findings.md §2.4/§2.5 literals (C-3).
    mature, chain, bonds, report = _run_pipeline(acc)
    expected = PANEL_DISULFIDE_EXPECTATIONS[acc]
    assert report.cys_count == expected["cys"]
    assert len(report.intrachain_bonds) == expected["bonds"]
    assert report.interchain_bonds == ()
    assert report.unpaired_cys == ()
    assert report.confidence == "annotated"


# ---- seam K → J → I → L: E2E full pipeline -------------------------------------

def test_full_disulfide_pipeline():
    # panel.tsv drives it; composition passing first is issue-2's contract,
    # re-checked here before the disulfide layer runs.
    rows = parse_uniprot_tsv(PANEL)
    assert {row["accession"] for row in rows} == set(
        PANEL_DISULFIDE_EXPECTATIONS
    )
    for row in rows:
        acc = row["accession"]
        precursor = parse_fasta(REPO_ROOT / row["fasta_path"])
        mature = resolve_mature(precursor, _offsets()[acc])
        composition(mature)  # issue-2 reuse — composition passes first
        pdb_path = REPO_ROOT / row["pdb_path"]
        chain = pdb_chain_for_accession(pdb_path, acc)
        bonds = parse_pdb_ssbonds(pdb_path, chain)
        report = validate_disulfides(mature, bonds)
        validate_disulfide_table(_table_rows(acc, chain, report))
        assert report.cys_count == PANEL_DISULFIDE_EXPECTATIONS[acc]["cys"]


# ---- seam M: the `make ci` gate as CI invokes it --------------------------------

def test_make_ci_green():
    # Makefile `lint` = python -m compileall -q src tests (DEC-b): prove the
    # two new src modules and three new test files byte-compile; then prove
    # the whole suite collects offline (Makefile `test` = pytest tests/ -v).
    lint = subprocess.run(
        [
            sys.executable, "-m", "compileall", "-q",
            "src/venomtriage/invariants/disulfides.py",
            "src/venomtriage/invariants/pdb_records.py",
            "tests/test_invariants_disulfides.py",
            "tests/test_invariants_pdb_records.py",
            "tests/test_invariants_disulfide_panel.py",
        ],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert lint.returncode == 0, lint.stderr
    collect = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "--collect-only", "-q"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert collect.returncode == 0, collect.stdout[-800:]
    for suite in (
        "test_invariants_disulfides.py",
        "test_invariants_pdb_records.py",
        "test_invariants_disulfide_panel.py",
    ):
        assert suite in collect.stdout


# ---- AC-6 resolved via DEC-g option (a) ----------------------------------------

def _disulfide_rows():
    """Committed UniProt FT DISULFID annotation (data/fixtures/disulfides.tsv,
    fetched 2026-12-02, SHA256-pinned in manifest.json per DEC-a). Positions
    are verbatim UniProt precursor numbering; mature conversion uses the
    committed manifest offset (DEC-e machinery)."""
    return parse_uniprot_tsv(FIXTURES / "disulfides.tsv")


def _annotation_bonds(acc):
    """TSV rows → bonds in mature numbering (interchain-preferred).

    UniProt annotates P01391's {3,20} pair in two mutually exclusive
    states — intrachain "In monomer, partial" and interchain "in homodimer;
    partial" (PDB 4AEA). AC-6's claim is the interchain state, so an
    intrachain row whose unordered pair is also annotated interchain is
    superseded. Nothing is dropped silently: all 21 fetched features stay
    in the hashed fixture; the selection is explicit here.
    """
    offset = _offsets()[acc]
    intra, inter = [], []
    for row in _disulfide_rows():
        if row["accession"] != acc:
            continue
        start = int(row["start"]) - offset
        end = int(row["end"]) - offset
        if row["partner_chain"] == row["chain"]:
            intra.append((start, end))
        else:
            inter.append((start, end, row["partner_chain"]))
    inter_pairs = {frozenset((s, e)) for s, e, _ in inter}
    return [
        intrachain(s, e) for s, e in intra if frozenset((s, e)) not in inter_pairs
    ] + [interchain(s, pc, e) for s, e, pc in inter]


def test_disulfides_fixture_sha256_matches_manifest():
    # DEC-a provenance: every number in the AC-6 tests traces to a hashed
    # input — the annotation fixture is re-verified on every run.
    record = next(
        a
        for a in json.loads(MANIFEST.read_text(encoding="utf-8"))["annotations"]
        if a["path"] == "data/fixtures/disulfides.tsv"
    )
    raw = (REPO_ROOT / record["path"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == record["sha256"]


def test_acobratoxin_partial_confidence():
    # AC-6 as written, resolved via DEC-g option (a): the authoritative
    # UniProt FT DISULFID annotation names an INTERCHAIN partner for
    # α-cobratoxin (Cys3 ↔ Cys20 across the homodimer, marked "partial"),
    # so P01391 passes the disulfide invariants with confidence "partial".
    # (Stage 1 of S6 recorded the PDB-source-only view as an explicit
    # xfail — the committed 1CTX is single-chain and fully paired.)
    acc = "P01391"
    mature = resolve_mature(
        parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"), _offsets()[acc]
    )
    report = validate_disulfides(mature, _annotation_bonds(acc))
    assert report.confidence == "partial"
    assert len(report.interchain_bonds) == 2
    assert len(report.intrachain_bonds) == 4
    assert report.unpaired_cys == ()
    validate_disulfide_table(_table_rows(acc, "A", report))


@pytest.mark.parametrize("acc", sorted(PANEL_DISULFIDE_EXPECTATIONS))
def test_uniprot_annotation_matches_ssbond_equivalence(acc):
    # DEC-g equivalence gate (the DEC-e pattern): with the UniProt
    # annotation committed, the committed SSBOND records become the second
    # source — the UniProt intrachain rows, converted to mature numbering
    # via the manifest offset, equal the SSBOND-derived bond set exactly.
    offset = _offsets()[acc]
    uniprot_intra = {
        (int(row["start"]) - offset, int(row["end"]) - offset)
        for row in _disulfide_rows()
        if row["accession"] == acc and row["partner_chain"] == row["chain"]
    }
    pdb_path = FIXTURES / "pdb" / f"{acc}.pdb"
    bonds = parse_pdb_ssbonds(pdb_path, pdb_chain_for_accession(pdb_path, acc))
    assert uniprot_intra == {
        (bond.left.position, bond.right.position) for bond in bonds
    }
