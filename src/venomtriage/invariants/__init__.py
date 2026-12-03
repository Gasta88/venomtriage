"""Invariant layer — sequence-level data checks (issues 2–3).

Public API re-exports; stdlib-only, no network (findings.md §1 Constraints).
"""

from venomtriage.invariants.composition import (
    check_composition,
    composition,
    resolve_mature,
    validate_composition_table,
)
from venomtriage.invariants.disulfides import (
    DISULFIDE_SCHEMA,
    AnnotationConfidence,
    CysSite,
    Disulfide,
    cysteine_framework,
    interchain,
    intrachain,
    validate_disulfide_table,
    validate_disulfides,
)
from venomtriage.invariants.parsers import parse_fasta, parse_uniprot_tsv
from venomtriage.invariants.pdb_records import (
    parse_pdb_ssbonds,
    pdb_chain_for_accession,
)

__all__ = [
    "parse_fasta",
    "parse_uniprot_tsv",
    "resolve_mature",
    "composition",
    "check_composition",
    "validate_composition_table",
    "AnnotationConfidence",
    "CysSite",
    "Disulfide",
    "intrachain",
    "interchain",
    "cysteine_framework",
    "validate_disulfides",
    "pdb_chain_for_accession",
    "parse_pdb_ssbonds",
    "DISULFIDE_SCHEMA",
    "validate_disulfide_table",
]
