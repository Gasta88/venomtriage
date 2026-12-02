"""Seam-C/D/E contract tests for composition invariants (issue-2 S3-S5).

Offline-only; expected values are independent literals from
specs/issue-2-findings.md (§2.4 sequences/prefixes, §2.6 offset arithmetic)
and the committed PDB SEQRES records — never recomputed by the code under
test. Mature-boundary source: DEC-e Option A (signal_start ==
manifest.pdb_to_unp_offset, gated by the SEQRES equivalence test below).
"""

import json
from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.composition import resolve_mature
from venomtriage.invariants.parsers import parse_fasta

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
MANIFEST = FIXTURES / "manifest.json"

# PDB SEQRES three-letter -> one-letter mapping (PDB format convention;
# same table as tests/test_fixtures.py).
THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
}

# API-contract table (findings.md §2.4 prefixes, §2.6 length arithmetic).
PANEL_EXPECTATIONS = {
    "P60615": {"mature_len": 74, "prefix": "IVCHTTATSPISAVTCPPG"},
    "P01391": {"mature_len": 71, "prefix": "IRCFITPDITSKDCPNGHV"},
    "P01398": {"mature_len": 66, "prefix": "RTCLISPSSTPQTCPNGQD"},
    "P45639": {"mature_len": 36, "prefix": "MCMPCFTTDHQMARKCDDC"},
}


def _offsets():
    """accession -> committed pdb_to_unp_offset (UniProt-derived annotation)."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _pdb_seqres_mature(acc):
    """Mature chain derived from the committed PDB SEQRES records only —
    an independent source for the DEC-e equivalence gate."""
    pdb_text = (FIXTURES / "pdb" / f"{acc}.pdb").read_text(encoding="utf-8")
    dbref = next(
        ln.split() for ln in pdb_text.splitlines()
        if ln.startswith("DBREF") and acc in ln.split()
    )
    chain = dbref[2]
    residues = []
    for ln in pdb_text.splitlines():
        if ln.startswith("SEQRES") and ln.split()[2] == chain:
            residues.extend(THREE_TO_ONE[r] for r in ln.split()[4:])
    return "".join(residues)


# ---- seam C: resolve_mature --------------------------------------------------

@pytest.mark.parametrize("acc", sorted(PANEL_EXPECTATIONS))
def test_resolve_mature_four_toxins(acc):
    # DEC-e Option A: signal_start is the committed pdb_to_unp_offset.
    mature = resolve_mature(parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"),
                            _offsets()[acc])
    expected = PANEL_EXPECTATIONS[acc]
    assert len(mature) == expected["mature_len"]
    assert mature.startswith(expected["prefix"])
    assert mature == parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta")[
        _offsets()[acc]:
    ]


@pytest.mark.parametrize("acc", sorted(PANEL_EXPECTATIONS))
def test_mature_matches_pdb_seqres_convention(acc):
    # DEC-e gate (offline): sliced mature == SEQRES-derived mature chain.
    mature = resolve_mature(parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"),
                            _offsets()[acc])
    assert mature == _pdb_seqres_mature(acc)


def test_resolve_mature_invalid_signal_start_raises():
    with pytest.raises(InvariantError, match="signal_start"):
        resolve_mature("ABC", -1)
    with pytest.raises(InvariantError, match="signal_start"):
        resolve_mature("ABC", 3)


def test_resolve_mature_signal_start_zero():
    # The two already-mature fixtures (offset 0): full sequence returned.
    assert resolve_mature("ACDEFG", 0) == "ACDEFG"


def test_resolve_mature_signal_start_last_index():
    assert resolve_mature("ABC", 2) == "C"
