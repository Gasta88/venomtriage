"""Seam S — `venomtriage.pipeline.validate_panel` contract (issue-5 S1–S3).

In-process orchestration seam below the CLI process seam (R): panel-wide
runs of the three invariant families with collect-all error semantics
(D-1), the empty-panel rule (D-2) and the NOTE-vs-error split (FR-8,
DEC-i). Expected values are independent literals from
specs/issue-5-findings.md §2.10 (the three green panel suites'
assertions) and this spec's stated error shapes — never recomputed by
the code under test. Synthetic breach data is test-local (`tmp_path`);
committed fixtures are read-only and never modified (DEC-a).
"""

import re
from pathlib import Path

import pytest

from venomtriage.pipeline import ValidationResult, validate_panel

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PANEL = FIXTURES / "panel.tsv"

PANEL_HEADER = "accession\tprotein_name\torganism\tfasta_path\tpdb_path"


def _write_panel(tmp_path, rows):
    """Test-local panel TSV (DEC-a header; rows are tab-joined strings)."""
    panel = tmp_path / "panel.tsv"
    panel.write_text(
        "\n".join([PANEL_HEADER, *rows]) + "\n", encoding="utf-8"
    )
    return panel


def _mature_of(acc):
    """P01391 mature chain read test-local (offset 0 — already mature)."""
    lines = (FIXTURES / "fasta" / f"{acc}.fasta").read_text(
        encoding="utf-8"
    ).splitlines()
    return "".join(ln.strip() for ln in lines if not ln.startswith(">"))


# ---- committed panel: all rows pass the composition family -------------------

def test_committed_panel_passes_with_no_errors():
    # C-6 (independent literals from tests/test_invariants_panel.py):
    # 4 accessions × families actually run, zero errors on committed data.
    result = validate_panel(PANEL, REPO_ROOT)
    assert isinstance(result, ValidationResult)
    assert result.errors == []
    # S1 scope: composition family only (4 rows × 1 family). S2/S3 extend
    # this to ×2 and ×3 families.
    assert result.checked == 4
    assert result.notes == []


# ---- composition breach: exactly one error naming accession + family ---------

def test_unknown_residue_row_yields_one_composition_error(tmp_path):
    # findings.md §2.12 raise contract: composition() reports
    # "unknown residue 'X' at index N". Replace a NON-Cys residue so the
    # mature chain stays otherwise intact; the error must name the
    # accession and the family (FR-4).
    mature = _mature_of("P01391")
    index = next(i for i, r in enumerate(mature) if r != "C")
    broken = mature[:index] + "X" + mature[index + 1:]
    fasta = tmp_path / "P01391.fasta"
    fasta.write_text(f">sp|P01391|broken\n{broken}\n", encoding="utf-8")
    panel = _write_panel(
        tmp_path,
        [f"P01391\tAlpha-cobratoxin\tNaja kaouthia\t{fasta}\t"
         "data/fixtures/pdb/P01391.pdb"],
    )

    result = validate_panel(panel, REPO_ROOT)

    assert len(result.errors) == 1
    assert re.search(r"P01391: composition: unknown residue", result.errors[0])
    assert result.checked == 1  # the row ran, and failed, composition


# ---- empty panel is an error, never a silent pass (D-2 / FR-9) ---------------

def test_header_only_panel_refuses_silent_pass(tmp_path):
    panel = _write_panel(tmp_path, [])
    result = validate_panel(panel, REPO_ROOT)
    assert len(result.errors) == 1
    assert "no data rows" in result.errors[0]
    assert result.checked == 0


# ---- missing panel file: error entry naming the path (FR-10 analogue) --------

def test_missing_panel_file_is_an_error_not_a_traceback(tmp_path):
    missing = tmp_path / "nope.tsv"
    result = validate_panel(missing, REPO_ROOT)
    assert len(result.errors) == 1
    assert "panel not found" in result.errors[0]
    assert str(missing) in result.errors[0]
    assert result.checked == 0
