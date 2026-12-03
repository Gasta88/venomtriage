"""Stdlib-only readers over committed fixture files (issue-2 FR-1/FR-2).

Promotes the FASTA-parse idiom already committed in
``tests/test_fixtures.py`` (findings.md §2.7) to a reusable ``src/``
function so production and tests share one parser. No network access.
"""

import csv
from pathlib import Path

from venomtriage.errors import InvariantError


def parse_fasta(path):
    """Return the concatenated one-letter sequence from a FASTA file.

    Drops the ``>`` header line, strips whitespace, and joins the sequence
    lines. Raises ``InvariantError`` when the first non-blank line is not a
    ``>`` header or when no sequence remains after the header.
    """
    text = Path(path).read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines or not lines[0].startswith(">"):
        raise InvariantError(f"FASTA file lacks a '>' header line: {path}")
    if sum(ln.startswith(">") for ln in lines) != 1:
        raise InvariantError(f"FASTA file has multiple records: {path}")
    sequence = "".join(ln.strip() for ln in lines[1:] if not ln.startswith(">"))
    if not sequence:
        raise InvariantError(f"FASTA file has no sequence after the header: {path}")
    return sequence


def parse_uniprot_tsv(path):
    """Return the data rows of a UniProt-style TSV as a list of dicts.

    Row 0 is the header and supplies the dict keys (DEC-a: ``accession``,
    ``protein_name``, ``organism``, ``fasta_path``, ``pdb_path``). Raises
    ``InvariantError`` when a data row's field count differs from the header
    column count (FR-2).
    """
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.reader(handle, delimiter="\t") if row]
    if not rows:
        raise InvariantError(f"TSV file is empty (no header): {path}")
    header = rows[0]
    records = []
    for row in rows[1:]:
        if len(row) != len(header):
            raise InvariantError(
                f"TSV row field count {len(row)} != header column count "
                f"{len(header)}: {row}"
            )
        records.append(dict(zip(header, row)))
    return records
