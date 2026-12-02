"""Seam-A/B contract tests for the invariant parsers (issue-2 S1/S2).

Offline-only by constraint: these tests read committed fixtures and never
touch the network. Expected values come from independent sources — the
verbatim FASTA sequences and char counts in specs/issue-2-findings.md §2.4
and the DEC-a panel header in §2.5 — never recomputed by the code under test.
"""

from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.parsers import parse_fasta, parse_uniprot_tsv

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


def test_parse_fasta_multi_record_raises(tmp_path):
    # Multi-record FASTA must be rejected, not silently concatenated.
    multi = tmp_path / "multi.fasta"
    multi.write_text(">sp|FIRST|one\nACDEFG\n>sp|SECOND|two\nHIJKLM\n", encoding="utf-8")
    with pytest.raises(InvariantError, match="multiple records"):
        parse_fasta(multi)


# DEC-a panel.tsv header (findings.md §2.5) — column order is contractual.
PANEL_COLUMNS = ["accession", "protein_name", "organism", "fasta_path", "pdb_path"]
# AC-4 accession literals (findings.md §2.5).
PANEL_ACCESSIONS = {"P60615", "P01391", "P01398", "P45639"}


def test_parse_uniprot_tsv_returns_four_rows():
    rows = parse_uniprot_tsv(FIXTURES / "panel.tsv")
    assert len(rows) == 4
    assert {r["accession"] for r in rows} == PANEL_ACCESSIONS
    for row in rows:
        assert list(row) == PANEL_COLUMNS


def test_parse_uniprot_tsv_field_count_mismatch_raises(tmp_path):
    header = "\t".join(PANEL_COLUMNS)
    bad = tmp_path / "short.tsv"
    bad.write_text(f"{header}\nP1\tname\torg\n", encoding="utf-8")
    with pytest.raises(InvariantError, match="field"):
        parse_uniprot_tsv(bad)


def test_parse_fasta_empty_sequence_raises(tmp_path):
    # API contract: no sequence lines after the header -> InvariantError.
    empty = tmp_path / "header_only.fasta"
    empty.write_text(">sp|FAKE|Header only\n", encoding="utf-8")
    with pytest.raises(InvariantError, match="no sequence"):
        parse_fasta(empty)


def test_parse_uniprot_tsv_empty_file_raises(tmp_path):
    empty = tmp_path / "empty.tsv"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(InvariantError, match="empty"):
        parse_uniprot_tsv(empty)
