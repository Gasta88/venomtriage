"""Seam-A/B contract tests for the invariant parsers (issue-2 S1/S2).

Offline-only by constraint: these tests read committed fixtures and never
touch the network. Expected values come from independent sources — the
verbatim FASTA sequences and char counts in specs/issue-2-findings.md §2.4
and the DEC-a panel header in §2.5 — never recomputed by the code under test.
"""

from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.parsers import parse_fasta

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"

# findings.md §2.4 verbatim sequence for P45639 (Chlorotoxin), 36 chars.
P45639_SEQUENCE = "MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR"


def test_parse_fasta_returns_sequence():
    seq = parse_fasta(FIXTURES / "fasta" / "P45639.fasta")
    assert seq == P45639_SEQUENCE
    assert len(seq) == 36


def test_parse_fasta_drops_header_and_joins_lines():
    # findings.md §2.4: P60615 header + 60 + 35 = 95 sequence characters.
    seq = parse_fasta(FIXTURES / "fasta" / "P60615.fasta")
    assert len(seq) == 95
    assert ">" not in seq
    assert "\n" not in seq
    assert not any(ch.isspace() for ch in seq)


def test_parse_fasta_missing_header_raises(tmp_path):
    bad = tmp_path / "no_header.fasta"
    bad.write_text("ACDEFGHIK\n", encoding="utf-8")
    with pytest.raises(InvariantError, match="header"):
        parse_fasta(bad)
