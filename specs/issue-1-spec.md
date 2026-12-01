# Spec: issue-1

**Title:** Bootstrap: package, fixtures, provenance, CI
**Source:** `specs/issue-1-findings.md` §1 (GitHub issue #1, verbatim) · **Base branch:** `ai/integration`
**Blocked by:** None — can start immediately (findings.md §1, "Blocked by" section; this section gates the whole issue: **no blockers**)

## Requirements

### User Story
As a developer cloning venomtriage, I want a working package with CI, fixtures, and provenance, so that I can build the pipeline on a solid foundation.
*(verbatim — findings.md §1, "User story")*

### Acceptance Criteria
*(from findings.md §1; the light spec lists `make ci` passes twice — kept as one criterion, AC-3, with the duplicate noted)*

- [ ] AC-1: `pip install -e .` succeeds on a clean clone
- [ ] AC-2: `venomtriage --version` exits 0 and prints "0.1.0"
- [ ] AC-3: `make ci` passes (test + lint) *(stated twice in the light spec — AC-3 and AC-8 are identical)*
- [ ] AC-4: `data/fixtures/panel.tsv` has four rows (P60615, P01391, P01398, P45639)
- [ ] AC-5: 4 FASTA files and 4 PDB fixtures committed
- [ ] AC-6: `manifest.json` contains source URL, retrieval date, SHA256 for each fixture
- [ ] AC-7: `src/venomtriage/adapters/sasa.py` and `mhci.py` raise ModuleNotFoundError with install hint

### Functional Requirements
Derived from Goal + Acceptance criteria (findings.md §1):

- **FR-1 — Installable package.** Project `venomtriage` is pip-installable in editable mode from a clean clone; console script `venomtriage` is wired to `venomtriage.cli:main` (already declared in `pyproject.toml` [project.scripts], findings.md §2.3).
- **FR-2 — Version command.** `venomtriage --version` prints a string containing `0.1.0` and exits 0. Current `cli.py` prints `venomtriage 0.1.0` (findings.md §2.3) — satisfies the "prints 0.1.0" substring reading of AC-2.
- **FR-3 — CI gate.** `make ci` runs `test` + `lint` and is the single required status gate; the GitHub workflow on branches `main`/`ai/integration` invokes exactly `make ci` (findings.md §2.3, ci.yml).
- **FR-4 — Panel fixture.** `data/fixtures/panel.tsv` contains exactly four data rows for accessions **P60615, P01391, P01398, P45639** (AC-4).
- **FR-5 — Protein fixtures.** Four FASTA files and four PDB files are committed under `data/fixtures/` (AC-5), one pair per panel accession.
- **FR-6 — Provenance manifest.** `manifest.json` records, for **each** of the 8 fixture files: source URL, retrieval date, SHA256 hash (AC-6).
- **FR-7 — Adapter stubs.** `adapters/sasa.py::compute_sasa` and `adapters/mhci.py::predict_mhci` raise `ModuleNotFoundError` whose message includes an install hint (AC-7). Already implemented (findings.md §2.3) — this issue must **pin the contract with tests** so it cannot silently regress.
- **FR-8 — Toxin identity mapping.** The four named toxins in Context (α-BTX, α-CTX, κ-BTX, chlorotoxin) correspond to the four panel accessions. The mapping must be read from the fetched UniProt entries at retrieval time, **not** asserted from memory (findings.md §1 "Context"; see Risk R-4 in the Implementation Plan).

### Non-Functional Requirements
- **Performance:** `make ci` completes in well under 2 minutes; fixture validation is O(8 files × SHA256) — negligible. *(No explicit budget in the light spec; 2 min is the spec's own guardrail — > NEEDS VERIFICATION at first green CI run, recorded in progress.)*
- **Security / Provenance:** "Silent data corruption must be structurally impossible — every number must trace to a hashed input and pinned tool version" (findings.md §1, Context). Consequence: fixture hashes are committed and CI-verifiable; no fixture may be added without a manifest entry.
- **Constraint — offline CI:** "CI runs offline on committed fixtures only" (findings.md §1, Constraints). No test may perform network I/O; retrieval happens once, at implementation time, and results are committed.
- **Constraint — stdlib-only core:** runtime imports limited to the Python standard library (findings.md §1, Constraints). Dev/test tooling (pytest, setuptools) is exempt — it is not a runtime dependency.
- **Constraint — commit hygiene:** "Never commit academic-tool outputs; only fixtures + manifest" (findings.md §1, Constraints).
- **Compatibility:** Python 3.11+ (`requires-python = ">=3.11"` already set, findings.md §2.3); MIT licence (findings.md §1, Constraints — **no `LICENSE` file exists yet**, findings.md §2.1).
- **Determinism/reproducibility:** identical checkout ⇒ identical `make ci` result; no timestamps or network in test assertions.

### Out of Scope (verbatim, findings.md §1)
- Network fetch command (deferred to Phase 2+)
- Any invariant logic or report generation
- (Context section also excludes: MHC-II, B-cell epitopes, aggregation predictors, humanness, FoldX/MD, web service, DAG orchestrator)

## Technical Specification

> **Decisions consulted (Pre-Phase 3):** root `decisions.md` **exists** and carries four dated entries (all `2026-12-01`, `Issue: 1`) that are the **governing constraints** for this spec — they are not to be re-derived (AGENTS.md Rule 3):
> - **DEC-a** — *Fixture layout, panel.tsv schema, and manifest location* (`data/fixtures/fasta/{ACC}.fasta`, `data/fixtures/pdb/{ACC}.pdb`, `panel.tsv` header + one row per accession, `manifest.json` per-file `{path, source_url, retrieved, sha256}` + `pdb_id`, `.gitattributes` `eol=lf`).
> - **DEC-b** — *CI lint gate stays stdlib-only (`compileall`), no ruff/flake8*.
> - **DEC-c** — *Packaging: canonical `setuptools.build_meta` backend, pytest `pythonpath=["src"]`, editable install in CI*.
> - **DEC-d** — *PDB fixture selection strictly via UniProt cross-refs*.
>
> Every judgment call below agrees with these entries' Decision text; the plan and DoD reference them by these labels (DEC-a…DEC-d). *Reconciliation note:* the Phase-1 baseline snapshot (`findings.md` §2.1) recorded `decisions.md` as absent at capture time — accurate then, but the file was subsequently created post-Phase 6 with exactly these four entries, so the earlier "does not exist / no prior constraints apply" reading is superseded by this one.

### Current-state assessment (evidence-backed)

| # | Finding | Evidence |
|---|---------|----------|
| C-1 | `pyproject.toml` declares `build-backend = "setuptools.backends._legacy:_Backend"`. The locally installed setuptools (66.1.1) contains **no** `setuptools/backends/` module (only `build_meta.py`), so this backend string is unverifiable and at minimum non-canonical; pip isolated builds will fetch `setuptools>=68`, whose contents cannot be confirmed from this sandbox. | findings.md §2.1 (find → no `*backend*` .py files; egg-info 66.1.1), §2.3 pyproject lines 2–3. > NEEDS VERIFICATION (implementer): run `pip install -e .` red-first; normalize to `setuptools.build_meta` (works on 66.1.1 and current). |
| C-2 | `make ci` cannot pass on a clean clone as committed: `tests/test_smoke.py` imports `venomtriage` (src-layout), but there is no `conftest.py`, no `[tool.pytest.ini_options] pythonpath`, and CI never installs the package (only `pip install pytest`). | findings.md §2.1 (glob: no conftest.py), §2.3 (pyproject has no pytest section; ci.yml steps list). |
| C-3 | `make lint` compiles exactly one file (`src/venomtriage/__init__.py`) — the "lint" half of AC-3 is a near-noop. | findings.md §2.3 Makefile line 9. |
| C-4 | No `LICENSE` file and no licence metadata, despite "MIT licence" constraint. | findings.md §2.1 (ls -a), §2.3 pyproject (no `license` key). |
| C-5 | No `data/` directory: panel.tsv, FASTA/PDB fixtures, and manifest.json are all missing. | findings.md §2.1 (find data → empty). |
| C-6 | Adapter stubs already satisfy AC-7's behavior (raise `ModuleNotFoundError` with `pip install …` hints) but nothing pins that contract in tests. | findings.md §2.3 sasa.py/mhci.py; rg found no test references. |
| C-7 | CI workflow triggers already include base branch `ai/integration` and `main`; runs `make ci`. | findings.md §2.3 ci.yml lines 5–7, 20–21. |
| C-8 | `venomtriage --version` behavior exists via `python -m venomtriage.cli` (prints `venomtriage 0.1.0`, exit 0); the installed console script depends on C-1 being fixed. | findings.md §2.3 cli.py, test_smoke.py. |

### Files to Modify

| File | Change |
|------|--------|
| `pyproject.toml` | (a) `build-backend` → `setuptools.build_meta` (C-1); (b) add `license = {text = "MIT"}` and classifier `License :: OSI Approved :: MIT License` (C-4); (c) add `[tool.pytest.ini_options]` with `pythonpath = ["src"]`, `testpaths = ["tests"]` (C-2); keep `requires-python = ">=3.11"`, version `0.1.0`, `[project.scripts]` unchanged. |
| `Makefile` | `lint:` → `python -m compileall -q src tests` (whole-tree syntax gate, stdlib-only, C-3); keep `ci: test lint` and `test: python -m pytest tests/ -v`. |
| `.github/workflows/ci.yml` | Insert `- run: pip install -e .` after `pip install pytest` (before `make ci`) so AC-1 is exercised by the gate; add `- run: venomtriage --version` step (exercises the console script, AC-2). Keep triggers/permissions as-is (C-7). |
| `README.md` | Quickstart (install, `venomtriage --version`, `make ci`), fixture layout + provenance policy (hashes in `data/fixtures/manifest.json`, offline-CI rule), panel.tsv + manifest.json schema docs. |

### Files to Create

| File | Purpose |
|------|---------|
| `LICENSE` | MIT licence text (constraint "MIT licence"). Copyright holder: repo owner — GitHub `Gasta88` (findings.md §1 source URL) / filesystem user `francescogastaldello` (findings.md §2.1); use "Copyright (c) 2026 Francesco Gastaldello". |
| `data/fixtures/panel.tsv` | 1 header + exactly 4 data rows (AC-4). Schema below (DEC-a). |
| `data/fixtures/fasta/P60615.fasta`, `P01391.fasta`, `P01398.fasta`, `P45639.fasta` | Canonical UniProt FASTA per accession, fetched once at implementation time (AC-5). |
| `data/fixtures/pdb/P60615.pdb`, `P01391.pdb`, `P01398.pdb`, `P45639.pdb` | PDB entries resolved **from each UniProt entry's PDB cross-refs** (DEC-d — no hand-picked PDB IDs), canonical mmCIF→PDB download from RCSB (AC-5). |
| `data/fixtures/manifest.json` | Provenance for all 8 files: source URL, retrieval date, SHA256 (AC-6). Schema below. |
| `.gitattributes` | `*.fasta text eol=lf`, `*.pdb text eol=lf`, `*.tsv text eol=lf`, `*.json text eol=lf` — prevents line-ending churn invalidating committed SHA256s (Risk R-5). |
| `tests/test_fixtures.py` | Seam-D contract tests: panel rows, manifest completeness, SHA256 recompute, FASTA/PDB sanity (see Test Strategy). |
| `tests/test_adapters.py` | Seam-C contract tests: stubs raise `ModuleNotFoundError` with install hint (pins C-6). |

### API Contracts

#### CLI — `venomtriage --version` (process boundary)
- **Request:** argv `["--version"]`.
- **Response:** exit code `0`; stdout `venomtriage 0.1.0\n` (must contain the literal `0.1.0`, AC-2).
- **No args / unknown flag:** exit `1`; stdout `Usage: venomtriage [--version] <command>` (current behavior, pinned by tests — findings.md §2.3 cli.py).

#### Python API — `import venomtriage`
- `venomtriage.__version__ == "0.1.0"` (str). Single source of truth for the CLI banner.

#### Python API — `venomtriage.adapters.sasa.compute_sasa(*args, **kwargs) -> NoReturn`
- **Always raises** `ModuleNotFoundError` with message containing `"pip install"` (install hint; current message: `FreeSASA/Biopython not installed. Install with: pip install venomtriage[structure]`).

#### Python API — `venomtriage.adapters.mhci.predict_mhci(*args, **kwargs) -> NoReturn`
- **Always raises** `ModuleNotFoundError` with message containing `"pip install"` (current message: `MHCflurry not installed. Install with: pip install venomtriage[mhci]`).
- Note: the hinted extras `[structure]`/`[mhci]` are **not** defined in `pyproject.toml` in this issue — they are forward-looking install hints (network adapters are Phase 2+, out of scope). Deliberate; see DEC-c note in plan.

#### Data contract — `data/fixtures/panel.tsv` (TSV, UTF-8, LF, header + 4 rows)
| Column | Type | Example |
|--------|------|---------|
| `accession` | UniProt accession, regex `^P\d{5}$` | `P60615` |
| `protein_name` | str, read from fetched UniProt entry (FR-8) | *(from entry, not memory)* |
| `organism` | str, from fetched UniProt entry | *(from entry)* |
| `fasta_path` | repo-relative path | `data/fixtures/fasta/P60615.fasta` |
| `pdb_path` | repo-relative path | `data/fixtures/pdb/P60615.pdb` |

#### Data contract — `data/fixtures/manifest.json`
```json
{
  "schema_version": "1",
  "generated": "YYYY-MM-DD",
  "fixtures": [
    {
      "accession": "P60615",
      "fasta": {
        "path": "data/fixtures/fasta/P60615.fasta",
        "source_url": "https://rest.uniprot.org/uniprotkb/P60615.fasta",
        "retrieved": "YYYY-MM-DD",
        "sha256": "<64-hex of committed file bytes>"
      },
      "pdb": {
        "path": "data/fixtures/pdb/P60615.pdb",
        "pdb_id": "XXXX",
        "source_url": "https://files.rcsb.org/download/XXXX.pdb",
        "retrieved": "YYYY-MM-DD",
        "sha256": "<64-hex of committed file bytes>"
      }
    }
  ]
}
```
Invariants (enforced by `tests/test_fixtures.py`): exactly 4 entries; accession set == {P60615, P01391, P01398, P45639}; every `path` exists; `sha256` == `hashlib.sha256(file_bytes).hexdigest()`; every `source_url` is https; `retrieved`/`generated` are ISO-8601 dates. Endpoint URLs are the documented public REST endpoints of UniProt/RCSB — actual response content verified at retrieval time (Risk R-1).

### Database Changes
- **None.** No table, no migration. (Data contracts above are flat files.)

### External Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| setuptools | build-system only, `>=68.0` as pinned; backend normalized to `setuptools.build_meta` | packaging (AC-1) |
| pytest | dev/CI only (installed in ci.yml) | `make test` |
| *(runtime)* | **none — stdlib only** | Constraint: "core must remain stdlib-only" (findings.md §1) |
| Network (one-off, implementation time only) | UniProt REST (`rest.uniprot.org`), RCSB files (`files.rcsb.org`) | fetching the 8 fixture files + manifest provenance; **never** during CI (offline constraint) |

## Implementation Plan

**Blocked by:** None (findings.md §1). The whole issue is ready to start.

Tracer-bullet slices — each is complete through its layers and verifiable alone. **File sets are pairwise disjoint** across S1/S2/S3, so the dispatcher may run those three in parallel (wave 1); S4 and S5 follow sequentially.

| # | Sub-task | Complexity (1–5) | Depends On | Files |
|---|----------|------------------|------------|-------|
| S1 | **Installable package + licence + test importability.** Red: run `pip install -e .` (expect failure or non-canonical backend, C-1) and `python -m pytest tests/test_smoke.py` (expect import failure, C-2). Green: normalize `build-backend` to `setuptools.build_meta`; add MIT `license` metadata + classifier; add `[tool.pytest.ini_options] pythonpath=["src"], testpaths=["tests"]`; create `LICENSE`. Verify: `pip install -e . && venomtriage --version` → exit 0, prints `0.1.0`; `python -m pytest tests/` green **without** install. (AC-1, AC-2, AC-4-licence-constraint; C-1, C-2, C-4, C-8) | 2 | — | `pyproject.toml`, `LICENSE` |
| S2 | **Protein fixtures + manifest + panel + data-contract tests.** Fetch once (implementation-time network only): for each of P60615, P01391, P01398, P45639 — UniProt canonical FASTA (`https://rest.uniprot.org/uniprotkb/{ACC}.fasta`), entry JSON for name/organism/PDB-xrefs, and the PDB file from the entry's own cross-ref (`https://files.rcsb.org/download/{PDBID}.pdb`, DEC-d). Write `panel.tsv` (schema above; values from fetched entries, FR-8), `manifest.json` with real retrieval dates + SHA256 of committed bytes, `.gitattributes` (eol=lf). Write `tests/test_fixtures.py` **first** (red: files absent). Verify: `python -m pytest tests/test_fixtures.py -v` green offline. (AC-4, AC-5, AC-6) | 3 | — | `data/fixtures/panel.tsv`, `data/fixtures/fasta/P60615.fasta`, `data/fixtures/fasta/P01391.fasta`, `data/fixtures/fasta/P01398.fasta`, `data/fixtures/fasta/P45639.fasta`, `data/fixtures/pdb/P60615.pdb`, `data/fixtures/pdb/P01391.pdb`, `data/fixtures/pdb/P01398.pdb`, `data/fixtures/pdb/P45639.pdb`, `data/fixtures/manifest.json`, `.gitattributes`, `tests/test_fixtures.py` |
| S3 | **Adapter stub contract tests.** Write `tests/test_adapters.py` pinning C-6: both stubs raise `ModuleNotFoundError`, message contains `pip install`. Red→green against existing stubs (no `src/` change expected; if a stub deviates, fix the stub, not the test). Verify: `python -m pytest tests/test_adapters.py -v` green. (AC-7) | 1 | — | `tests/test_adapters.py` |
| S4 | **CI gate hardening.** `make lint` → `python -m compileall -q src tests` (C-3); ci.yml: add `pip install -e .` + `venomtriage --version` steps before `make ci` (C-2, C-8). Verify: `make ci` green locally end-to-end (test+lint, offline); workflow YAML parses (actionlint if available, else read-check). (AC-3; gate for all other ACs) | 2 | S1, S2, S3 | `Makefile`, `.github/workflows/ci.yml` |
| S5 | **Docs.** README: quickstart (`pip install -e .`, `venomtriage --version`, `make ci`), fixture layout, manifest/panel schemas, provenance policy (offline CI, hashes, "never commit tool outputs"), licence note. Verify: commands in README match files as committed; `make ci` still green. | 1 | S1, S2, S3, S4 | `README.md` |

**Suggested commands:** `/implement-spec 1 --max-parallel 3` runs wave 1 = {S1, S2, S3} (disjoint files), then S4, then S5. `/implement-loop`/`/letsgo` stay sequential.
**Decisions — reconcile against existing `decisions.md` post-Phase 6:** root `decisions.md` already contains four 2026-12-01 entries (`Issue: 1`) covering **DEC-a** panel.tsv schema + fixture layout + manifest path; **DEC-b** lint stays stdlib-only (`compileall`), no ruff; **DEC-c** pytest `pythonpath=["src"]` + CI editable install + backend normalization; **DEC-d** PDB selection strictly via UniProt cross-refs. The post-Phase-6 step is to **confirm those existing entries cover DEC-a…DEC-d and append only any gap** — the spec's approach already matches every entry's Decision text, so no gap is expected; do **not** duplicate already-recorded rulings.

### Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| R-1: Implementer sandbox lacks network → fixture fetch impossible | Medium | S2 is the only network-touching slice and it is isolated; if blocked, log in `progress.md` `## Errors` and mark issue **Blocked** (Foundry contract). **Never fabricate fixtures or hashes** — AC-5/AC-6 are unfakeable by construction (tests recompute SHA256 from committed bytes). |
| R-2: Current `build-backend` string may actually work under `setuptools>=68` (isolated build) | Low | Red-first check in S1; normalizing to `setuptools.build_meta` is harmless either way (exists in every setuptools version; C-1 evidence: absent locally). |
| R-3: Accession→toxin-name mapping asserted from memory (spec author cannot verify UniProt offline) | Medium | FR-8: `protein_name`/`organism` columns are read from the fetched UniProt JSON at implementation time; tests assert accession set + self-consistency only, never names from this spec. |
| R-4: An accession has zero or many PDB cross-refs | Low-Med | Pick the first-listed experimental entry in the UniProt entry's PDB xrefs (deterministic rule, DEC-d); record `pdb_id` + URL in manifest. Zero xrefs → escalate via three-option protocol, do not invent an ID. |
| R-5: Git/editor line-ending normalization changes fixture bytes → committed SHA256s break | Low | `.gitattributes` (`eol=lf`) created in S2; `tests/test_fixtures.py` recomputes hashes on every `make ci`, so any drift fails loudly. |
| R-6: `make ci` passes locally but not in CI (env drift) | Low | CI pins python `"3.11"` (already, ci.yml line 19); lint/test use stdlib + pytest only; no network steps in `make ci` itself. |

## Test Strategy

### Test Command
```bash
make ci                                   # full gate: python -m pytest tests/ -v  +  python -m compileall -q src tests
python -m pytest tests/test_fixtures.py -v   # focused (S2)
python -m pytest tests/test_adapters.py -v   # focused (S3)
pip install -e . && venomtriage --version    # packaging boundary (S1/AC-1, AC-2)
```
All pytest commands run **offline** (constraint: CI runs offline on committed fixtures only).

### Seams
| Seam (public boundary under test) | Catches | Misses |
|-----------------------------------|---------|--------|
| **A — CLI process**: `venomtriage --version` / `python -m venomtriage.cli` (subprocess, exit code + stdout) | version-string/exit-code regressions, console-script wiring breakage | internals of `cli.py` |
| **B — Package import API**: `import venomtriage` → `__version__` | metadata drift between package and CLI banner | runtime behavior |
| **C — Adapter public functions**: `compute_sasa(...)`, `predict_mhci(...)` | stub-contract violation (returning silently instead of raising; hint removed) | real backends (deliberately absent) |
| **D — Committed data contract**: `data/fixtures/panel.tsv`, `data/fixtures/manifest.json`, the 8 fixture files | provenance corruption, missing/extra fixtures, hash mismatch, wrong accession set, schema drift | upstream database changes (intentionally frozen) |
| **E — `make ci` gate**: Makefile targets as invoked by CI | gate breakage, lint bypass, test collection issues | GitHub-runner-specific failures |
| **F — Editable install boundary**: `pip install -e .` from a clean checkout | packaging breakage (backend, discovery, metadata) | wheel/sdist publishing |

Tests live at these seams only; the implementer works red-green and may not test internals.

### Unit Tests
- [ ] `test_sasa_stub_raises_modulenotfound` — calling `compute_sasa()` raises `ModuleNotFoundError`; message contains `"pip install"` — seam: **C** (expected behavior: AC-7 literal; hint substring from AC-7 "install hint")
- [ ] `test_mhci_stub_raises_modulenotfound` — same for `predict_mhci()` — seam: **C** (AC-7)
- [ ] `test_panel_has_exact_four_accessions` — `panel.tsv` has exactly 4 data rows; accession set == `{P60615, P01391, P01398, P45639}` — seam: **D** (expected set: AC-4 literal, findings.md §1)
- [ ] `test_manifest_covers_all_fixture_paths` — every `fixtures[].fasta.path` and `.pdb.path` exists; all 8 manifest paths present; no fixture file on disk lacks a manifest entry — seam: **D** (AC-5 × AC-6 cross-check)
- [ ] `test_manifest_sha256_matches_files` — for each of 8 files, `hashlib.sha256(bytes).hexdigest()` == manifest `sha256` — seam: **D** (expected values: manifest literals committed at retrieval time; recomputation is the independent integrity check, not a re-derivation)
- [ ] `test_manifest_fields_wellformed` — every entry has https `source_url`, ISO-8601 `retrieved`, 64-hex `sha256`, non-empty `pdb_id` — seam: **D** (schema in Technical Specification)
- [ ] `test_version_attribute` — `venomtriage.__version__ == "0.1.0"` — seam: **B** (AC-2 literal; already in `tests/test_smoke.py`, kept)

### Integration Tests
- [ ] `test_cli_version_subprocess` — `python -m venomtriage.cli --version` → returncode 0, stdout contains `0.1.0` — seam: **A** (AC-2; already in `tests/test_smoke.py`, kept)
- [ ] `test_fasta_files_selfconsistent` — each `data/fixtures/fasta/{ACC}.fasta` starts with `>` header containing `{ACC}` and has ≥1 sequence line — seam: **D** (expected accessions: AC-4 literals)
- [ ] `test_pdb_files_nonempty_with_atom_records` — each `data/fixtures/pdb/{ACC}.pdb` contains ≥1 line starting `ATOM` — seam: **D** (PDB format convention, documented; catches truncated/HTML-error-page commits)
- [ ] `make test` runs the full suite green with no network and no install (via `pythonpath=["src"]`) — seam: **E** (C-2 fix verification)

### E2E Scenarios
- [ ] Clean-clone scenario (encoded in ci.yml, verified by first green CI run on `ai/integration`): checkout → `pip install -e .` → `venomtriage --version` prints `0.1.0`, exit 0 → `make ci` green — seams: **F → A → E** (AC-1, AC-2, AC-3 end-to-end)

### Edge Cases
- [ ] `test_cli_no_args_exits_one` — bare `venomtriage`/`python -m venomtriage.cli` → exit 1, stdout starts `Usage:` — seam: **A** (behavior pinned from current `cli.py`, findings.md §2.3 — recorded in this spec as the contract)
- [ ] `test_panel_no_extra_rows` — row count assertion is exact (`== 4`), so a 5th row fails — seam: **D** (AC-4 "four rows")
- [ ] `test_manifest_no_dangling_paths` — a manifest path pointing to a missing file fails `test_manifest_covers_all_fixture_paths` — seam: **D** (provenance invariant, Context "silent data corruption structurally impossible")
- [ ] Hash drift after checkout (CRLF platforms) — caught by `test_manifest_sha256_matches_files`; prevented by `.gitattributes` — seam: **D** (Risk R-5)

**Independence note:** every expected value above comes from an independent source — AC literals (accessions, `0.1.0`, counts), the manifest literals written at retrieval time (hashes), the PDB/FASTA format conventions, or the current-code behavior frozen by this spec. No expected value is computed by re-running the code under test.

## Definition of Done

- [ ] **All acceptance criteria satisfied** — AC-1 (S1/F), AC-2 (S1/A), AC-3 (S4/E), AC-4 (S2/D), AC-5 (S2/D), AC-6 (S2/D), AC-7 (S3/C); evidence = green `make ci` on `ai/integration` + one clean-clone `pip install -e .` run.
- [ ] **Unit test coverage ≥ 80% for changed files** — changed *code* files are `src/venomtriage/*` (untouched or stub-level) + new tests; seams A/B/C exercise every executable line of `cli.py`, `__init__.py`, `adapters/sasa.py`, `adapters/mhci.py` → 100% of runtime code reachable by tests. Measure with `pytest --cov=src/venomtriage` (pytest-cov is a **dev-env** tool; stdlib-only runtime constraint unaffected). Data/config files (`panel.tsv`, `manifest.json`, `pyproject.toml`, Makefile, ci.yml) are not coverage-eligible — their gates are seams D/E/F.
- [ ] **Integration tests passing in CI** — the `ci` workflow (findings.md §2.3) is the required gate on `main`/`ai/integration`; first push must show it green with the S4 steps (`pip install -e .`, `venomtriage --version`, `make ci`).
- [ ] **API documentation updated** — README (S5) documents: install/quickstart, `venomtriage --version` contract, panel.tsv + manifest.json schemas, fixture layout, provenance/offline policy, MIT licence.
- [ ] **No performance regressions** — `make ci` wall time < 2 min on the runner (baseline: this issue *is* the baseline; record first green run's duration in `progress.md`).
- [ ] **Code review approved** — `/review-code` or human review; spec-fidelity reviewer checks each DoD box against the spec, not against convenience.
- [ ] **Provenance audit passed** — spot-check 2 of 8 fixture `source_url`s still resolve to content whose SHA256 matches the manifest (one-time, implementation-time; failure ⇒ re-retrieve + re-hash + update manifest, never edit hashes alone).
- [ ] **Cross-issue decisions recorded** — confirm the four existing 2026-12-01 `decisions.md` entries (`Issue: 1`) cover DEC-a…DEC-d; append only any gap (dated-block format), never duplicate existing rulings; noted in `progress.md`.

> Gate (AGENTS.md Rule 6): do not declare complete until every box above is checked with evidence in `issue-1-progress.md`.

