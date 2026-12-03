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
from venomtriage.adapters.sasa import compute_sasa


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


def test_installed_two_runs_are_equal_and_serialise_identically():
    pytest.importorskip("Bio")
    import json as _json

    pdb, mature = _panel_cases()[0][1], _panel_cases()[0][2]
    first = compute_sasa(pdb, mature)
    second = compute_sasa(pdb, mature)
    assert first == second
    assert _json.dumps(first._asdict(), sort_keys=True) == _json.dumps(
        second._asdict(), sort_keys=True
    )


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


def test_installed_panel_sweep_selects_identity_chain_without_raising():
    pytest.importorskip("Bio")
    from venomtriage.invariants.pdb_chains import select_toxin_chain

    for accession, pdb, mature in _panel_cases():
        result = compute_sasa(pdb, mature)
        assert result.chain == select_toxin_chain(pdb, mature), accession
        assert result.residues, accession
        covered = {r.position for r in result.residues} | set(result.unresolved)
        assert covered <= set(range(1, len(mature) + 1)), accession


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


def test_installed_probe_classifies_sasa_present_with_extra():
    pytest.importorskip("Bio")
    from venomtriage.report import collect_adapters

    rows = {row["adapter"]: row for row in collect_adapters()}
    assert rows["sasa"]["status"] == "present"
    assert rows["sasa"]["detail"] == ""
