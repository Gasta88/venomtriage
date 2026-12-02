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
    # C-6 (independent literals from tests/test_invariants_panel.py and
    # tests/test_invariants_disulfide_panel.py — mature lengths
    # 74/71/66/36; Cys 10/10/10/8; SSBOND bonds 5/5/5/4; confidence
    # `annotated`): committed data ⇒ zero errors, every cell ran.
    result = validate_panel(PANEL, REPO_ROOT)
    assert isinstance(result, ValidationResult)
    assert result.errors == []
    # S3 scope: all three families (4 rows × 3 families).
    assert result.checked == 12
    # C-7/DEC-i: panel `unresolved` counts are deliberately NOT pinned
    # anywhere in the repo — notes may be empty or not, but they never
    # add errors (measured and recorded in specs/issue-5-progress.md).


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


# ---- disulfide breach: DEC-f count-mismatch rule, strict default -------------

def test_odd_cys_count_yields_one_disulfide_error(tmp_path):
    # C-6: committed P01391 has 10 Cys and 5 SSBOND bonds (fully paired).
    # Mutating one NON-Cys residue to C gives 11 Cys vs 2·5 = 10 consumed
    # endpoints — the DEC-f under-count raise in strict mode (the CLI is a
    # caller, so allow_partial stays False; findings.md §2.11 DEC-f table).
    mature = _mature_of("P01391")
    index = next(i for i, r in enumerate(mature) if r not in "C")
    mutated = mature[:index] + "C" + mature[index + 1:]
    fasta = tmp_path / "P01391.fasta"
    fasta.write_text(f">sp|P01391|mutant\n{mutated}\n", encoding="utf-8")
    panel = _write_panel(
        tmp_path,
        [f"P01391\tAlpha-cobratoxin\tNaja kaouthia\t{fasta}\t"
         "data/fixtures/pdb/P01391.pdb"],
    )

    result = validate_panel(panel, REPO_ROOT)

    # D-1 collect-all: the mutation breaches BOTH families that consume the
    # mature sequence — disulfides (DEC-f count) and pdb-chains (DEC-h
    # identity), one ERROR line per family in fixed family order.
    assert len(result.errors) == 2
    assert re.search(
        r"P01391: disulfides: disulfide count .* != 11 mature Cys",
        result.errors[0],
    )
    assert re.search(r"P01391: pdb-chains: ", result.errors[1])
    assert result.checked == 3  # composition passed; both cells ran + failed


# ---- pdb-chains breach: 1YI7 permanent wrong-PDB negative (DEC-k) -------------

def test_wrong_pdb_row_yields_disulfide_and_pdb_chain_errors(tmp_path):
    # Issue-4 permanent negative: 1YI7 (Clostridium xylosidase, carries MSE,
    # DBREF names Q97DM1) pointed at the real P60615 FASTA from a tmp panel —
    # reads committed bytes, commits nothing (S3 brief). Composition passes;
    # disulfides (no DBREF names P60615) and pdb-chains (unknown residue MSE)
    # each raise → two ERROR lines, one per family, fixed family order
    # (D-1 + determinism NFR).
    panel = _write_panel(
        tmp_path,
        ["P60615\tAlpha-bungarotoxin\tBungarus multicinctus\t"
         "data/fixtures/fasta/P60615.fasta\t"
         "data/fixtures/structures/1YI7.pdb"],
    )

    result = validate_panel(panel, REPO_ROOT)

    assert len(result.errors) == 2
    assert re.search(r"P60615: disulfides: no DBREF record", result.errors[0])
    assert re.search(r"P60615: pdb-chains: ", result.errors[1])
    assert "MSE" in result.errors[1] or "no chain" in result.errors[1]
    assert result.checked == 3


# ---- NOTE channel: unresolved positions are notes, never errors (FR-8/DEC-i) --

# Test-local inverse of the canonical table (findings §2.16 idiom — the
# expected side stays independent of the module under test).
_ONE_TO_THREE = {
    "A": "ALA", "R": "ARG", "N": "ASN", "D": "ASP", "C": "CYS",
    "Q": "GLN", "E": "GLU", "G": "GLY", "H": "HIS", "I": "ILE",
    "L": "LEU", "K": "LYS", "M": "MET", "F": "PHE", "P": "PRO",
    "S": "SER", "T": "THR", "W": "TRP", "Y": "TYR", "V": "VAL",
}


def _mini_pdb(path, sequence, accession):
    """Minimal SEQRES+DBREF PDB: the chain *is* `sequence` but carries no
    ATOM records — DEC-i's documented all-unresolved case (a chain with
    SEQRES but no ATOM yields an empty numbering, every position
    unresolved, reported not raised)."""
    names = [_ONE_TO_THREE[r] for r in sequence]
    lines = [f"DBREF  TST A 1 {len(sequence)} UNP {accession} 1 "
             f"{len(sequence)}"]
    for ser, start in enumerate(range(0, len(names), 13), start=1):
        block = "".join(f"{n:<4}" for n in names[start:start + 13])
        # Columns: serNum 8-10 (line[7:10]), chainID 12 (line[11]),
        # count 14-17 (line[13:17]), names from col 20 (line[19]).
        lines.append(
            f"SEQRES {ser:>3} A {len(names):>4}  {block}".rstrip()
        )
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_unresolved_positions_land_in_notes_not_errors(tmp_path):
    mature = _mature_of("P45639")  # 36 residues, committed FASTA (offset 0)
    pdb = _mini_pdb(tmp_path / "gap.pdb", mature, "P45639")
    panel = _write_panel(
        tmp_path,
        [f"P45639\tChlorotoxin\tLeiurus quinquestriatus\t"
         f"data/fixtures/fasta/P45639.fasta\t{pdb}"],
    )

    result = validate_panel(panel, REPO_ROOT)

    assert result.errors == []  # gaps never affect the exit-code channel
    assert len(result.notes) == 1
    assert re.search(
        r"P45639: pdb-chains: 36 unresolved mature positions", result.notes[0]
    )
    assert result.checked == 3


# ---- edge: row count is data, never a constant (no hardcoded 4) ---------------

def test_two_row_panel_checks_rows_times_three(tmp_path):
    panel = _write_panel(
        tmp_path,
        ["P01391\tAlpha-cobratoxin\tNaja kaouthia\t"
         "data/fixtures/fasta/P01391.fasta\tdata/fixtures/pdb/P01391.pdb",
         "P45639\tChlorotoxin\tLeiurus quinquestriatus\t"
         "data/fixtures/fasta/P45639.fasta\tdata/fixtures/pdb/P45639.pdb"],
    )
    result = validate_panel(panel, REPO_ROOT)
    assert result.checked == 6  # rows × 3 families — not 12
    assert result.errors == []


# ---- edge: missing fixture file names the path; other rows still run ---------

def test_missing_fixture_names_path_and_other_rows_continue(tmp_path):
    gone = tmp_path / "absent.fasta"
    panel = _write_panel(
        tmp_path,
        [f"P60615\tAlpha-bungarotoxin\tBungarus multicinctus\t{gone}\t"
         "data/fixtures/pdb/P60615.pdb",
         "P01391\tAlpha-cobratoxin\tNaja kaouthia\t"
         "data/fixtures/fasta/P01391.fasta\tdata/fixtures/pdb/P01391.pdb"],
    )

    result = validate_panel(panel, REPO_ROOT)

    assert len(result.errors) == 1  # row 2 fully passed (collect-all, D-1)
    assert "P60615: composition:" in result.errors[0]
    assert str(gone) in result.errors[0]  # error names the offending path
    assert result.checked == 4  # 1 (row 1 short-circuted) + 3 (row 2)


# ---- panel shape errors become error entries, never tracebacks ----------------

def test_panel_without_header_is_an_error(tmp_path):
    panel = tmp_path / "panel.tsv"
    panel.write_text("", encoding="utf-8")  # not even a header row
    result = validate_panel(panel, REPO_ROOT)
    assert len(result.errors) == 1
    assert result.errors[0].startswith("panel: ")
    assert result.checked == 0


# ---- accession missing from the manifest: data problem, reported (D-1) --------

def test_row_without_manifest_offset_is_a_composition_error(tmp_path):
    # DEC-a joins panel rows to manifest entries by accession; a row that
    # names no manifest accession must error, not KeyError-traceback.
    panel = _write_panel(
        tmp_path,
        ["ZZZZZZ\tNotInManifest\tSomewhere where\t"
         "data/fixtures/fasta/P01391.fasta\tdata/fixtures/pdb/P01391.pdb"],
    )
    result = validate_panel(panel, REPO_ROOT)
    assert len(result.errors) == 1
    assert "ZZZZZZ: composition: manifest has no pdb_to_unp_offset" \
        in result.errors[0]
    assert result.checked == 1  # downstream cells short-circuited (D-1 note)


def test_corrupt_fasta_is_per_row_error_and_others_continue(tmp_path):
    # Edge case (D-1 under parse_fasta's raise contract, README table):
    # a FASTA with a header but no sequence lines breaches per row; the
    # second row still runs all three families.
    bad = tmp_path / "P60615.fasta"
    bad.write_text(">sp|P60615|header-only\n", encoding="utf-8")
    panel = _write_panel(
        tmp_path,
        [f"P60615\tAlpha-bungarotoxin\tBungarus multicinctus\t{bad}\t"
         "data/fixtures/pdb/P60615.pdb",
         "P01391\tAlpha-cobratoxin\tNaja kaouthia\t"
         "data/fixtures/fasta/P01391.fasta\tdata/fixtures/pdb/P01391.pdb"],
    )
    result = validate_panel(panel, REPO_ROOT)
    assert len(result.errors) == 1
    assert "P60615: composition:" in result.errors[0]
    assert "no sequence" in result.errors[0]
    assert result.checked == 4  # 1 (row 1 short-circuted) + 3 (row 2)
