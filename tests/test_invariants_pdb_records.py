"""Seam J — PDB connectivity-record reader (issue-3 S4, FR-8).

Offline; expected bond sets are the verbatim `SSBOND` records from
specs/issue-3-findings.md §2.5 and the `DBREF` records from §2.7 — never
recomputed by the code under test. The reader touches header connectivity
records only: no ATOM/HETATM coordinates, distances, occupancies, geometry
or model iteration (Out of Scope: "PDB structure validation").
"""

from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.disulfides import MATURE_CHAIN, CysSite, Disulfide
from venomtriage.invariants.pdb_records import (
    parse_pdb_ssbonds,
    pdb_chain_for_accession,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PDB_DIR = FIXTURES / "pdb"

# findings.md §2.5 verbatim SSBOND endpoints (1-based, == mature numbering).
EXPECTED_SSBONDS = {
    "P01391": {(3, 20), (14, 41), (26, 30), (45, 56), (57, 62)},
    "P60615": {(3, 23), (16, 44), (29, 33), (48, 59), (60, 65)},
    "P01398": {(3, 21), (14, 42), (27, 31), (46, 58), (59, 64)},
    "P45639": {(2, 19), (5, 28), (16, 33), (20, 35)},
}


def _mature_bond(i, j):
    return Disulfide(CysSite(MATURE_CHAIN, i), CysSite(MATURE_CHAIN, j))


def _assert_exact_chain_a(acc):
    bonds = parse_pdb_ssbonds(PDB_DIR / f"{acc}.pdb", "A")
    assert {
        (bond.left.position, bond.right.position) for bond in bonds
    } == EXPECTED_SSBONDS[acc]
    # Selected-chain endpoints are mapped onto the mature chain (C-4 bridge).
    assert all(
        bond.left.chain == MATURE_CHAIN and bond.right.chain == MATURE_CHAIN
        for bond in bonds
    )


# ---- SSBOND extraction --------------------------------------------------------

def test_parse_ssbonds_p01391_exact_set():
    # findings.md §2.5 (1CTX): 5 intrachain-A bonds, chain B never exists.
    _assert_exact_chain_a("P01391")


def test_parse_ssbonds_p60615_exact_set_and_excludes_other_accession_chain():
    # findings.md §2.5 (1ABT): 5 intrachain-A bonds; chain B is P02710.
    _assert_exact_chain_a("P60615")
    assert pdb_chain_for_accession(PDB_DIR / "P60615.pdb", "P60615") == "A"
    # The co-crystallized partner resolves to chain B and contributes no
    # P60615 bond: 1ABT has no SSBOND endpoint in chain B at all (C-5).
    assert pdb_chain_for_accession(PDB_DIR / "P60615.pdb", "P02710") == "B"
    assert parse_pdb_ssbonds(PDB_DIR / "P60615.pdb", "B") == []


def test_pdb_chain_tiebreak_first_listed():
    # findings.md §2.7 (1KBA): two DBREF rows (A, B) both name P01398;
    # DEC-d's first-listed rule resolves the tie to "A".
    assert pdb_chain_for_accession(PDB_DIR / "P01398.pdb", "P01398") == "A"


def test_parse_ssbonds_p01398_and_p45639_exact_sets():
    # findings.md §2.5: 1KBA chain A only (the five B–B records are excluded
    # when chain="A"); 1CHL four intrachain-A bonds.
    _assert_exact_chain_a("P01398")
    _assert_exact_chain_a("P45639")


def test_parse_ssbonds_no_per_model_duplicates():
    # C-6: 1ABT has 4 MODELs, 1CHL has 7 — SSBOND sits in the header once;
    # the parser must return each record exactly once.
    assert len(parse_pdb_ssbonds(PDB_DIR / "P60615.pdb", "A")) == 5
    assert len(parse_pdb_ssbonds(PDB_DIR / "P45639.pdb", "A")) == 4


def test_parse_ssbonds_chain_none_returns_raw_labels():
    # Inspection mode (API contract): chain=None keeps raw PDB labels;
    # findings.md §2.5: 1KBA holds 5 A–A + 5 B–B records = 10.
    bonds = parse_pdb_ssbonds(PDB_DIR / "P01398.pdb")
    assert len(bonds) == 10
    assert {
        (bond.left.chain, bond.left.position, bond.right.chain,
         bond.right.position)
        for bond in bonds
    } == {
        ("A", 3, "A", 21), ("A", 14, "A", 42), ("A", 27, "A", 31),
        ("A", 46, "A", 58), ("A", 59, "A", 64),
        ("B", 3, "B", 21), ("B", 14, "B", 42), ("B", 27, "B", 31),
        ("B", 46, "B", 58), ("B", 59, "B", 64),
    }


def test_parse_ssbonds_unknown_accession_raises():
    with pytest.raises(InvariantError):
        pdb_chain_for_accession(PDB_DIR / "P45639.pdb", "P99999")


# ---- negative controls on hand-built record bytes -----------------------------

def test_parse_ssbonds_non_cys_record_raises(tmp_path):
    # Format-breach contract: fields 2/5 must be CYS.
    pdb = tmp_path / "broken.pdb"
    pdb.write_text(
        "SSBOND   1 SER A    3    CYS A   20"
        "                          1555   1555  2.03\n",
        encoding="utf-8",
    )
    with pytest.raises(InvariantError):
        parse_pdb_ssbonds(pdb, "A")


def test_parse_ssbonds_truncated_record_raises(tmp_path):
    # Format-breach contract: fewer than 8 fields must raise InvariantError,
    # not a bare IndexError from indexing.
    pdb = tmp_path / "truncated.pdb"
    pdb.write_text("SSBOND   1 CYS A    3    CYS A\n", encoding="utf-8")
    with pytest.raises(InvariantError):
        parse_pdb_ssbonds(pdb, "A")


def test_parse_ssbonds_non_numeric_position_raises(tmp_path):
    # Format-breach contract: residue numbers must be ints; a bad field must
    # raise InvariantError naming the line, not a bare ValueError.
    pdb = tmp_path / "nonnumeric.pdb"
    pdb.write_text(
        "SSBOND   1 CYS A    X    CYS A   20"
        "                          1555   1555  2.03\n",
        encoding="utf-8",
    )
    with pytest.raises(InvariantError):
        parse_pdb_ssbonds(pdb, "A")


def test_parse_ssbonds_cross_chain_record_returned_labelled(tmp_path):
    # API-contract filter rule: every bond with at least one endpoint in
    # `chain` is returned — the selected-chain endpoint maps to
    # MATURE_CHAIN, the partner keeps its PDB letter (so the validator
    # classifies it interchain, FR-5/AC-3); the B–B bond has no endpoint
    # in "A" and is excluded. Expected from hand-built record bytes
    # (no committed fixture has a cross-chain SSBOND, findings.md §2.5).
    pdb = tmp_path / "cross.pdb"
    pdb.write_text(
        "SSBOND   1 CYS A    3    CYS B    7"
        "                          1555   1555  2.03\n"
        "SSBOND   2 CYS B    4    CYS B    9"
        "                          1555   1555  2.03\n",
        encoding="utf-8",
    )
    assert parse_pdb_ssbonds(pdb, "A") == [
        Disulfide(CysSite(MATURE_CHAIN, 3), CysSite("B", 7))
    ]


def test_parse_ssbonds_dedupes_repeated_records(tmp_path):
    # FR-8/C-6: repeated SSBOND connectivity (e.g. a deposit that repeats
    # records per model) is dropped preserving first occurrence.
    pdb = tmp_path / "dupes.pdb"
    pdb.write_text(
        "SSBOND   1 CYS A    3    CYS A   20"
        "                          1555   1555  2.03\n"
        "SSBOND   2 CYS A    3    CYS A   20"
        "                          1555   1555  2.03\n",
        encoding="utf-8",
    )
    assert parse_pdb_ssbonds(pdb, "A") == [_mature_bond(3, 20)]
