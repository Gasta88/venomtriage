"""Seam V — fixture-mutation suite (issue-6, AC-1…AC-7 + AC-9).

Each mutation test copies committed fixture bytes into pytest's
``tmp_path``, applies exactly **one** corruption, calls the public invariant
function that guards the corrupted relation, and asserts the specific
``InvariantError`` message (FR-1). Committed fixtures are never modified
(DEC-a): ``tests/test_fixtures.py`` stays green as the hermeticity proof.

Expected values are independent: committed-bytes literals or the mutation
definitions themselves (e.g. 73 = 74 − 1) — never recomputed by the
module under test.

DEC-m scope: ``_reference_chain`` serves AC-1 and the FR-9 negative control
**only**; AC-3's SSBOND chain comes from ``pdb_chain_for_accession``.
"""

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

from venomtriage.adapters.sasa import validate_sasa_table
from venomtriage.errors import InvariantError
from venomtriage.invariants import (
    check_composition,
    composition,
    parse_fasta,
    parse_pdb_ssbonds,
    pdb_chain_for_accession,
    resolve_mature,
    validate_composition_table,
    validate_disulfides,
)
from venomtriage.invariants.pdb_chains import (
    map_residues,
    parse_pdb,
    select_toxin_chain,
    verify_chain_identity,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
FASTA_DIR = FIXTURES / "fasta"
PDB_DIR = FIXTURES / "pdb"
STRUCT_DIR = FIXTURES / "structures"
MANIFEST = FIXTURES / "manifest.json"

P60615_FASTA = FASTA_DIR / "P60615.fasta"
P45639_FASTA = FASTA_DIR / "P45639.fasta"
P60615_PDB = PDB_DIR / "P60615.pdb"
P45639_PDB = PDB_DIR / "P45639.pdb"
YI7_PDB = STRUCT_DIR / "1YI7.pdb"

# Independent expected literals (findings §2.9): P60615 precursor is 95
# residues with manifest offset 21 -> mature 74; P45639 mature is 36.
P60615_MATURE_LEN = 74
P45639_MATURE_LEN = 36

# Expected raise substrings (findings §2.8 message skeletons + the mutation
# definitions). FR-12: the eight AC keys' values are pairwise distinct and
# mutually non-containment — pinned by test_distinctness_register.
EXPECTED_MESSAGES = {
    "AC-1": (
        f"chain identity mismatch: pdb len {P60615_MATURE_LEN} vs mature "
        f"len {P60615_MATURE_LEN - 1}"
    ),
    "AC-1_detail": "identical over the shared prefix",
    "AC-2": "unknown residue 'X' at index 0",
    "AC-3": "disulfide position 19 is 'S', not Cys",
    "AC-4": "SEQRES record names unknown residue 'MSE'",
    "AC-5": (
        f"lies outside the mature chain: position {P45639_MATURE_LEN + 1} "
        f"is not in 1..{P45639_MATURE_LEN}"
    ),
    "AC-6": "composition table row 0 missing required column 'count'",
    "AC-7": (
        f"composition sum {P45639_MATURE_LEN + 1} != mature length "
        f"{P45639_MATURE_LEN}"
    ),
    "AC-8": (
        "SASA table row 0 column 'position' value 0 outside range (1, None)"
    ),
    "AC-9": "SASA table row 0 column 'sasa' value nan is not finite",
}


def _offsets():
    """Manifest ``pdb_to_unp_offset`` map (DEC-e: consumed, not re-derived)."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _reference_chain(pdb_path, fasta_path, offset):
    """Derived reference chain sequence for the unmutated committed pair.

    DEC-m scope: AC-1 and the negative control ONLY — never AC-3's SSBOND
    chain (that resolves via ``pdb_chain_for_accession``, DEC-g). Nothing
    is hard-coded: mature via ``resolve_mature`` (DEC-e), chain via the
    ``select_toxin_chain`` SEQRES scan (DEC-h), sequence via ``parse_pdb``.
    """
    mature = resolve_mature(parse_fasta(fasta_path), offset)
    chain = select_toxin_chain(pdb_path, mature)
    return parse_pdb(pdb_path)[chain]


def _mutated_fasta_copy(tmp_path, source, mutate):
    """Copy a committed FASTA into ``tmp_path`` with ``mutate`` applied to
    the concatenated sequence. The ``>`` header is preserved verbatim (R-6)
    so ``parse_fasta`` succeeds before the invariant under test runs."""
    lines = source.read_text(encoding="utf-8").splitlines()
    header = lines[0]
    assert header.startswith(">"), header
    sequence = "".join(ln.strip() for ln in lines[1:] if ln.strip())
    destination = tmp_path / source.name
    destination.write_text(f"{header}\n{mutate(sequence)}\n", encoding="utf-8")
    return destination


def _atom_record(serial, res_name, chain, res_seq):
    """Build one ATOM record at the documented fixed columns (findings
    §2.10 builder idiom, as in tests/test_invariants_pdb_chains.py):
    altLoc col 17 blank, resName 18-20, chainID 22, resSeq 23-26, iCode 27
    blank; coordinates are placeholder blanks — never parsed."""
    line = [" "] * 80
    line[0:6] = list("ATOM  ")
    line[6:11] = list(f"{serial:>5}")
    line[12:16] = list("CA")
    line[17:20] = list(f"{res_name:>3}")
    line[21:22] = list(chain)
    line[22:26] = list(f"{res_seq:>4}")
    line[30:38] = list("1.000")
    line[38:46] = list("2.000")
    line[46:54] = list("3.000")
    line[54:60] = list("1.00")
    return "".join(line)[:66]


# ---- AC-1: chain arithmetic (FR-2) -------------------------------------------

def test_ac1_chain_arithmetic_truncation_raises(tmp_path):
    # Drop the final residue of a P60615 FASTA copy (95 -> 94): the mature
    # chain becomes 73 while the derived SEQRES reference stays 74, so
    # verify_chain_identity must raise naming both lengths (findings §2.8
    # pdb_chains.py:196; 74 = §2.9 literal, 73 = 74 - 1 by mutation def).
    offset = _offsets()["P60615"]
    reference = _reference_chain(P60615_PDB, P60615_FASTA, offset)
    truncated = _mutated_fasta_copy(tmp_path, P60615_FASTA, lambda seq: seq[:-1])
    mature = resolve_mature(parse_fasta(truncated), offset)
    # Mutation-definition preconditions (independent of the module under test).
    assert len(reference) == P60615_MATURE_LEN
    assert len(mature) == P60615_MATURE_LEN - 1
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-1"])
    ) as excinfo:
        verify_chain_identity(reference, mature)
    # Truncation keeps the shared prefix identical — the detail clause of
    # the same raise (findings §2.8: detail = "identical over the shared
    # prefix" when no divergence index exists).
    assert EXPECTED_MESSAGES["AC-1_detail"] in str(excinfo.value)


# ---- FR-9: negative control (harness proves itself) --------------------------

def test_negative_control_unmutated_pair_passes():
    # The suite must fail on corruption, not on a broken harness: the
    # unmutated committed pair returns None (no raise) through the exact
    # helper path AC-1 uses (DEC-h equality contract).
    offset = _offsets()["P60615"]
    reference = _reference_chain(P60615_PDB, P60615_FASTA, offset)
    mature = resolve_mature(parse_fasta(P60615_FASTA), offset)
    assert verify_chain_identity(reference, mature) is None


# ---- AC-2: composition unknown residue (FR-3) --------------------------------

def test_ac2_composition_unknown_residue_raises(tmp_path):
    # Replace the first residue of a P45639 FASTA copy (M at index 0 -> X;
    # §2.9 first byte is 'M'). composition() must name the residue and its
    # index (findings §2.8 composition.py:43).
    mutated = _mutated_fasta_copy(
        tmp_path, P45639_FASTA, lambda seq: "X" + seq[1:]
    )
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-2"])
    ):
        composition(parse_fasta(mutated))


# ---- AC-7: totals reconcile (FR-8) --------------------------------------------

def test_ac7_totals_reconcile_raises():
    # Increment one residue count by +1 in counts derived from the committed
    # P45639 mature chain: composition(mature) sums to 36 by construction
    # (§2.9), so the corrupted dict sums to 37 != mature length 36
    # (findings §2.8 composition.py:56; 37 = 36 + 1 by mutation definition).
    offset = _offsets()["P45639"]
    mature = resolve_mature(parse_fasta(P45639_FASTA), offset)
    counts = composition(mature)
    assert sum(counts.values()) == P45639_MATURE_LEN
    counts[min(counts)] += 1  # deterministic single +1 corruption
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-7"])
    ):
        check_composition(counts, P45639_MATURE_LEN)


# ---- AC-3: disulfide endpoint Cys -> Ser (FR-4) --------------------------------

def test_ac3_disulfide_endpoint_not_cys_raises(tmp_path):
    # Change the bonded Cys at mature position 19 of a P45639 FASTA copy to
    # Ser — position 19 is bonded per the committed SSBOND (2, 19) (§2.9),
    # and the endpoint-not-Cys row of the DEC-f decision table raises
    # unconditionally (findings §2.8 disulfides.py:132). Per DEC-m/DEC-g the
    # bonds come from pdb_chain_for_accession + parse_pdb_ssbonds;
    # _reference_chain is deliberately NOT used here.
    offset = _offsets()["P45639"]
    original = resolve_mature(parse_fasta(P45639_FASTA), offset)
    assert original[18] == "C"  # §2.9: Cys at 1-based {2,5,16,19,20,28,33,35}
    mutated_file = _mutated_fasta_copy(
        tmp_path, P45639_FASTA, lambda seq: seq[:18] + "S" + seq[19:]
    )
    mutated = resolve_mature(parse_fasta(mutated_file), offset)
    chain = pdb_chain_for_accession(P45639_PDB, "P45639")
    bonds = parse_pdb_ssbonds(P45639_PDB, chain)
    assert any(
        {bond.left.position, bond.right.position} == {2, 19} for bond in bonds
    ), "committed SSBOND (2, 19) (§2.9) must cover the mutated position"
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-3"])
    ):
        validate_disulfides(mutated, bonds)


# ---- AC-4: structure identity, wrong PDB (FR-5) --------------------------------

def test_ac4_structure_identity_wrong_pdb_raises():
    # Swap the panel PDB for the committed permanent wrong-PDB negative
    # (F5 class): 1YI7 is a Clostridium xylosidase whose SEQRES names MSE,
    # so the scan breaches the unknown-SEQRES-residue guard first — the
    # verified raise path pinned green by test_1yi7_rejection_names_the_
    # offending_record (findings §2.8 pdb_chains.py:98, §2.9/§2.11; R-2:
    # assert MSE, never "no chain"). Fixture is read-only (DEC-j).
    offset = _offsets()["P60615"]
    mature = resolve_mature(parse_fasta(P60615_FASTA), offset)
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-4"])
    ):
        select_toxin_chain(YI7_PDB, mature)


# ---- AC-5: coordinate mapping, residue beyond mature end (FR-6) ----------------

def test_ac5_coordinate_mapping_out_of_range_raises(tmp_path):
    # Append one ATOM record for chain A at resSeq 37 = len(mature) + 1 —
    # the smallest out-of-range add; committed chain-A ATOMs are 1..36
    # (§2.9), so the appended resSeq cannot collide (R-3). The DEC-i bridge
    # (seqres_first = 1) lands on position 37, outside 1..36, and the range
    # guard raises (findings §2.8 pdb_chains.py:341).
    offset = _offsets()["P45639"]
    mature = resolve_mature(parse_fasta(P45639_FASTA), offset)
    pdb_copy = tmp_path / P45639_PDB.name
    pdb_copy.write_text(
        P45639_PDB.read_text(encoding="utf-8")
        + _atom_record(99999, "ALA", "A", P45639_MATURE_LEN + 1)
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-5"])
    ):
        map_residues(pdb_copy, mature)


# ---- AC-6: table schema, missing required column (FR-7) ------------------------

def test_ac6_table_schema_missing_column_raises():
    # Composition rows built test-local (collections.Counter over the
    # committed P45639 mature chain — independent of the module under test),
    # then the required `count` key is deleted from row 0. The schema guard
    # names the row index and the missing column (findings §2.8
    # composition.py:82; COMPOSITION_SCHEMA columns ["residue", "count"]).
    offset = _offsets()["P45639"]
    mature = resolve_mature(parse_fasta(P45639_FASTA), offset)
    rows = [
        {"residue": residue, "count": count}
        for residue, count in sorted(Counter(mature).items())
    ]
    del rows[0]["count"]
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-6"])
    ):
        validate_composition_table(rows)


# ---- issue-25: SASA table, position below declared range ----------------------

def test_sasa_table_position_out_of_range_raises():
    # A well-formed SASA row (SASA_SCHEMA contract literals, not the module
    # under test) with position corrupted to 0 — below the declared (1, None)
    # lower bound — must be rejected before any artifact write (sasa.py:88-95).
    # Stdlib-only path: validate_sasa_table never imports Biopython.
    row = {"accession": "P60615", "position": 0, "residue": "I", "sasa": 43.4347}
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-8"])
    ):
        validate_sasa_table([row])


def test_sasa_table_non_finite_sasa_raises():
    # A well-formed SASA row with `sasa` corrupted to NaN — a float that
    # passes the type check and evades the `sasa < 0` comparison — must be
    # rejected by the finite guard before the range comparisons (sasa.py).
    row = {
        "accession": "P60615",
        "position": 1,
        "residue": "I",
        "sasa": float("nan"),
    }
    with pytest.raises(
        InvariantError, match=re.escape(EXPECTED_MESSAGES["AC-9"])
    ):
        validate_sasa_table([row])


# ---- FR-12: distinctness register (static, no code under test) -----------------

def test_distinctness_register():
    # "Each mutation must trigger a specific, distinct error message"
    # (findings §1 Constraints): the nine expected substrings are pairwise
    # distinct AND mutually non-containment, so no mutation can satisfy
    # another's match= (AC-2 vs AC-4 edge case: one-letter FASTA-side
    # "unknown residue 'X' at index 0" vs three-letter SEQRES-side
    # "unknown residue 'MSE'", §2.8 message shapes).
    nine = [EXPECTED_MESSAGES[f"AC-{number}"] for number in range(1, 10)]
    assert len(set(nine)) == 9
    for i, first in enumerate(nine):
        for j, second in enumerate(nine):
            if i != j:
                assert first not in second, (i, j)


# ---- AC-9: `make ci` gate pin (FR-11, seam T) ----------------------------------

def test_make_ci_green():
    # Seam T: the gate CI runs (`make ci` = pytest tests/ + compileall lint).
    # compileall is executed directly; the pytest half of the real gate is
    # this very run, so only *collection* of the two issue-6 suites is
    # asserted here (findings §2.10 idiom — self-run excluded, no recursion).
    compile_all = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", "src", "tests"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert compile_all.returncode == 0, compile_all.stderr
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q",
         "tests/test_mutation_suite.py", "tests/test_adapters.py"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert collected.returncode == 0, collected.stdout + collected.stderr
    # testpaths = ["tests"] auto-collects the new suite — no Makefile change.
    assert "tests/test_mutation_suite.py" in collected.stdout
