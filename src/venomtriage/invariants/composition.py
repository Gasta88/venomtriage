"""Composition invariants (issue-2 FR-3…FR-7).

Mature-boundary source is DEC-e Option A: ``signal_start`` equals the
committed ``manifest.json`` ``pdb_to_unp_offset`` (a UniProt-derived
annotation, never pipeline output), gated by the offline PDB-SEQRES
equivalence test in ``tests/test_invariants_composition.py``.
"""

from venomtriage.errors import InvariantError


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
