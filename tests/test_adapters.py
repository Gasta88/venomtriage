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
import re
from pathlib import Path

import pytest

from venomtriage.adapters.mhci import predict_mhci
from venomtriage.adapters.sasa import compute_sasa


def test_sasa_stub_raises_modulenotfound():
    with pytest.raises(ModuleNotFoundError, match="pip install"):
        compute_sasa("data/fixtures/pdb/P60615.pdb")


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


def test_sasa_stub_hint_names_structure_extra():
    # Exact install-hint text (findings §2.7 verbatim), not just "pip install".
    with pytest.raises(
        ModuleNotFoundError, match=re.escape("pip install venomtriage[structure]")
    ):
        compute_sasa("data/fixtures/pdb/P60615.pdb")


def test_mhci_stub_hint_names_mhci_extra():
    with pytest.raises(
        ModuleNotFoundError, match=re.escape("pip install venomtriage[mhci]")
    ):
        predict_mhci("SEQUENCE", "HLA-DRB1")


def test_sasa_stub_imports_no_heavy_dependencies():
    assert _import_roots(_STUB_SOURCES["sasa"]).isdisjoint(_HEAVY_ROOTS)


def test_mhci_stub_imports_no_heavy_dependencies():
    assert _import_roots(_STUB_SOURCES["mhci"]).isdisjoint(_HEAVY_ROOTS)
