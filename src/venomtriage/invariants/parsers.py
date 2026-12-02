"""Stdlib-only readers over committed fixture files (issue-2 FR-1/FR-2).

Promotes the FASTA-parse idiom already committed in
``tests/test_fixtures.py`` (findings.md §2.7) to a reusable ``src/``
function so production and tests share one parser. No network access.
"""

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
    sequence = "".join(ln.strip() for ln in lines[1:] if not ln.startswith(">"))
    if not sequence:
        raise InvariantError(f"FASTA file has no sequence after the header: {path}")
    return sequence
