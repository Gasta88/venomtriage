"""Invariant layer — sequence-level data checks (issue-2).

Public API re-exports; stdlib-only, no network (findings.md §1 Constraints).
"""

from venomtriage.invariants.composition import (
    check_composition,
    composition,
    resolve_mature,
    validate_composition_table,
)
from venomtriage.invariants.parsers import parse_fasta, parse_uniprot_tsv

__all__ = [
    "parse_fasta",
    "parse_uniprot_tsv",
    "resolve_mature",
    "composition",
    "check_composition",
    "validate_composition_table",
]
