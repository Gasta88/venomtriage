"""Seam-C contract tests for the network-adapter stubs (issue-1 S3).

Pins AC-7: `compute_sasa` / `predict_mhci` must always raise
`ModuleNotFoundError` whose message carries an install hint ("pip install").
The real backends are Phase 2+ (out of scope) — a silent return or a
hint-less error here means the stub contract regressed.

Issue-6 (AC-8, FR-10) completes the pin set: the exact install-hint extras
(`venomtriage[structure]` / `venomtriage[mhci]`) and the light-spec
constraint "stubs must not import heavy dependencies", checked as an AST
scan of the stub sources (import graph, never raw text — R-4).
"""

import ast
import importlib
import re
import tomllib
import types
from pathlib import Path

import pytest

import venomtriage.adapters.sasa as sasa_module
from venomtriage.adapters.mhci import predict_mhci
from venomtriage.adapters.sasa import (
    SASA_SCHEMA,
    backend_provenance,
    compute_sasa,
    validate_sasa_table,
)
from venomtriage.errors import InvariantError


SASA_HINT_LITERAL = (
    "FreeSASA/Biopython not installed. Install with: pip install venomtriage[structure]"
)
P60615 = "data/fixtures/pdb/P60615.pdb"


def _forbid_bio(monkeypatch, *, cause="No module named 'Bio'"):
    """Force the lazy Biopython import to fail (the extra is 'absent')."""
    real_import = importlib.import_module

    def fake_import(name, package=None):
        if name == "Bio" or name.startswith("Bio."):
            raise ModuleNotFoundError(cause, name=name)
        return real_import(name, package)

    monkeypatch.setattr(sasa_module.importlib, "import_module", fake_import)


def _pretend_bio_installed(monkeypatch):
    """Make the lazy Biopython import succeed without loading Biopython."""
    real_import = importlib.import_module

    def fake_import(name, package=None):
        if name == "Bio" or name.startswith("Bio."):
            return types.ModuleType(name)
        return real_import(name, package)

    monkeypatch.setattr(sasa_module.importlib, "import_module", fake_import)


def test_forced_missing_extra_raises_install_hint(monkeypatch):
    _forbid_bio(monkeypatch)
    with pytest.raises(ModuleNotFoundError) as excinfo:
        compute_sasa(P60615, "IVCH")
    assert str(excinfo.value) == SASA_HINT_LITERAL


def test_zero_arg_probe_without_extra_raises_hint(monkeypatch):
    # FR-3/D-1: the lazy import runs before argument validation, so the
    # zero-arg availability probe still reaches the install hint.
    _forbid_bio(monkeypatch)
    with pytest.raises(ModuleNotFoundError) as excinfo:
        compute_sasa()
    assert str(excinfo.value) == SASA_HINT_LITERAL


def test_numpy_missing_is_rewrapped_with_install_hint(monkeypatch):
    # A missing NumPy under Biopython must not leak "No module named 'numpy'".
    _forbid_bio(monkeypatch, cause="No module named 'numpy'")
    with pytest.raises(ModuleNotFoundError) as excinfo:
        compute_sasa(P60615, "IVCH")
    assert str(excinfo.value) == SASA_HINT_LITERAL


def test_extra_present_missing_pdb_path_is_typeerror(monkeypatch):
    _pretend_bio_installed(monkeypatch)
    with pytest.raises(TypeError, match="pdb_path"):
        compute_sasa(None, "IVCH")


def test_extra_present_missing_mature_seq_is_typeerror(monkeypatch):
    _pretend_bio_installed(monkeypatch)
    with pytest.raises(TypeError, match="mature_seq"):
        compute_sasa(P60615)


def test_extra_present_zero_args_is_typeerror_not_modulenotfound(monkeypatch):
    # _probe_module must classify sasa as present here, so this is TypeError.
    _pretend_bio_installed(monkeypatch)
    with pytest.raises(TypeError):
        compute_sasa()


def test_structure_extra_is_declared_and_core_deps_stay_empty():
    with open(Path(__file__).resolve().parents[1] / "pyproject.toml", "rb") as fh:
        project = tomllib.load(fh)["project"]
    assert project.get("dependencies", []) == []
    structure = project["optional-dependencies"]["structure"]
    assert any(req.startswith("biopython>=") for req in structure)


def test_mhci_stub_raises_modulenotfound():
    with pytest.raises(ModuleNotFoundError, match="pip install"):
        predict_mhci("SEQUENCE", "HLA-DRB1")


# ---- issue-6 S6: AC-8 completion (FR-10) --------------------------------------

_STUB_SOURCES = {
    "sasa": (
        Path(__file__).resolve().parents[1]
        / "src" / "venomtriage" / "adapters" / "sasa.py"
    ),
    "mhci": (
        Path(__file__).resolve().parents[1]
        / "src" / "venomtriage" / "adapters" / "mhci.py"
    ),
}

# Heavy backends the light-spec constraint forbids in the stub import graph
# ("no TensorFlow, no FreeSASA"); `Bio`/`biopython` cover both spellings of
# the Biopython distribution, `mhcflurry` the MHC-I backend.
_HEAVY_ROOTS = frozenset({"freesasa", "Bio", "biopython", "tensorflow", "mhcflurry"})


def _import_roots(path):
    """Root module names of every ``ast.Import``/``ast.ImportFrom`` node in
    ``path``. AST nodes only, never raw text — docstring/comment mentions of
    a heavy dependency are not imports (R-4)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


def test_sasa_hint_names_structure_extra(monkeypatch):
    # Exact install-hint text (findings §2.7 verbatim), not just "pip install".
    _forbid_bio(monkeypatch)
    with pytest.raises(
        ModuleNotFoundError, match=re.escape("pip install venomtriage[structure]")
    ):
        compute_sasa(P60615, "IVCH")


def test_mhci_stub_hint_names_mhci_extra():
    with pytest.raises(
        ModuleNotFoundError, match=re.escape("pip install venomtriage[mhci]")
    ):
        predict_mhci("SEQUENCE", "HLA-DRB1")


def test_sasa_stub_imports_no_heavy_dependencies():
    assert _import_roots(_STUB_SOURCES["sasa"]).isdisjoint(_HEAVY_ROOTS)


def test_mhci_stub_imports_no_heavy_dependencies():
    assert _import_roots(_STUB_SOURCES["mhci"]).isdisjoint(_HEAVY_ROOTS)


# ---- issue-24 S2: identity/numbering guards run before any geometry ----------

_REPO = Path(__file__).resolve().parents[1]


def _p60615_mature():
    """Mature chain derived from committed FASTA + manifest offset (DEC-e)."""
    import json

    from venomtriage.invariants.composition import resolve_mature
    from venomtriage.invariants.parsers import parse_fasta

    manifest = json.loads((_REPO / "data/fixtures/manifest.json").read_text())
    entry = next(e for e in manifest["fixtures"] if e["accession"] == "P60615")
    offset = entry["pdb"]["pdb_to_unp_offset"]
    return resolve_mature(parse_fasta(_REPO / "data/fixtures/fasta/P60615.fasta"), offset)


def test_wrong_pdb_is_invariant_error_before_any_geometry(monkeypatch):
    # DEC-h: 1YI7 (a Clostridium xylosidase) must never be accepted as the
    # P60615 toxin chain. The identity guard runs before Biopython is used.
    from venomtriage.errors import InvariantError

    _pretend_bio_installed(monkeypatch)
    with pytest.raises(InvariantError):
        compute_sasa(_REPO / "data/fixtures/structures/1YI7.pdb", _p60615_mature())


# ---- issue-24 S3: installed-path suite (skips when Biopython is absent) -----
# Expected positions/residues come from the committed FASTA + manifest offset
# (DEC-e) and the public map_residues/select_toxin_chain contract (DEC-h/DEC-i),
# never from re-running compute_sasa or reading atom.sasa directly.

import json  # noqa: E402  (grouped with the S3 block for readability)
import math  # noqa: E402


def _manifest():
    return json.loads((_REPO / "data/fixtures/manifest.json").read_text(encoding="utf-8"))


def _panel_cases():
    """(accession, committed PDB path, mature chain) for every panel row."""
    from venomtriage.invariants.composition import resolve_mature
    from venomtriage.invariants.parsers import parse_fasta

    cases = []
    for entry in _manifest()["fixtures"]:
        offset = entry["pdb"]["pdb_to_unp_offset"]
        mature = resolve_mature(parse_fasta(_REPO / entry["fasta"]["path"]), offset)
        cases.append((entry["accession"], _REPO / entry["pdb"]["path"], mature))
    return cases


def _copy_lines(src, dst_dir, name, mutate):
    """Write a mutated copy of a committed PDB into tmp_path (never in-place)."""
    lines = Path(src).read_text(encoding="utf-8").splitlines(keepends=True)
    out = dst_dir / name
    out.write_text("".join(mutate(lines)), encoding="utf-8")
    return out


def test_installed_mature_positions_match_numbering_and_sequence():
    pytest.importorskip("Bio")
    from venomtriage.invariants.pdb_chains import map_residues

    for accession, pdb, mature in _panel_cases():
        result = compute_sasa(pdb, mature)
        numbering = map_residues(pdb, mature).numbering
        positions = [r.position for r in result.residues]
        assert set(positions) <= set(numbering.values()), accession
        for r in result.residues:
            assert r.residue == mature[r.position - 1], accession
        assert len(positions) == len(set(positions)), accession


def test_installed_rounding_ascending_and_finite_values():
    pytest.importorskip("Bio")
    for accession, pdb, mature in _panel_cases():
        result = compute_sasa(pdb, mature)
        positions = [r.position for r in result.residues]
        assert positions == sorted(positions), accession
        for r in result.residues:
            assert math.isfinite(r.sasa) and r.sasa >= 0.0, accession
            assert r.sasa == round(r.sasa, 4), accession
        assert list(result.unresolved) == sorted(result.unresolved), accession


@pytest.mark.parametrize("accession", ["P60615", "P45639"])
def test_installed_two_runs_are_equal_and_serialise_identically(accession):
    # Spec §Integration: 1ABT (P60615, 4 models) and 1CHL (P45639, 7 models)
    # return one value per mature position (no per-model duplication).
    pytest.importorskip("Bio")
    import json as _json

    case = next(c for c in _panel_cases() if c[0] == accession)
    _, pdb, mature = case
    first = compute_sasa(pdb, mature)
    second = compute_sasa(pdb, mature)
    assert first == second
    assert _json.dumps(first._asdict(), sort_keys=True) == _json.dumps(
        second._asdict(), sort_keys=True
    )
    positions = [r.position for r in first.residues]
    assert len(positions) == len(set(positions)), accession  # no per-model duplicates
    assert set(positions) <= set(range(1, len(mature) + 1)), accession
    assert set(positions).isdisjoint(first.unresolved), accession
    assert set(positions) | set(first.unresolved) == set(range(1, len(mature) + 1)), accession


def test_installed_explicit_default_probe_parameters_match_defaults():
    pytest.importorskip("Bio")
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]
    assert compute_sasa(pdb, mature) == compute_sasa(
        pdb, mature, probe_radius=1.4, n_points=100
    )


def test_installed_unresolved_reported_not_raised_when_no_atoms(tmp_path):
    pytest.importorskip("Bio")
    # SEQRES-only copy of committed P60615 (ATOM/HETATM stripped in tmp_path).
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]
    seqres_only = _copy_lines(
        pdb,
        tmp_path,
        "P60615_seqres_only.pdb",
        lambda lines: [ln for ln in lines if not ln.startswith(("ATOM", "HETATM"))],
    )
    result = compute_sasa(seqres_only, mature)
    assert result.residues == ()
    assert result.unresolved == tuple(range(1, len(mature) + 1))


def test_installed_model0_gap_is_unresolved_not_raised(tmp_path):
    pytest.importorskip("Bio")
    # Drop residue 5 of chain A from model 0 only (before the first ENDMDL);
    # other models keep it, so map_residues still numbers it.
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def drop_from_model0(lines):
        out, in_model0 = [], True
        for ln in lines:
            if ln.startswith("ENDMDL"):
                in_model0 = False
            if in_model0 and ln.startswith("ATOM") and ln[21] == "A" and int(ln[22:26]) == 5:
                continue
            out.append(ln)
        return out

    mutated = _copy_lines(pdb, tmp_path, "P60615_model0_gap.pdb", drop_from_model0)
    result = compute_sasa(mutated, mature)
    assert 5 in result.unresolved
    assert 5 not in {r.position for r in result.residues}


def test_installed_model0_chain_absent_reports_all_numbering_unresolved(tmp_path):
    pytest.importorskip("Bio")
    # Drop every chain A ATOM line from model 0 only; later models keep it, so
    # map_residues still numbers every position while model 0 has no chain A.
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def drop_chain_a_from_model0(lines):
        out, in_model0 = [], True
        for ln in lines:
            if ln.startswith("ENDMDL"):
                in_model0 = False
            if in_model0 and ln.startswith("ATOM") and ln[21] == "A":
                continue
            out.append(ln)
        return out

    mutated = _copy_lines(
        pdb, tmp_path, "P60615_model0_no_chain_a.pdb", drop_chain_a_from_model0
    )
    result = compute_sasa(mutated, mature)
    assert result.residues == ()
    assert result.unresolved == tuple(range(1, len(mature) + 1))


def test_installed_numbering_shift_cannot_leak_raw_resseq(tmp_path):
    pytest.importorskip("Bio")
    # Shift SEQRES serNum and ATOM resSeq by +21 in a tmp copy: positions must
    # still be 1..len(mature), taken from ResidueMap.numbering (DEC-i).
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def shift(lines):
        out = []
        for ln in lines:
            if ln.startswith("SEQRES"):
                ln = f"{ln[:7]}{int(ln[7:10]) + 21:>3}{ln[10:]}"
            elif ln.startswith("ATOM"):
                ln = f"{ln[:22]}{int(ln[22:26]) + 21:>4}{ln[26:]}"
            out.append(ln)
        return out

    shifted = _copy_lines(pdb, tmp_path, "P60615_shift21.pdb", shift)
    base = compute_sasa(pdb, mature)
    moved = compute_sasa(shifted, mature)
    assert [r.position for r in moved.residues] == [r.position for r in base.residues]
    assert min(r.position for r in moved.residues) == 1
    assert max(r.position for r in moved.residues) == len(mature)
    assert [r.residue for r in moved.residues] == [r.residue for r in base.residues]


def test_installed_hetatm_collision_cannot_impersonate_a_position(tmp_path):
    pytest.importorskip("Bio")
    # Insert a HETATM water whose resSeq collides with mature position 1.
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def add_water(lines):
        idx = next(i for i, ln in enumerate(lines) if ln.startswith("ATOM"))
        water = (
            "HETATM 9999  O   HOH A   1      10.000  10.000  10.000  1.00  0.00"
            "           O  \n"
        )
        return lines[:idx] + [water] + lines[idx:]

    with_water = _copy_lines(pdb, tmp_path, "P60615_water.pdb", add_water)
    base = compute_sasa(pdb, mature)
    moved = compute_sasa(with_water, mature)
    assert [r.position for r in moved.residues] == [r.position for r in base.residues]
    assert moved.unresolved == base.unresolved


# Numeric regression pin for P60615 chain A (issue-24 S3 / AC-1 numeric).
# Captured red-first from the real Biopython path (Biopython 1.88, NumPy 2.4.6,
# ShrakeRupley defaults probe_radius=1.4, n_points=100). It pins this
# implementation's output for regression; it is NOT an independent oracle.
P60615_CHAIN_A_SASA_LITERAL = (
    (1, "I", 43.4347),
    (2, "V", 42.6993),
    (3, "C", 0.0),
    (4, "H", 24.0074),
    (5, "T", 0.0),
    (6, "T", 50.806),
    (7, "A", 16.9897),
    (8, "T", 153.0875),
    (9, "S", 7.8421),
    (10, "P", 133.4431),
    (11, "I", 79.076),
    (12, "S", 36.5279),
    (13, "A", 54.1536),
    (14, "V", 58.7063),
    (15, "T", 85.413),
    (16, "C", 11.9222),
    (17, "P", 126.3155),
    (18, "P", 90.3623),
    (19, "G", 37.4584),
    (20, "E", 104.5036),
    (21, "N", 98.1873),
    (22, "L", 26.0677),
    (23, "C", 0.0),
    (24, "Y", 0.0),
    (25, "R", 11.8928),
    (26, "K", 61.7653),
    (27, "M", 0.0),
    (28, "W", 92.6635),
    (29, "C", 26.5603),
    (30, "D", 50.4154),
    (31, "A", 43.0574),
    (32, "F", 100.106),
    (33, "C", 96.2102),
    (34, "S", 86.989),
    (35, "S", 96.2344),
    (36, "R", 228.2546),
    (37, "G", 28.6353),
    (38, "K", 93.2094),
    (39, "V", 54.5921),
    (40, "V", 23.5337),
    (41, "E", 95.5883),
    (42, "L", 3.8419),
    (43, "G", 19.0468),
    (44, "C", 16.0335),
    (45, "A", 6.3045),
    (46, "A", 50.9248),
    (47, "T", 108.0234),
    (48, "C", 41.9729),
    (49, "P", 70.1078),
    (50, "S", 90.1192),
    (51, "K", 198.6639),
    (52, "K", 44.2752),
    (53, "P", 130.5989),
    (54, "Y", 196.5664),
    (55, "E", 45.7769),
    (56, "E", 94.7982),
    (57, "V", 32.5924),
    (58, "T", 41.2607),
    (59, "C", 40.2753),
    (60, "C", 23.0618),
    (61, "S", 83.1902),
    (62, "T", 50.2883),
    (63, "D", 108.1884),
    (64, "K", 144.5236),
    (65, "C", 61.7936),
    (66, "N", 0.0),
    (67, "P", 51.9104),
    (68, "H", 43.856),
    (69, "P", 63.4451),
    (70, "K", 42.6015),
    (71, "Q", 89.9972),
    (72, "R", 199.1875),
    (73, "P", 135.4499),
    (74, "G", 146.2602),
)


def test_installed_p60615_chain_a_sasa_regression_literal():
    pytest.importorskip("Bio")
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]
    result = compute_sasa(pdb, mature)
    observed = tuple((r.position, r.residue, r.sasa) for r in result.residues)
    assert observed == P60615_CHAIN_A_SASA_LITERAL


def test_installed_panel_sweep_selects_identity_chain_without_raising():
    pytest.importorskip("Bio")
    from venomtriage.invariants.pdb_chains import select_toxin_chain

    for accession, pdb, mature in _panel_cases():
        result = compute_sasa(pdb, mature)
        assert result.chain == select_toxin_chain(pdb, mature), accession
        assert result.residues, accession
        covered = {r.position for r in result.residues} | set(result.unresolved)
        assert covered <= set(range(1, len(mature) + 1)), accession


def test_installed_p01398_hetatm_records_add_no_positions():
    # Spec Edge Cases: P01398/1KBA carries 56 HETATM records; only the counted
    # ATOM residues may appear as positions (no HETATM-derived positions).
    pytest.importorskip("Bio")
    from venomtriage.invariants.pdb_chains import map_residues

    _, pdb, mature = next(c for c in _panel_cases() if c[0] == "P01398")
    hetatm_lines = [
        ln for ln in pdb.read_text(encoding="utf-8").splitlines() if ln.startswith("HETATM")
    ]
    assert len(hetatm_lines) == 56
    result = compute_sasa(pdb, mature)
    atom_positions = set(map_residues(pdb, mature).numbering.values())
    assert {r.position for r in result.residues} == atom_positions


def test_installed_1yi7_and_2qc1_negatives_are_invariant_errors():
    pytest.importorskip("Bio")
    from venomtriage.errors import InvariantError

    p60615_mature = _panel_cases()[0][2]
    with pytest.raises(InvariantError):
        compute_sasa(_REPO / "data/fixtures/structures/1YI7.pdb", p60615_mature)
    with pytest.raises(InvariantError):
        compute_sasa(_REPO / "data/fixtures/structures/2QC1.pdb", p60615_mature)


def test_installed_p60616_selects_chain_a_in_2qc1():
    pytest.importorskip("Bio")
    from venomtriage.invariants.composition import resolve_mature
    from venomtriage.invariants.parsers import parse_fasta

    p60616 = resolve_mature(
        parse_fasta(_REPO / "data/fixtures/structures/P60616.fasta"), 21
    )
    result = compute_sasa(_REPO / "data/fixtures/structures/2QC1.pdb", p60616)
    assert result.chain == "A"
    assert result.residues


def test_installed_malformed_inputs_follow_the_error_contract(tmp_path):
    pytest.importorskip("Bio")
    from venomtriage.errors import InvariantError

    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]
    with pytest.raises(InvariantError):  # empty mature: caller error
        compute_sasa(pdb, "")
    with pytest.raises(FileNotFoundError):  # ordinary OSError, not an invariant
        compute_sasa(tmp_path / "missing.pdb", mature)

    bad_icode = _copy_lines(
        pdb,
        tmp_path,
        "P60615_icode.pdb",
        lambda ls: [
            (ln[:26] + "A" + ln[27:]) if ln.startswith("ATOM") and ln[22:26] == "   1" and ln[21] == "A" and ln[12:16] == " N  " else ln
            for ln in ls
        ],
    )
    with pytest.raises(InvariantError):  # insertion code breaks the bridge
        compute_sasa(bad_icode, mature)


def test_installed_unknown_residue_name_propagates_invariant_error(tmp_path):
    pytest.importorskip("Bio")
    from venomtriage.errors import InvariantError

    # Rename residue 5 (chain A, resSeq 5, all models) to UNK in a tmp copy.
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def unknown_name(lines):
        return [
            (ln[:17] + "UNK" + ln[20:])
            if ln.startswith("ATOM") and ln[21] == "A" and int(ln[22:26]) == 5
            else ln
            for ln in lines
        ]

    unk = _copy_lines(pdb, tmp_path, "P60615_unk_residue.pdb", unknown_name)
    with pytest.raises(InvariantError, match="unknown residue 'UNK'"):
        compute_sasa(unk, mature)


def test_installed_out_of_range_resseq_propagates_invariant_error(tmp_path):
    pytest.importorskip("Bio")
    from venomtriage.errors import InvariantError

    # Move residue 5 (chain A, all models) to resSeq 200, far outside 1..74.
    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]

    def out_of_range(lines):
        return [
            (ln[:22] + f"{200:>4}" + ln[26:])
            if ln.startswith("ATOM") and ln[21] == "A" and int(ln[22:26]) == 5
            else ln
            for ln in lines
        ]

    far = _copy_lines(pdb, tmp_path, "P60615_out_of_range.pdb", out_of_range)
    with pytest.raises(InvariantError, match="lies outside the mature chain"):
        compute_sasa(far, mature)


def test_installed_probe_classifies_sasa_present_with_extra():
    pytest.importorskip("Bio")
    from venomtriage.report import collect_adapters

    rows = {row["adapter"]: row for row in collect_adapters()}
    assert rows["sasa"]["status"] == "present"
    assert rows["sasa"]["detail"] == ""


# ---- issue-25 S1: SASA table schema + provenance (C/seam) -------------------
# Expected values are literals (the spec's columns/ranges and the pinned
# install hint), never recomputed from the code under test.

def _sasa_row(**overrides):
    row = {"accession": "P60615", "position": 1, "residue": "I", "sasa": 43.4347}
    row.update(overrides)
    return row


def test_validate_sasa_table_accepts_valid_row_and_empty_list():
    validate_sasa_table([_sasa_row()])
    validate_sasa_table([_sasa_row(sasa=0.0)])  # 0.0 is a valid SASA
    validate_sasa_table([])  # empty table is valid trivially


def test_validate_sasa_table_rejects_missing_column():
    row = _sasa_row()
    del row["sasa"]
    with pytest.raises(InvariantError, match="SASA table row 0 missing required column 'sasa'"):
        validate_sasa_table([row])


def test_validate_sasa_table_rejects_wrong_types():
    with pytest.raises(InvariantError, match="column 'position' has wrong type str"):
        validate_sasa_table([_sasa_row(position="1")])
    with pytest.raises(InvariantError, match="column 'sasa' has wrong type int"):
        validate_sasa_table([_sasa_row(sasa=43)])


def test_validate_sasa_table_rejects_nonstandard_residue_and_negative_sasa():
    with pytest.raises(InvariantError, match="column 'residue'"):
        validate_sasa_table([_sasa_row(residue="X")])
    with pytest.raises(InvariantError, match="column 'sasa'"):
        validate_sasa_table([_sasa_row(sasa=-0.0001)])


def test_validate_sasa_table_rejects_position_below_one():
    with pytest.raises(InvariantError, match="column 'position'"):
        validate_sasa_table([_sasa_row(position=0)])


def test_sasa_schema_declares_the_four_columns_in_order():
    assert SASA_SCHEMA["columns"] == ["accession", "position", "residue", "sasa"]


def test_backend_provenance_without_extra_raises_pinned_hint(monkeypatch):
    _forbid_bio(monkeypatch)
    with pytest.raises(ModuleNotFoundError) as excinfo:
        backend_provenance()
    assert str(excinfo.value) == SASA_HINT_LITERAL


def test_backend_provenance_installed_reports_version_and_params():
    bio = pytest.importorskip("Bio")
    provenance = backend_provenance()
    assert provenance == {
        "name": "biopython",
        "version": bio.__version__,
        "algorithm": "ShrakeRupley",
        "probe_radius": 1.4,
        "n_points": 100,
    }
