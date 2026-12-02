"""Seams H/I/L — disulfide engine, model surface + table schema (issue-3).

Offline; expected values are independent literals from
specs/issue-3-findings.md §2.4 (verbatim FASTA sequences + hand-measured
cysteine positions/counts), §2.5 (verbatim SSBOND records for the P45639
table rows) and the normative raise-vs-flag decision table in
specs/issue-3-spec.md (hand-derived worked examples) — never recomputed
by the code under test. Semantics: DEC-f (strict Cys/2 with explicit
allow_partial opt-in; interchain/partial are flags, never errors).
"""

import json
from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.composition import resolve_mature
from venomtriage.invariants.disulfides import (
    DISULFIDE_SCHEMA,
    MATURE_CHAIN,
    AnnotationConfidence,
    CysSite,
    Disulfide,
    cysteine_framework,
    interchain,
    intrachain,
    validate_disulfide_table,
    validate_disulfides,
)
from venomtriage.invariants.parsers import parse_fasta

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
MANIFEST = FIXTURES / "manifest.json"

# findings.md §2.4: mature Cys counts, hand-measured from the verbatim
# FASTA bytes (cross-corroborated by §2.6 ATOM `SG CYS` sets).
MATURE_CYS_COUNTS = {"P60615": 10, "P01391": 10, "P01398": 10, "P45639": 8}


def _offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _mature(acc):
    """Mature chain per DEC-e (consumed, not re-derived): manifest offset."""
    return resolve_mature(
        parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"), _offsets()[acc]
    )


# ---- seam I: model surface ----------------------------------------------------

def test_cysteine_framework_chlorotoxin_positions():
    # findings.md §2.4 verbatim literal (P45639 mature == full FASTA).
    assert cysteine_framework("MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR") == (
        2, 5, 16, 19, 20, 28, 33, 35,
    )


@pytest.mark.parametrize("acc", sorted(MATURE_CYS_COUNTS))
def test_cysteine_framework_counts_all_four_mature_sequences(acc):
    assert len(cysteine_framework(_mature(acc))) == MATURE_CYS_COUNTS[acc]


def test_bond_model_shape():
    # API contract: intrachain/interchain build Disulfides of CysSites;
    # MATURE_CHAIN is the "" sentinel; interchain keeps the partner chain.
    bond = intrachain(3, 20)
    assert bond == Disulfide(CysSite("", 3), CysSite("", 20))
    assert MATURE_CHAIN == ""
    cross = interchain(3, "B", 7)
    assert cross == Disulfide(CysSite(MATURE_CHAIN, 3), CysSite("B", 7))


# ---- seam H: position-is-Cys invariant (AC-1, decision table rows 1–2) --------

def test_non_cys_position_raises():
    with pytest.raises(InvariantError, match="not Cys"):
        validate_disulfides("CAC", [intrachain(1, 2)])


def test_lowercase_cys_position_raises():
    # STANDARD_20 is uppercase-only (issue-2 R-4 precedent): 'c' is not Cys.
    with pytest.raises(InvariantError, match="not Cys"):
        validate_disulfides("cc", [intrachain(1, 2)])


def test_out_of_range_position_raises():
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [intrachain(1, 9)])
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [intrachain(0, 2)])


def test_valid_intrachain_pair_does_not_raise():
    report = validate_disulfides("CC", [intrachain(1, 2)])
    assert report.cys_count == 2
    assert report.cys_positions == (1, 2)
    assert len(report.intrachain_bonds) == 1
    assert report.interchain_bonds == ()
    assert report.other_chain_bonds == ()


def test_invariant_error_is_not_plain_valueerror():
    # FR-10: the issue-2 FR-8 contract reused — breaches are distinguishable.
    with pytest.raises(InvariantError) as excinfo:
        validate_disulfides("CAC", [intrachain(1, 2)])
    assert not isinstance(excinfo.value, ValueError)
    assert not isinstance(excinfo.value, AssertionError)


# ---- seam H: matching + count invariant (AC-2, DEC-f strict equality) ---------

def test_self_bond_raises():
    # Decision table row 4 / FR-3: a bond joins two distinct cysteines.
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [intrachain(1, 1)])


def test_double_used_cys_raises():
    # AC-2 matching: Cys 2 appears in two bonds (worked example).
    with pytest.raises(InvariantError):
        validate_disulfides("CCCC", [intrachain(1, 2), intrachain(2, 3)])


def test_odd_framework_raises():
    # Worked example: 2·1 = 2 != 3 (AC-2, odd framework).
    with pytest.raises(InvariantError, match="Cys"):
        validate_disulfides("CCC", [intrachain(1, 2)])


def test_over_count_raises_even_with_allow_partial():
    # DEC-f: over-count raises unconditionally — allow_partial cannot waive it.
    with pytest.raises(InvariantError):
        validate_disulfides(
            "CC", [intrachain(1, 2), intrachain(1, 2)], allow_partial=True
        )


def test_under_count_raises_in_strict_mode():
    # AC-2 literal: 2 != 4 without opt-in (DEC-f).
    with pytest.raises(InvariantError):
        validate_disulfides("CCCC", [intrachain(1, 2)])


def test_allow_partial_enumerates_without_normalizing():
    # AC-4: the shortfall becomes an enumerated flag — the bond is neither
    # dropped nor auto-paired (nothing is silently normalized).
    report = validate_disulfides("CCCC", [intrachain(1, 2)], allow_partial=True)
    assert report.unpaired_cys == (3, 4)
    assert len(report.intrachain_bonds) == 1
    assert report.confidence == "partial"


# ---- seam H: interchain flag + confidence derivation (AC-3/AC-5, DEC-f) -------

def test_interchain_flagged_not_error():
    # AC-3: interchain bonds are flags, never errors; AC-5: they force
    # partial. Also the shape AC-6 asserts, proven offline (DEC-f).
    report = validate_disulfides(
        "CCC", [intrachain(1, 2), interchain(3, "B", 7)]
    )
    assert len(report.interchain_bonds) == 1
    assert report.confidence == "partial"


def test_interchain_closes_the_count_arithmetic():
    # FR-4: 2·1 + 1 == 3 == cys_count — passes in STRICT mode.
    validate_disulfides("CCC", [intrachain(1, 2), interchain(3, "B", 7)])


def test_other_chain_bonds_excluded():
    # DEC-f: nothing covers the mature chain -> absent, never an error.
    report = validate_disulfides(
        "CC", [Disulfide(CysSite("B", 1), CysSite("C", 2))]
    )
    assert len(report.other_chain_bonds) == 1
    assert report.confidence == "absent"
    assert report.unpaired_cys == (1, 2)


def test_int_pair_shorthand_accepted():
    # Bond-shape contract: an (i, j) int pair == intrachain(i, j).
    assert validate_disulfides("CC", [(1, 2)]).confidence == "annotated"


def test_malformed_bond_shape_raises_invariant_error():
    # Bond-shape contract: a malformed annotated_disulfides element must
    # raise InvariantError naming the bad value, not a bare ValueError/TypeError.
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [(1, 2, 3)])
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [((1,), (2,))])
    with pytest.raises(InvariantError):
        validate_disulfides("CC", [42])


def test_non_str_chain_or_non_int_position_raises_invariant_error():
    # Site-shape contract: each site must be (str chain, int position).
    # A string or float position must raise InvariantError naming the bond,
    # not a bare TypeError.
    with pytest.raises(InvariantError, match="disulfide annotation"):
        validate_disulfides("CC", [(("", "1"), ("", 2))])
    with pytest.raises(InvariantError, match="disulfide annotation"):
        validate_disulfides("CC", [(("", 1.0), ("", 2))])


def test_site_tuple_shape_accepted():
    # Bond-shape contract: ((chain, i), (chain, j)) is accepted verbatim.
    # FR-7: an other-chain-only bond is excluded from the arithmetic and
    # does NOT downgrade confidence — every mature Cys is still paired.
    report = validate_disulfides(
        "CC", [(("", 1), ("", 2)), (("B", 3), ("B", 4))]
    )
    assert report.confidence == "annotated"
    assert len(report.intrachain_bonds) == 1
    assert len(report.other_chain_bonds) == 1


def test_confidence_enum_exact_members_and_values():
    # AC-5: exactly the three light-spec literals (findings.md §1 verbatim).
    assert {member.value for member in AnnotationConfidence} == {
        "annotated", "partial", "absent",
    }
    assert AnnotationConfidence.PARTIAL == "partial"
    assert AnnotationConfidence.ANNOTATED == "annotated"
    assert AnnotationConfidence.ABSENT == "absent"


# ---- seam H: edge cases (decision-table boundaries) ----------------------------

def test_empty_mature_chain():
    # DEC-f empty short-circuit; issue-2 empty-sequence precedent.
    report = validate_disulfides("", [])
    assert report.cys_count == 0
    assert report.confidence == "absent"


def test_empty_annotation_is_absent_not_error():
    # Worked example: validate_disulfides("CCCC", []) -> ABSENT, no raise.
    report = validate_disulfides("CCCC", [])
    assert report.confidence == "absent"
    assert report.unpaired_cys == (1, 2, 3, 4)


def test_all_cys_chain_fully_paired():
    # Decision table last row.
    report = validate_disulfides("CCCC", [intrachain(1, 2), intrachain(3, 4)])
    assert report.confidence == "annotated"
    assert report.unpaired_cys == ()


def test_odd_framework_with_two_interchain_bonds():
    # Hand-derived (DEC-f boundary): 2·1 + 2 = 4 != 5 -> strict raises.
    bonds = [intrachain(1, 2), interchain(3, "B", 1), interchain(5, "B", 2)]
    with pytest.raises(InvariantError):
        validate_disulfides("CCCCC", bonds)
    report = validate_disulfides("CCCCC", bonds, allow_partial=True)
    assert report.unpaired_cys == (4,)
    assert report.confidence == "partial"


def test_interchain_only_annotation():
    # FR-4/FR-5: a chain with a single exported cysteine — 2·0 + 1 == 1.
    report = validate_disulfides("C", [interchain(1, "B", 9)])
    assert report.confidence == "partial"
    assert len(report.interchain_bonds) == 1


def test_interchain_endpoint_order_independent():
    # A bond may be recorded partner-first (parse_pdb_ssbonds preserves the
    # SSBOND field order): exactly one mature endpoint classifies interchain
    # regardless of left/right orientation, and the mature position still
    # consumes a Cys in the FR-4 arithmetic.
    report = validate_disulfides(
        "C", [Disulfide(CysSite("B", 9), CysSite(MATURE_CHAIN, 1))]
    )
    assert len(report.interchain_bonds) == 1
    assert report.confidence == "partial"
    assert report.unpaired_cys == ()


def test_bond_order_and_input_order_independent():
    # Determinism NFR: no iteration-order dependence — sorted tuple outputs.
    forward = validate_disulfides(
        "CCCCCC", [intrachain(1, 2), intrachain(3, 4), intrachain(5, 6)]
    )
    shuffled = validate_disulfides(
        "CCCCCC", [intrachain(5, 6), intrachain(3, 4), intrachain(1, 2)]
    )
    assert forward == shuffled


# ---- seam H: E2E partial roundtrip (AC-6's shape, fixture-independent) --------

def test_partial_fixture_scenario_roundtrip():
    # Synthetic construct mirroring the light spec's α-cobratoxin claim: the
    # last cysteine is bonded to a partner chain. Validates cleanly, raises
    # nothing, reports partial with the interchain bond enumerated (DEC-f
    # worked example — independent of the 1CTX fixture dispute).
    # Cys at 1-based positions 1, 2, 9, 11, 14 (hand-built literal).
    mature = "CC" + "AAAAAA" + "C" + "A" + "C" + "AA" + "C"
    bonds = [
        intrachain(1, 2),
        intrachain(9, 11),
        interchain(14, "B", 7),
    ]
    report = validate_disulfides(mature, bonds)
    assert report.cys_count == 5
    assert report.confidence == "partial"
    assert report.interchain_bonds == (Disulfide(CysSite("", 14), CysSite("B", 7)),)
    assert report.unpaired_cys == ()


# ---- seam L: disulfide table schema (FR-11, issue-2 table idiom reused) -------

def _wellformed_rows():
    # P45639's four bonds verbatim from findings.md §2.5 + one interchain
    # row exercising the second declared `kind` literal.
    return [
        {"accession": "P45639", "chain": "A", "start": 2, "end": 19,
         "kind": "intrachain"},
        {"accession": "P45639", "chain": "A", "start": 5, "end": 28,
         "kind": "intrachain"},
        {"accession": "P45639", "chain": "A", "start": 16, "end": 33,
         "kind": "intrachain"},
        {"accession": "P45639", "chain": "A", "start": 20, "end": 35,
         "kind": "intrachain"},
        {"accession": "P01391", "chain": "B", "start": 14, "end": 7,
         "kind": "interchain"},
    ]


def test_validate_disulfide_table_passes():
    validate_disulfide_table(_wellformed_rows())  # no raise
    assert DISULFIDE_SCHEMA["columns"] == [
        "accession", "chain", "start", "end", "kind",
    ]


def test_validate_disulfide_table_missing_column_raises():
    row = _wellformed_rows()[0]
    del row["kind"]
    with pytest.raises(InvariantError, match="column"):
        validate_disulfide_table([row])


def test_validate_disulfide_table_wrong_type_raises():
    rows = _wellformed_rows()
    rows[0]["start"] = "3"  # str, not int
    with pytest.raises(InvariantError, match="type"):
        validate_disulfide_table(rows)


def test_validate_disulfide_table_out_of_range_raises():
    rows = _wellformed_rows()
    rows[0]["start"] = 0  # declared range (1, None)
    with pytest.raises(InvariantError, match="range"):
        validate_disulfide_table(rows)
    rows = _wellformed_rows()
    rows[0]["kind"] = "unknown"  # not one of the two literals
    with pytest.raises(InvariantError, match="range"):
        validate_disulfide_table(rows)

