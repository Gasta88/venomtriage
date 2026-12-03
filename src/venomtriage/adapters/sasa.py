"""Optional SASA adapter (issue-24): Biopython Shrake-Rupley, lazy-imported.

Stdlib-only at module scope (AGENTS.md golden rule 2). Biopython (``Bio``)
and its NumPy dependency are imported **inside** :func:`compute_sasa` via
``importlib`` only, so importing this module — and the zero-arg
availability probe in ``report.collect_adapters`` — never loads them.
The optional group is ``[project.optional-dependencies].structure``.

Chain identity and numbering come from ``select_toxin_chain`` and
``map_residues`` (DEC-h / DEC-i); raw PDB ``resSeq`` is never a position.
"""

import importlib
import math
from typing import NamedTuple

from venomtriage.errors import InvariantError
from venomtriage.invariants.composition import STANDARD_20
from venomtriage.invariants.pdb_chains import map_residues, select_toxin_chain

# Exact install-hint literal, pinned by tests/test_report.py (SASA_HINT) and
# tests/test_adapters.py (substring pin).
_MISSING_HINT = (
    "FreeSASA/Biopython not installed. "
    "Install with: pip install venomtriage[structure]"
)


class ResidueSasa(NamedTuple):
    """One mature residue's SASA (Å², rounded to 4 decimals)."""

    position: int  # 1-based mature position, from ResidueMap.numbering
    residue: str  # one-letter mature residue at that position
    sasa: float


class SasaResult(NamedTuple):
    """Per-residue SASA for the identity-selected toxin chain."""

    chain: str  # chain letter established by sequence match (DEC-h)
    residues: tuple[ResidueSasa, ...]  # ascending `position`, no duplicates
    unresolved: tuple[int, ...]  # ascending 1-based mature positions, reported not raised


# issue-25 FR-4: declared schema for the SASA table (tables/sasa.csv and the
# report.json `sasa.rows` payload). Mirrors DISULFIDE_SCHEMA's three-way check.
SASA_SCHEMA = {
    "columns": ["accession", "position", "residue", "sasa"],
    "types": {"accession": str, "position": int, "residue": str, "sasa": float},
    "ranges": {
        "accession": None,
        "position": (1, None),
        "residue": STANDARD_20,
        "sasa": (0.0, None),
    },
}


def validate_sasa_table(rows, schema=SASA_SCHEMA):
    """Validate SASA table rows against ``schema`` before any artifact write.

    Raises ``InvariantError`` on a missing required column, a wrong value
    type, or a value outside its declared range. Empty ``rows`` are valid.
    """
    for index, row in enumerate(rows):
        for column in schema["columns"]:
            if column not in row:
                raise InvariantError(
                    f"SASA table row {index} missing required column {column!r}"
                )
        for column, expected_type in schema["types"].items():
            value = row[column]
            if not isinstance(value, expected_type):
                raise InvariantError(
                    f"SASA table row {index} column {column!r} has wrong type "
                    f"{type(value).__name__}, expected {expected_type.__name__}"
                )
        for column, allowed in schema["ranges"].items():
            value = row[column]
            if isinstance(value, float) and not math.isfinite(value):
                raise InvariantError(
                    f"SASA table row {index} column {column!r} value "
                    f"{value!r} is not finite"
                )
            if allowed is None:
                continue
            if isinstance(allowed, frozenset):
                if value not in allowed:
                    raise InvariantError(
                        f"SASA table row {index} column {column!r} value "
                        f"{value!r} outside declared range"
                    )
            else:
                low, high = allowed
                if (low is not None and value < low) or (
                    high is not None and value > high
                ):
                    raise InvariantError(
                        f"SASA table row {index} column {column!r} value "
                        f"{value!r} outside range {allowed}"
                    )


def backend_provenance(*, probe_radius=1.4, n_points=100):
    """Name, installed version, and algorithm parameters of the SASA backend.

    issue-25 FR-2 / NFR-3. The lazy Biopython import runs first, so a missing
    extra raises the pinned install hint. ``version`` is read from the
    installed ``Bio`` module at call time; it falls back to ``"unknown"`` only
    if the attribute is genuinely absent.
    """
    _import_biopython()
    bio = importlib.import_module("Bio")
    return {
        "name": "biopython",
        "version": getattr(bio, "__version__", "unknown"),
        "algorithm": "ShrakeRupley",
        "probe_radius": probe_radius,
        "n_points": n_points,
    }


def _import_biopython():
    """Return ``(Bio.PDB, Bio.PDB.SASA)`` or raise the pinned install hint."""
    try:
        bio_pdb = importlib.import_module("Bio.PDB")
        bio_sasa = importlib.import_module("Bio.PDB.SASA")
    except ModuleNotFoundError as exc:
        # Covers Biopython itself and its NumPy dependency alike.
        raise ModuleNotFoundError(_MISSING_HINT) from exc
    return bio_pdb, bio_sasa


def compute_sasa(pdb_path=None, mature_seq=None, *, probe_radius=1.4, n_points=100):
    """Compute per-residue SASA for the mature toxin chain of ``pdb_path``.

    The lazy import runs first (D-1), so a missing extra raises the install
    hint even when called with no arguments. Only after that succeeds are
    missing inputs rejected with ``TypeError``.
    """
    bio_pdb, bio_sasa = _import_biopython()
    if pdb_path is None:
        raise TypeError("compute_sasa requires pdb_path (path to a PDB file)")
    if mature_seq is None:
        raise TypeError("compute_sasa requires mature_seq (the mature chain sequence)")

    # Identity and numbering first (DEC-h / DEC-i): the chain is the one whose
    # SEQRES equals the mature sequence; positions come from ResidueMap.numbering.
    chain = select_toxin_chain(pdb_path, mature_seq)
    residue_map = map_residues(pdb_path, mature_seq)
    if residue_map.chain != chain:
        raise InvariantError(
            f"chain identity mismatch: select_toxin_chain gave {chain!r} but "
            f"map_residues gave {residue_map.chain!r} for {pdb_path}"
        )

    parser = bio_pdb.PDBParser(QUIET=True)
    structure = parser.get_structure("venomtriage", str(pdb_path))
    model = structure[0]  # first model: deterministic for the NMR fixtures

    numbering = residue_map.numbering

    # No ATOM residues for the selected chain: reported, not raised (DEC-f).
    if chain not in model or next(model[chain].get_atoms(), None) is None:
        return SasaResult(
            chain,
            (),
            tuple(sorted(set(residue_map.unresolved) | set(numbering.values()))),
        )

    # Chain-scoped pass (D-2): the chain is the unit of identity. Crystallographic
    # HETATM/water atoms in the chain stay as occluders, as deposited.
    bio_sasa.ShrakeRupley(probe_radius=probe_radius, n_points=n_points).compute(
        model[chain], level="R"
    )

    by_position = {}
    for residue in model[chain].get_residues():
        # Standard residues only (mirrors map_residues' ATOM-only parse); a
        # HETATM/water resSeq must never impersonate a mature position.
        if residue.id[0] != " ":
            continue
        position = numbering.get(residue.id[1])  # lookup key only, never a position
        if position is None:
            continue
        by_position[position] = ResidueSasa(
            position=position,
            residue=mature_seq[position - 1],
            sasa=round(float(residue.sasa), 4),
        )

    # Union rule: map_residues gaps plus mapped positions absent from model 0.
    unresolved = set(residue_map.unresolved) | {
        position for position in numbering.values() if position not in by_position
    }
    residues = tuple(by_position[position] for position in sorted(by_position))
    return SasaResult(chain, residues, tuple(sorted(unresolved)))
