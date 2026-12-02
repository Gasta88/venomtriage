"""Composition invariants (issue-2 FR-3…FR-7).

Mature-boundary source is DEC-e Option A: ``signal_start`` equals the
committed ``manifest.json`` ``pdb_to_unp_offset`` (a UniProt-derived
annotation, never pipeline output), gated by the offline PDB-SEQRES
equivalence test in ``tests/test_invariants_composition.py``.
"""

from collections import Counter

from venomtriage.errors import InvariantError

# The 20 canonical one-letter amino-acid codes — the whitelist for
# composition (Risk R-4: anything else, incl. X/U/B/Z/J and lowercase,
# is an unknown residue and breaches the invariant).
STANDARD_20 = frozenset("ACDEFGHIKLMNPQRSTVWY")


def resolve_mature(precursor, signal_start):
    """Return the mature chain ``precursor[signal_start:]``.

    ``signal_start`` is the 0-indexed split position supplied by the caller
    from a UniProt annotation (DEC-e: ``manifest.pdb_to_unp_offset``).
    Raises ``InvariantError`` for a negative or out-of-range split position,
    which would yield an empty/invalid mature chain.
    """
    if signal_start < 0 or signal_start >= len(precursor):
        raise InvariantError(
            f"invalid signal_start {signal_start} for precursor length "
            f"{len(precursor)} (mature chain would be empty)"
        )
    return precursor[signal_start:]


def composition(sequence):
    """Return ``{residue: count}`` over the 20 standard one-letter codes.

    By construction ``sum(result.values()) == len(sequence)``. Raises
    ``InvariantError`` on any non-standard residue (FR-6, AC-5).
    """
    for index, residue in enumerate(sequence):
        if residue not in STANDARD_20:
            raise InvariantError(
                f"unknown residue {residue!r} at index {index}"
            )
    return dict(Counter(sequence))


def check_composition(counts, mature_length):
    """Raise ``InvariantError`` unless ``sum(counts.values())`` equals the
    mature length (FR-5, AC-4) — the no-silently-dropped/double-counted
    residue guard.
    """
    total = sum(counts.values())
    if total != mature_length:
        raise InvariantError(
            f"composition sum {total} != mature length {mature_length}"
        )


# Data contract (issue-2 spec, AC-6): the composition table's required
# columns, per-column types, and declared value ranges. `residue` ranges
# over the STANDARD_20 whitelist; `count` is a (min, max) interval with
# None meaning unbounded on that side.
COMPOSITION_SCHEMA = {
    "columns": ["residue", "count"],
    "types": {"residue": str, "count": int},
    "ranges": {"residue": STANDARD_20, "count": (0, None)},
}


def validate_composition_table(rows, schema=COMPOSITION_SCHEMA):
    """Validate composition rows against ``schema``.

    Raises ``InvariantError`` when a required column is missing, a value
    has the wrong type, or a value falls outside its declared range
    (Constraint: "required columns, types, declared value ranges").
    """
    for index, row in enumerate(rows):
        for column in schema["columns"]:
            if column not in row:
                raise InvariantError(
                    f"composition table row {index} missing required "
                    f"column {column!r}"
                )
        for column, expected_type in schema["types"].items():
            value = row[column]
            if not isinstance(value, expected_type):
                raise InvariantError(
                    f"composition table row {index} column {column!r} has "
                    f"wrong type {type(value).__name__}, expected "
                    f"{expected_type.__name__}"
                )
        for column, allowed in schema["ranges"].items():
            value = row[column]
            if isinstance(allowed, frozenset):
                if value not in allowed:
                    raise InvariantError(
                        f"composition table row {index} column {column!r} "
                        f"value {value!r} outside declared range (20 "
                        f"standard residues)"
                    )
            else:
                low, high = allowed
                if (low is not None and value < low) or (
                    high is not None and value > high
                ):
                    raise InvariantError(
                        f"composition table row {index} column {column!r} "
                        f"value {value!r} outside range {allowed}"
                    )
