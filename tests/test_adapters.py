"""Seam-C contract tests for the network-adapter stubs (issue-1 S3).

Pins AC-7: `compute_sasa` / `predict_mhci` must always raise
`ModuleNotFoundError` whose message carries an install hint ("pip install").
The real backends are Phase 2+ (out of scope) — a silent return or a
hint-less error here means the stub contract regressed.
"""

import pytest

from venomtriage.adapters.mhci import predict_mhci
from venomtriage.adapters.sasa import compute_sasa


def test_sasa_stub_raises_modulenotfound():
    with pytest.raises(ModuleNotFoundError, match="pip install"):
        compute_sasa("data/fixtures/pdb/P60615.pdb")


def test_mhci_stub_raises_modulenotfound():
    with pytest.raises(ModuleNotFoundError, match="pip install"):
        predict_mhci("SEQUENCE", "HLA-DRB1")
