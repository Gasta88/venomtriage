# Findings: issue-6

Raw light spec content, captured verbatim before analysis.

## Source

- File: `specs/issue-6.md` (46 lines)
- Origin: GitHub Issue #6 — https://github.com/Gasta88/venomtriage/issues/6
- Captured: 2026-12-03

## §1 Complete Raw Content (verbatim)

```markdown
# issue-6
<!-- Source: GitHub Issue #6 https://github.com/Gasta88/venomtriage/issues/6 -->
## Title
Adapter stubs + mutation test suite

## Body
## User story
As a developer, I want a mutation test suite that corrupts each invariant fixture and asserts the specific error, so that silent data corruption like F1 (fabricated tables) and F5 (wrong PDB) is structurally impossible.

## Goal
Corrupt one fixture per invariant (7 mutations: chain arithmetic, composition, disulfide, structure identity, coordinate mapping, table schema, totals reconcile) and assert the specific `InvariantError`. SASA and MHC-I adapter stubs raise `ModuleNotFoundError` with install hints.

## Constraints
- Each mutation must trigger a specific, distinct error message
- Mutation suite runs in CI (`make ci`)
- Adapter stubs must not import heavy dependencies (no TensorFlow, no FreeSASA)

## Out of scope
- Real adapter implementations
- Network fetch

## Blocked by
- #2
- #3
- #4

## Acceptance criteria
- [ ] Mutation for chain arithmetic: corrupts fixture length, asserts specific `InvariantError`
- [ ] Mutation for composition: adds unknown residue, asserts specific `InvariantError`
- [ ] Mutation for disulfides: changes Cys to Ser at disulfide position, asserts specific `InvariantError`
- [ ] Mutation for structure identity: swaps PDB to wrong structure (1YI7 case), asserts specific `InvariantError`
- [ ] Mutation for coordinate mapping: adds residue not in mature chain, asserts specific `InvariantError`
- [ ] Mutation for table schema: removes required column, asserts specific `InvariantError`
- [ ] Mutation for totals reconcile: changes summary total, asserts specific `InvariantError`
- [ ] `sasa.py` and `mhci.py` raise `ModuleNotFoundError` with install hint
- [ ] `make ci` runs full mutation suite

## Foundry fit
- Fit: yes
- Why: Mutation tests are CI-executable, deterministic, no external dependencies
- Needs before Ready: none
- Verification: `make ci` passes (includes mutation suite)

## Context
This is the test that would have caught F1 (fabricated tables produced credible-looking conclusions) and F5 (wrong PDB accepted silently). Each of the 7 invariants gets one mutation that corrupts a fixture and asserts the specific `InvariantError`. Adapter stubs prove the isolation pattern — they raise `ModuleNotFoundError` when dependencies are missing, with clear install hints. Out of scope: real adapter implementations, network fetch.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e6c7a9 (as of 2026-11-29)
```

## Supplementary Raw Data (referenced by the light spec, captured without interpretation)

> Correction note: an earlier draft of this section contained unverified content
> (a 13-line `uv`/ruff Makefile, a `pipeline/invariants.py` module, a `1YI7`-era
> test layout, `tests/test_mutation.py`). Those were **fabricated** — the actual
> files, read verbatim after discovery, are below. Logged in
> `issue-6-progress.md` Errors (Phase 1).

### §2.1 `Makefile` (repo root, 9 lines, verbatim)

```make
.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests
```

### §2.2 `pyproject.toml` (20 lines, verbatim)

```toml
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.build_meta"

[project]
name = "venomtriage"
version = "0.1.0"
description = "Pre-synthesis sanity and developability triage for public venom peptide sequences"
requires-python = ">=3.11"
license = {text = "MIT"}
classifiers = [
    "License :: OSI Approved :: MIT License",
]

[project.scripts]
venomtriage = "venomtriage.cli:main"

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

No `[project.optional-dependencies]` exists. README §Adapters (lines 381–386) states verbatim: "the hinted extras `[structure]`/`[mhci]` are forward-looking and not yet defined."

### §2.3 `.github/workflows/ci.yml` (repo root, 23 lines, verbatim)

Path **confirmed present** at `.github/workflows/ci.yml` (read in full 2026-12-03, 23 lines). The workflow's only CI action is `make ci` (last step); it declares no per-file test selection, so nothing in this issue's Files set touches it — this is the evidence anchor for the spec's "unchanged-and-green" DoD claim.

```yaml
name: ci

on:
  push:
    branches: [main, ai/integration]
  pull_request:
    branches: [main, ai/integration]

permissions:
  contents: read

jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install pytest
      - run: pip install -e .
      - run: venomtriage --version
      - run: make ci
```

Step sequence: `actions/checkout@v4` → `setup-python@v5` (3.11) → `pip install pytest` → `pip install -e .` → `venomtriage --version` → `make ci`.

### §2.4 `src/venomtriage/` inventory (actual)

```
errors.py                    # VenomtriageError / InvariantError
pipeline.py                  # validate_panel (issue-5)
cli.py
__init__.py
adapters/__init__.py         # "Stub modules for Phase 1."
adapters/mhci.py             # predict_mhci stub
adapters/sasa.py             # compute_sasa stub
invariants/__init__.py       # re-exports (see §2.6)
invariants/composition.py    # resolve_mature, composition, check_composition, COMPOSITION_SCHEMA, validate_composition_table
invariants/disulfides.py     # AnnotationConfidence, CysSite, Disulfide, intrachain, interchain, cysteine_framework, validate_disulfides, DISULFIDE_SCHEMA, validate_disulfide_table
invariants/pdb_records.py    # pdb_chain_for_accession, parse_pdb_ssbonds
invariants/pdb_chains.py     # THREE_TO_ONE, parse_pdb, verify_chain_identity, select_toxin_chain, map_residues, ResidueMap
invariants/parsers.py        # parse_fasta, parse_uniprot_tsv
```

### §2.5 `tests/` inventory (actual, 15 files)

`test_smoke.py`, `test_fixtures.py`, `test_adapters.py`, `test_invariants_parsers.py`, `test_invariants_composition.py`, `test_invariants_panel.py`, `test_invariants_disulfides.py`, `test_invariants_pdb_records.py`, `test_invariants_disulfide_panel.py`, `test_invariants_pdb_chains.py`, `test_invariants_structure_panel.py`, `test_pipeline.py`, `test_cli_validate.py`, `test_cli_run.py`, `test_cli_fetch.py`.

No `tests/test_mutation_suite.py` exists. `decisions.md` (2026-12-03 entry) names `tests/test_mutation_suite.py` as the mutation-suite target file.

### §2.6 `tests/test_adapters.py` (verbatim, 22 lines)

```python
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
```

### §2.7 Adapter stub sources (verbatim)

`src/venomtriage/adapters/sasa.py`:
```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def compute_sasa(*args, **kwargs):
    raise ModuleNotFoundError(
        "FreeSASA/Biopython not installed. "
        "Install with: pip install venomtriage[structure]"
    )
```

`src/venomtriage/adapters/mhci.py`:
```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def predict_mhci(*args, **kwargs):
    raise ModuleNotFoundError(
        "MHCflurry not installed. "
        "Install with: pip install venomtriage[mhci]"
    )
```

Neither module contains any `import` statement (verified by reading both files in full).

### §2.8 Raise-message literals of the invariant functions (verbatim from module sources)

| Function | Module | Raise message (f-string skeleton) |
|----------|--------|-----------------------------------|
| `resolve_mature(precursor, signal_start)` | composition.py:28 | `invalid signal_start {signal_start} for precursor length {len(precursor)} (mature chain would be empty)` |
| `composition(sequence)` | composition.py:43 | `unknown residue {residue!r} at index {index}` |
| `check_composition(counts, mature_length)` | composition.py:56 | `composition sum {total} != mature length {mature_length}` |
| `validate_composition_table(rows)` | composition.py:82 | `composition table row {index} missing required column {column!r}` (+ wrong-type / out-of-range variants) |
| `validate_disulfides(mature, bonds, *, allow_partial=False)` | disulfides.py:126–134 | endpoint out of range: `disulfide position {position} out of range 1..{len(mature)} (cannot be a Cys)`; non-Cys endpoint: `disulfide position {position} is {residue!r}, not Cys`; (+ self-bond / over-count / double-use / under-count variants) |
| `validate_disulfide_table(rows)` | disulfides.py:300 | `disulfide table row {index} missing required column {column!r}` (+ variants) |
| `verify_chain_identity(pdb_chain_seq, mature_seq)` | pdb_chains.py:196 | `chain identity mismatch: pdb len {len(pdb_chain_seq)} vs mature len {len(mature_seq)}, {detail}` where detail = `identical over the shared prefix` or `first difference at index {i} (pdb {…}, mature {…})` |
| `select_toxin_chain(path, mature_seq)` | pdb_chains.py:253 | zero matches: `no chain in {path} matches the mature chain — identity not established`; (+ ambiguous variant; unknown SEQRES residue raises from `parse_pdb`: `SEQRES record names unknown residue {name!r} (not one of the 20 canonical): {line!r}`) |
| `map_residues(path, mature_seq)` | pdb_chains.py:341/347 | out of range: `resolved residue {res_name} (chain {chain!r}, resSeq {res_seq}) lies outside the mature chain: position {mature_pos} is not in 1..{len(mature_seq)}`; contradiction: `… contradicts mature position {mature_pos} (mature {…}, pdb {…})` |
| `pdb_chain_for_accession(path, accession)` | pdb_records.py:37 | `no DBREF record names UNP {accession}: {path}` |

### §2.9 Committed fixture data (read from bytes)

- `data/fixtures/fasta/P45639.fasta` mature (offset 0, 36 residues): `MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR`; Cys at 1-based {2,5,16,19,20,28,33,35} (8 Cys).
- `data/fixtures/pdb/P45639.pdb` SSBOND records (chain A): (2,19), (5,28), (16,33), (20,35) — 4 bonds.
- `data/fixtures/fasta/P60615.fasta` precursor: 60+35 = 95 residues; manifest offset 21 → mature 74 (mature = `IVCHTTATSPISAVTCPPGENLCYRKMWCDAFCSSRGKV` + `ELGCAATCPSKKPYEEVTCCSTDKCNPHPKQRPG`, 74).
- `data/fixtures/structures/1YI7.pdb`: *Clostridium* xylosidase, 4×542-residue chains, carries MSE in SEQRES; DBREF names Q97DM1 (issue-4 permanent negative, `tests/test_invariants_structure_panel.py:218–251`).
- `data/fixtures/structures/2QC1.pdb` + `P60616.fasta`: DEC-k isoform case.
- `data/fixtures/panel.tsv` (4 rows), `disulfides.tsv` (21 UniProt FT DISULFID rows), `manifest.json` (fixtures/annotations/structures arrays, SHA256-pinned).
- `tests/test_fixtures.py` pins: `test_manifest_covers_all_fixture_paths`, `test_manifest_sha256_matches_files`, `test_pdb_seqres_matches_fasta_at_offset` — committed fixture bytes are a verified contract.

### §2.10 Existing mutation-adjacent conventions (from green tests)

- `tests/test_pipeline.py` docstring: "Synthetic breach data is test-local (`tmp_path`); committed fixtures are read-only and never modified (DEC-a)."
- `tests/test_invariants_pdb_chains.py` provides test-local fixed-column record builders `_seqres/_atom/_dbref/_write(tmp_path, …)`.
- `test_make_ci_green` idiom (seams M/Q): subprocess `compileall` + `pytest --collect-only`/run of the new files, this-suite-excluded to avoid recursion (`tests/test_invariants_disulfide_panel.py:158–183`, `tests/test_invariants_structure_panel.py:383–400`).
- Independent expected values: verbatim committed bytes, findings literals, test-local scans — "never recomputed by the module under test."

### §2.11 Blocker status (#2, #3, #4)

- #2 (composition invariants): `invariants/composition.py` + `tests/test_invariants_composition.py`/`test_invariants_panel.py` present.
- #3 (disulfides): `invariants/disulfides.py` + `invariants/pdb_records.py` + `tests/test_invariants_disulfides.py`/`test_invariants_pdb_records.py`/`test_invariants_disulfide_panel.py` present.
- #4 (structure identity/mapping): `invariants/pdb_chains.py` + `tests/test_invariants_pdb_chains.py`/`test_invariants_structure_panel.py` present.
- `specs/issue-5-progress.md` (final gate): `make ci` → **230 passed**, compile OK — all three blockers' suites green.
- No `specs/issue-3-*`/`issue-4-*` spec files exist in `specs/` (their rulings live in `decisions.md` entries `Issue: 3` / `Issue: 4`).

### §2.12 `decisions.md` inventory (13 dated entries)

DEC-a fixture layout/panel/manifest (issue 1) · DEC-b lint stdlib-only compileall (issue 1) · DEC-c packaging/pytest pythonpath/CI editable install (issue 1) · DEC-d PDB selection via UniProt cross-refs (issue 1) · DEC-e mature boundary from committed offset (issue 2) · DEC-f disulfide strict Cys/2 with partial opt-in (issue 3) · DEC-g disulfide annotation source SSBOND + FT DISULFID (issue 3) · DEC-h chain identity strict SEQRES==mature by scan (issue 4) · DEC-i SEQRES-anchored numbering bridge (issue 4) · DEC-j non-panel structures in `data/fixtures/structures/` (issue 4) · DEC-k 2QC1 = P60616 isoform, strict kept (issue 4) · DEC-l CLI orchestration contract (issue 5) · **DEC-m (2026-12-03, Issue: 6) mutation-suite `_reference_chain` scope** — verbatim: `_reference_chain(pdb_path, fasta_path, offset)` supplies the derived reference chain for **AC-1 (FASTA-truncation → `verify_chain_identity`)** and the **unmutated negative control only**; AC-3 resolves its SSBOND chain independently via `pdb_chain_for_accession(committed PDB, "P45639")` per DEC-g; both chains derived, never hard-coded (DEC-h).

### §2.13 Sandbox constraints (this analysis session)

- Bash allowlist: `ls`, `cat`, `find`, `rg`, `grep` (read-only). `python`/`git`/`pytest` invocations are denied by sandbox permissions → live test-run verification is impossible in this session; green-baseline evidence comes from `specs/issue-5-progress.md` §Implementation log (230 passed).
