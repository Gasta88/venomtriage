"""Disulfide & cysteine framework invariants (issue-3).

Model (``AnnotationConfidence`` / ``CysSite`` / ``Disulfide``) and the
``validate_disulfides`` engine over hand-checkable rules. Stdlib only
(``enum.StrEnum`` + ``typing.NamedTuple``; DEC-b). Semantics are governed
by DEC-f: strict ``2·intrachain + interchain_mature_endpoints == cys_count``
for non-empty annotations, with an explicit ``allow_partial=True`` opt-in;
interchain and partial bonds are **flags, never errors**, and are never
silently normalized (no auto-pairing, no dropped bonds, no renumbering).

The mature chain is consumed from issue-2's ``resolve_mature`` (DEC-e);
this module never re-derives the precursor→mature split.
"""

from enum import StrEnum
from typing import NamedTuple

from venomtriage.errors import InvariantError


class AnnotationConfidence(StrEnum):
    """How completely the annotation covers the mature cysteine framework.

    Exactly the three light-spec literals (AC-5): ``annotated``,
    ``partial``, ``absent``. ``StrEnum`` so members compare equal to their
    value and serialize without ``.value`` (Python ≥ 3.11).
    """

    ANNOTATED = "annotated"  # every mature Cys paired by exactly one intrachain bond
    PARTIAL = "partial"      # interchain bond present and/or unpaired mature Cys
    ABSENT = "absent"        # annotation contains no bond covering the chain


# Sentinel chain id meaning "the mature chain under validation".
MATURE_CHAIN = ""


class CysSite(NamedTuple):
    """One endpoint of a disulfide bond.

    ``chain`` is ``MATURE_CHAIN`` (``""``) for the mature chain under
    validation, or a PDB chain letter (e.g. ``"B"``) for a partner outside
    it. ``position`` is 1-based within that chain.
    """

    chain: str
    position: int


class Disulfide(NamedTuple):
    """A disulfide bond between two cysteine sites."""

    left: CysSite
    right: CysSite


class DisulfideReport(NamedTuple):
    """Observable outcome of ``validate_disulfides`` (never a repair)."""

    confidence: AnnotationConfidence
    cys_count: int
    cys_positions: tuple  # 1-based, ascending
    intrachain_bonds: tuple  # both endpoints in the mature chain
    interchain_bonds: tuple  # AC-3 flags — never an error
    unpaired_cys: tuple  # AC-4 flags — never repaired
    other_chain_bonds: tuple  # bonds wholly outside the mature chain


def intrachain(i, j):
    """Bond with both endpoints in the mature chain (1-based positions)."""
    return Disulfide(CysSite(MATURE_CHAIN, i), CysSite(MATURE_CHAIN, j))


def interchain(i, partner_chain, j):
    """Bond from mature position ``i`` to ``j`` of another chain."""
    return Disulfide(CysSite(MATURE_CHAIN, i), CysSite(partner_chain, j))


def cysteine_framework(mature):
    """1-based positions of every ``C`` in ``mature``, ascending (FR-1)."""
    return tuple(
        index
        for index, residue in enumerate(mature, start=1)
        if residue == "C"
    )


def _coerce_bond(bond):
    """Normalize an accepted annotation shape to a ``Disulfide``.

    Accepted shapes (API contract): ``Disulfide``, an ``(i, j)`` int pair
    (intrachain shorthand), or ``((chain, i), (chain, j))``.
    """
    if isinstance(bond, Disulfide):
        return bond
    try:
        left, right = bond
    except (TypeError, ValueError):
        raise InvariantError(
            f"malformed disulfide annotation {bond!r}: expected a 2-item "
            f"bond (Disulfide, (i, j), or ((chain, i), (chain, j)))"
        ) from None
    if isinstance(left, int) and isinstance(right, int):
        return intrachain(left, right)
    for site in (left, right):
        if not (isinstance(site, (tuple, list)) and len(site) == 2):
            raise InvariantError(
                f"malformed disulfide annotation {bond!r}: expected a "
                f"2-item bond (Disulfide, (i, j), or ((chain, i), (chain, j)))"
            )
        if not isinstance(site[0], str) or not (
            isinstance(site[1], int) and not isinstance(site[1], bool)
        ):
            raise InvariantError(
                f"malformed disulfide annotation {bond!r}: expected each "
                f"site to be a (chain: str, position: int) pair"
            )
    return Disulfide(CysSite(*left), CysSite(*right))


def _check_endpoint(mature, site):
    """Decision table rows 1–2 (AC-1/FR-2): a mature-chain endpoint must
    be in range and must be a Cys, or ``InvariantError`` naming it."""
    position = site.position
    if position < 1 or position > len(mature):
        raise InvariantError(
            f"disulfide position {position} out of range 1..{len(mature)} "
            f"(cannot be a Cys)"
        )
    residue = mature[position - 1]
    if residue != "C":
        raise InvariantError(
            f"disulfide position {position} is {residue!r}, not Cys"
        )


def _bond_sort_key(bond):
    """Deterministic order for report tuples (NFR: no iteration-order
    dependence — bond lists are sorted before comparison)."""
    return (bond.left.chain, bond.left.position, bond.right.chain,
            bond.right.position)


def validate_disulfides(mature, annotated_disulfides, *, allow_partial=False):
    """Validate annotated disulfides against the mature cysteine framework.

    Returns a :class:`DisulfideReport`; raises ``InvariantError`` on any
    breach of the normative decision table (issue-3 spec, API Contracts).
    """
    cys_positions = cysteine_framework(mature)
    bonds = [_coerce_bond(bond) for bond in annotated_disulfides]

    # AC-1 (FR-2): every mature-chain endpoint must be an in-range Cys.
    for bond in bonds:
        for site in (bond.left, bond.right):
            if site.chain == MATURE_CHAIN:
                _check_endpoint(mature, site)

    # Structural classification by endpoint chains, sorted for determinism.
    intrachain_bonds = tuple(
        sorted(
            (
                bond for bond in bonds
                if bond.left.chain == MATURE_CHAIN
                and bond.right.chain == MATURE_CHAIN
            ),
            key=_bond_sort_key,
        )
    )
    interchain_bonds = tuple(
        sorted(
            (
                bond for bond in bonds
                if (bond.left.chain == MATURE_CHAIN)
                != (bond.right.chain == MATURE_CHAIN)
            ),
            key=_bond_sort_key,
        )
    )
    other_chain_bonds = tuple(
        sorted(
            (
                bond for bond in bonds
                if bond.left.chain != MATURE_CHAIN
                and bond.right.chain != MATURE_CHAIN
            ),
            key=_bond_sort_key,
        )
    )

    # FR-7 / DEC-f: an annotation with **no** bond covering the mature chain
    # (empty, or other-chain bonds only) is missing data, not a contradiction
    # — short-circuit to ABSENT and never raise.
    if not intrachain_bonds and not interchain_bonds:
        return DisulfideReport(
            confidence=AnnotationConfidence.ABSENT,
            cys_count=len(cys_positions),
            cys_positions=cys_positions,
            intrachain_bonds=intrachain_bonds,
            interchain_bonds=interchain_bonds,
            unpaired_cys=cys_positions,
            other_chain_bonds=other_chain_bonds,
        )

    # FR-3 (decision table row 4): a bond joins two distinct cysteines.
    for bond in intrachain_bonds:
        if bond.left.position == bond.right.position:
            raise InvariantError(
                f"self-bond: disulfide joins mature position "
                f"{bond.left.position} to itself"
            )

    # FR-4 (AC-2, DEC-f): 2·intrachain + interchain_mature_endpoints must
    # equal the Cys count. An over-count is arithmetically impossible for a
    # clean matching and raises unconditionally (allow_partial cannot waive
    # it); a double-used cysteine raises as data corruption (FR-3).
    consumed = 2 * len(intrachain_bonds) + len(interchain_bonds)
    if consumed > len(cys_positions):
        raise InvariantError(
            f"disulfide endpoints {consumed} exceed {len(cys_positions)} "
            f"mature Cys (over-count)"
        )
    used_positions = [
        site.position
        for bond in intrachain_bonds
        for site in (bond.left, bond.right)
    ] + [
        (
            bond.left.position
            if bond.left.chain == MATURE_CHAIN
            else bond.right.position
        )
        for bond in interchain_bonds
    ]
    for position in sorted(set(used_positions)):
        if used_positions.count(position) > 1:
            raise InvariantError(
                f"cysteine at mature position {position} used in more than "
                f"one disulfide (annotation is not a matching)"
            )

    # AC-4: every uncovered mature Cys is enumerated — never auto-paired,
    # never dropped, never renumbered.
    unpaired_cys = tuple(
        position for position in cys_positions if position not in used_positions
    )
    if consumed < len(cys_positions) and not allow_partial:
        # Under-count: strict by default (AC-2 literal); with the explicit
        # opt-in it becomes a flag instead (DEC-f).
        raise InvariantError(
            f"disulfide count 2·{len(intrachain_bonds)} + "
            f"{len(interchain_bonds)} interchain endpoint(s) = "
            f"{consumed} != {len(cys_positions)} mature Cys (under-count; "
            f"pass allow_partial=True to flag instead of raising)"
        )

    # FR-7: confidence — partial when an interchain bond is present and/or
    # a mature Cys is unpaired; annotated when every Cys is paired by
    # exactly one intrachain bond (the absent case short-circuited above).
    confidence = AnnotationConfidence.PARTIAL if (
        interchain_bonds or unpaired_cys
    ) else AnnotationConfidence.ANNOTATED

    return DisulfideReport(
        confidence=confidence,
        cys_count=len(cys_positions),
        cys_positions=cys_positions,
        intrachain_bonds=intrachain_bonds,
        interchain_bonds=interchain_bonds,
        unpaired_cys=unpaired_cys,
        other_chain_bonds=other_chain_bonds,
    )


# Data contract (FR-11): the disulfide table's required columns, per-column
# types, and declared value ranges — the same *_SCHEMA dict idiom committed
# as COMPOSITION_SCHEMA (issue-2 precedent). `start`/`end` are 1-based
# positions; `kind` is restricted to the two bond classes the model admits.
DISULFIDE_SCHEMA = {
    "columns": ["accession", "chain", "start", "end", "kind"],
    "types": {"accession": str, "chain": str, "start": int, "end": int,
              "kind": str},
    "ranges": {"accession": None, "chain": None,
               "start": (1, None), "end": (1, None),
               "kind": frozenset({"intrachain", "interchain"})},
}


def validate_disulfide_table(rows, schema=DISULFIDE_SCHEMA):
    """Validate disulfide table rows against ``schema``.

    Raises ``InvariantError`` when a required column is missing, a value
    has the wrong type, or a value falls outside its declared range — the
    same three-way check shape as ``validate_composition_table`` (C-8).
    A ``None`` range means "no declared bound" (identity columns).
    """
    for index, row in enumerate(rows):
        for column in schema["columns"]:
            if column not in row:
                raise InvariantError(
                    f"disulfide table row {index} missing required "
                    f"column {column!r}"
                )
        for column, expected_type in schema["types"].items():
            value = row[column]
            if not isinstance(value, expected_type):
                raise InvariantError(
                    f"disulfide table row {index} column {column!r} has "
                    f"wrong type {type(value).__name__}, expected "
                    f"{expected_type.__name__}"
                )
        for column, allowed in schema["ranges"].items():
            value = row[column]
            if allowed is None:
                continue
            if isinstance(allowed, frozenset):
                if value not in allowed:
                    raise InvariantError(
                        f"disulfide table row {index} column {column!r} "
                        f"value {value!r} outside declared range "
                        f"(intrachain/interchain)"
                    )
            else:
                low, high = allowed
                if (low is not None and value < low) or (
                    high is not None and value > high
                ):
                    raise InvariantError(
                        f"disulfide table row {index} column {column!r} "
                        f"value {value!r} outside range {allowed}"
                    )
