"""Invariant layer — sequence-level data checks (issue-2).

Public API re-exports; stdlib-only, no network (findings.md §1 Constraints).
"""

from venomtriage.invariants.parsers import parse_fasta, parse_uniprot_tsv

__all__ = ["parse_fasta", "parse_uniprot_tsv"]
