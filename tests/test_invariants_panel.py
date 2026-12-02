"""Seam-F panel-wide invariant tests (issue-2 S6, AC-7).

End-to-end composition pipeline over the four committed panel fixtures:
parse → resolve_mature → composition → check_composition →
validate_composition_table. Offline; expected mature lengths are the
independent literals from specs/issue-2-findings.md §2.6
(95−21 / 71−0 / 87−21 / 36−0), never recomputed by the code under test.
"""

import json
from pathlib import Path

import pytest

from venomtriage.invariants import (
    check_composition,
    composition,
    parse_fasta,
    parse_uniprot_tsv,
    resolve_mature,
    validate_composition_table,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PANEL = FIXTURES / "panel.tsv"
MANIFEST = FIXTURES / "manifest.json"

# findings.md §2.6: sequence_length − pdb_to_unp_offset (independent literals).
EXPECTED_MATURE_LENGTHS = {"P60615": 74, "P01391": 71, "P01398": 66, "P45639": 36}


def _offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _run_pipeline(acc, fasta_path):
    """Full composition invariant pipeline for one accession."""
    precursor = parse_fasta(fasta_path)
    mature = resolve_mature(precursor, _offsets()[acc])
    counts = composition(mature)
    check_composition(counts, len(mature))
    validate_composition_table(
        [{"residue": r, "count": c} for r, c in sorted(counts.items())]
    )
    return mature


@pytest.mark.parametrize("acc", sorted(EXPECTED_MATURE_LENGTHS))
def test_panel_fixtures_pass_composition_invariants(acc):
    # AC-7: no InvariantError on any committed fixture.
    mature = _run_pipeline(acc, FIXTURES / "fasta" / f"{acc}.fasta")
    assert len(mature) == EXPECTED_MATURE_LENGTHS[acc]


def test_full_invariant_pipeline():
    # E2E: panel.tsv rows drive the pipeline (fasta_path from the TSV,
    # signal_start from the manifest annotation, per DEC-e Option A).
    rows = parse_uniprot_tsv(PANEL)
    assert {r["accession"] for r in rows} == set(EXPECTED_MATURE_LENGTHS)
    for row in rows:
        acc = row["accession"]
        mature = _run_pipeline(acc, REPO_ROOT / row["fasta_path"])
        assert len(mature) == EXPECTED_MATURE_LENGTHS[acc]
