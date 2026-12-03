# Spec: issue-5

**Title:** CLI entry points
**Source:** `specs/issue-5-findings.md` §1 (GitHub issue #5, verbatim)
**Blocked by:** #2, #3, #4 *(findings.md §1, "Blocked by" section — this section gates the whole issue. **Blocker status: SATISFIED** — all three invariant families are implemented in the baseline and green-tested: composition (`src/venomtriage/invariants/composition.py`, `tests/test_invariants_panel.py`), disulfides (`disulfides.py` + `pdb_records.py`, `tests/test_invariants_disulfide_panel.py`), PDB chains (`pdb_chains.py`, `tests/test_invariants_structure_panel.py`) — findings.md §2.6–§2.10. This issue may start immediately.)*

## Requirements

### User Story
As a user, I want CLI commands to run the pipeline end-to-end, so that I can execute validation and report generation from the command line.
*(verbatim — findings.md §1, "User story")*

### Acceptance Criteria
*(from findings.md §1, verbatim; IDs assigned for traceability)*

- [ ] **AC-1:** `venomtriage validate --panel data/fixtures/panel.tsv` runs composition, disulfide, and PDB invariants; exits 0 if all pass, 1 with specific errors if any fail
- [ ] **AC-2:** `venomtriage run --offline --panel data/fixtures/panel.tsv --out out/` executes validate pipeline; report generation is stubbed
- [ ] **AC-3:** `venomtriage fetch --panel data/fixtures/panel.tsv` is a stub (no network, prints message)
- [ ] **AC-4:** `venomtriage --version` exits 0

### Functional Requirements
Derived from Goal + Acceptance criteria + Context (findings.md §1):

- **FR-1 — Subcommand surface.** `venomtriage` gains three subcommands — `validate`, `run`, `fetch` — each accepting `--panel <path>`, wired via stdlib `argparse` into the existing console entry point `venomtriage = venomtriage.cli:main` (findings.md §2.3; no packaging change needed). `--version` keeps printing `venomtriage 0.1.0` and exiting 0 (AC-4).
- **FR-2 — `validate` runs all three invariant families.** For every row of the panel TSV (DEC-a schema, consumed not re-derived), run: (a) **composition** — `parse_fasta → resolve_mature(precursor, manifest pdb_to_unp_offset) → composition → check_composition → validate_composition_table` (issue-2 pipeline, findings.md §2.10); (b) **disulfides** — `pdb_chain_for_accession → parse_pdb_ssbonds → validate_disulfides(mature, bonds)` strict default `allow_partial=False` (DEC-f: "every `validate_disulfides` caller"; panel SSBOND data is fully annotated, findings.md §2.10, so strict passes); (c) **PDB chains** — `select_toxin_chain → verify_chain_identity → map_residues` (DEC-h/DEC-i; findings.md §2.10). Paths in panel rows are repo-root-relative (findings.md §2.8); the orchestrator takes an explicit `repo_root`.
- **FR-3 — Exit-code contract.** `validate`: 0 when every family passes for every row, 1 when any check fails (AC-1). `run`: same semantics as validate (report is stubbed, cannot fail, AC-2). `fetch`: 0 (stub always succeeds, AC-3). No args: 1 with usage on **stdout** (existing contract, `tests/test_smoke.py::test_cli_no_args_exits_one`, findings.md §2.9 — must survive the refactor). Invalid flag/subcommand: argparse standard exit 2 (usage on stderr) — new documented behavior; no existing test pins it (findings.md §2.9 lists only no-args and `--version`).
- **FR-4 — Specific errors.** Each failure prints one line naming the **accession**, the **family** (`composition` / `disulfides` / `pdb-chains`), and the underlying `InvariantError` message (e.g. `validate: ERROR — P60615: composition: unknown residue 'X' …`). All failures across all rows/families are collected and reported, not just the first (AC-1 "errors" plural; design decision D-1 below).
- **FR-5 — `run` orchestrates validate → report(stub).** `run` executes the FR-2 pipeline; on pass it prints a stub-report notice naming the `--out` directory and **writes no files** (report file generation is out of scope, findings.md §1); on validate failure it reports the errors and exits 1 without reaching the report step.
- **FR-6 — `run` is offline and deterministic.** `--offline` is an accepted flag; `run` performs no network I/O by construction (only `fetch` may touch network, and it is a stub — findings.md §1 Constraints). Identical checkout ⇒ identical stdout (no timestamps, no randomness; iteration in panel-row order).
- **FR-7 — `fetch` is a stub.** Prints a message stating it performed no network access and that the real implementation is deferred to Phase 2+ (findings.md §1 Goal/Constraints); imports nothing network-related; exits 0 (AC-3).
- **FR-8 — Unresolved residue positions are reported, never fatal.** `map_residues` gaps (`ResidueMap.unresolved`) surface as `NOTE` lines and do **not** affect the exit code — DEC-i: "all positions unresolved — reported, not raised"; the repo's tests deliberately do not pin `unresolved == ()` for the four panel fixtures (findings.md §2.10), so the CLI must not either.
- **FR-9 — Empty panel is an error.** A panel with a header but zero data rows fails with a specific error (exit 1), never silently passes — provenance policy: "Silent data corruption must be structurally impossible" (README, findings.md §2.12); design decision D-2 below.
- **FR-10 — Missing panel file is a specific error.** `--panel <nonexistent>` prints the offending path and exits 1 (validate/run) — never a traceback.
- **FR-11 — Stdlib-only.** CLI + orchestrator import only stdlib (`argparse`, `sys`, `pathlib`, `json`) plus `venomtriage.*` (findings.md §1 Foundry fit "stdlib-only"; §2.3 no third-party runtime deps).

### Non-Functional Requirements
- **Performance:** `make ci` must stay well under its 2-minute guardrail; the panel is 4 accessions × 3 families of pure in-memory checks (issue-2 baseline measured 0.605s, `specs/issue-2-progress.md`). > NEEDS VERIFICATION: re-time `make ci` after this issue's tests land (budget: still < 2 min).
- **Security / hermeticity:** no network calls in CI (findings.md §1 Constraint); `fetch` stub must not open sockets — enforced by code review + the fact that no network import exists in the stub's module set (findings.md §2.1: current `cli.py` imports only `venomtriage`).
- **Determinism/reproducibility:** identical checkout ⇒ identical output and exit codes; error/NOTE ordering is panel-row order × fixed family order.
- **Compatibility:** Python 3.11+ (`requires-python = ">=3.11"`, findings.md §2.3); `StrEnum`/argparse usage must stay 3.11-safe.
- **Regression safety:** the two pinned CLI contracts — `--version` → rc 0 + `0.1.0` in stdout, and no-args → rc 1 + stdout `startswith("Usage:")` (findings.md §2.9) — must hold unchanged.
- **Error type discipline:** invariant breaches are `venomtriage.errors.InvariantError` (findings.md §2.7); the CLI catches exactly that class (plus `FileNotFoundError` for missing fixture files → error line per FR-10 analogue) and never swallows other exceptions into exit 1 silently.

### Out of Scope (verbatim, findings.md §1)
- Report file generation (separate slice)
- Network fetch implementation

## Technical Specification

> **Decisions consulted (pre-Phase-3 pass over root `decisions.md`, full read — findings.md §2.11):** eleven dated entries; the following **apply** to this issue:
> - **DEC-a** — *Fixture layout, panel.tsv schema, manifest location.* **BINDING** ("all later issues that consume the panel"). The CLI consumes `panel.tsv` (header `accession protein_name organism fasta_path pdb_path`, findings.md §2.8) and `manifest.json` `pdb_to_unp_offset`; it must **not** re-derive either schema and must add no fixture.
> - **DEC-c** — *Packaging: `setuptools.build_meta`, pytest `pythonpath=["src"]`, editable install in CI.* **BINDING** ("every later test-adding issue"). Console script already wired to `venomtriage.cli:main` (findings.md §2.3); new subprocess tests reuse the `PYTHONPATH=<repo>/src` env-injection idiom from `tests/test_smoke.py` (findings.md §2.9); CI already runs `venomtriage --version` before `make ci` (findings.md §2.5). **No pyproject/CI change.**
> - **DEC-e** — *Mature-chain boundary from committed annotation.* **BINDING** ("every later invariant slice that resolves precursor→mature"). `validate` uses `resolve_mature(precursor, manifest pdb_to_unp_offset)` — consumed, not re-derived (findings.md §2.10).
> - **DEC-f** — *Disulfide strict Cys/2 with explicit partial opt-in.* **BINDING** ("every `validate_disulfides` caller"). The CLI is a caller → **strict default** (`allow_partial=False`); safe because the committed SSBOND route classifies all four panel entries `annotated` (findings.md §2.10). No opt-in flag is exposed in this slice (YAGNI; the report slice can add one).
> - **DEC-g** — *Disulfide annotation source: committed PDB SSBOND now.* **BINDING** for the disulfide family's bond source: `parse_pdb_ssbonds(pdb, pdb_chain_for_accession(pdb, acc))` — offline, committed bytes.
> - **DEC-h** — *Chain identity strict SEQRES==mature via scan.* **BINDING** ("every later issue that selects or trusts a PDB chain … must consume `select_toxin_chain`/`verify_chain_identity` rather than hard-coded chain letters"). The PDB family calls exactly these.
> - **DEC-i** — *Residue numbering bridge SEQRES-anchored; unresolved reported, not raised.* **BINDING** → FR-8: `map_residues` gaps are NOTE lines, never exit-code failures.
> - **DEC-b** — *CI lint stays stdlib-only `compileall`.* **Followed, not extended**: new `src/`+`tests/` files are byte-compiled by the existing gate; no linter added.
> - **DEC-d / DEC-j / DEC-k** — **Indirect, no conflict**: consumed via `pdb_chain_for_accession` / test-level rulings; the CLI is panel-driven and never touches `data/fixtures/structures/` (1YI7/2QC1 stay permanent *test* negatives — they are deliberately **not** panel rows, so `validate` on the committed panel passes; findings.md §2.8 panel contents).

### Current-state assessment (evidence-backed)

| # | Finding | Evidence |
|---|---------|----------|
| C-1 | **CLI is a hand-rolled two-branch script.** `cli.py` (16 lines) handles only `--version` and a usage fallback; no argparse, no subcommands, no `validate`/`run`/`fetch` anywhere in `src/`. | findings.md §2.1 (verbatim file), §2.10 (`grep argparse\|subparsers\|add_parser` in `src/` → 0 files). |
| C-2 | **Console entry point already exists.** `pyproject.toml` `[project.scripts] venomtriage = "venomtriage.cli:main"`; CI installs editable and runs `venomtriage --version`. | findings.md §2.3, §2.5. |
| C-3 | **All three invariant families are implemented and green-tested**, but the panel-wide orchestration exists **only inside test files** (`_run_pipeline` helpers), not in `src/`. A production caller must be built. | findings.md §2.6–§2.10. |
| C-4 | **`pdb_chains` symbols are not re-exported** by `invariants/__init__.py`; the established import idiom for them is the module path `venomtriage.invariants.pdb_chains` (used by `tests/test_invariants_structure_panel.py`). | findings.md §2.6 (verbatim `__all__`), §2.10. |
| C-5 | **Two pinned CLI contracts to preserve:** `--version` → rc 0, `0.1.0` in stdout; no-args → rc 1, stdout starts `Usage:`. Subprocess tests inject `PYTHONPATH=<repo>/src` because pytest's `pythonpath` ini does not reach subprocess children. | findings.md §2.9 (`tests/test_smoke.py` verbatim analysis). |
| C-6 | **Panel fixture data passes all three families** (per the green panel tests): mature lengths 74/71/66/36; Cys 10/10/10/8; SSBOND bonds 5/5/5/4; `interchain_bonds == ()`; `unpaired_cys == ()`; confidence `annotated`; chain selection + mapping no-raise for all four. | findings.md §2.10 (literals from `tests/test_invariants_panel.py` / `test_invariants_disulfide_panel.py` / `test_invariants_structure_panel.py`). |
| C-7 | **Panel PDBs' `unresolved` counts are NOT pinned anywhere** — the tests assert the numbering∪unresolved partition but never `unresolved == ()` for panel fixtures (only for 2QC1). The CLI therefore must not fail on unresolved positions (FR-8/DEC-i), and their exact values are unknown until a red-first run. | findings.md §2.10 (verified by reading `test_invariants_structure_panel.py` lines 338–381). > NEEDS VERIFICATION: record actual per-accession unresolved counts in `progress.md` during implementation (S3). |
| C-8 | **README documents the invariant API but has no CLI command reference** beyond `--version` in Quickstart; DoD "API documentation updated" means adding a Commands section. | findings.md §2.12 (README read, 333 lines). |
| C-9 | **Seam letters A–Q are taken** by issues 1–4 specs/tests; this spec's seams start at **R**. | findings.md §2.12 (grep over `specs/` + test docstrings). |

### Design decisions taken in this spec (grounded, no invention)

- **D-1 — Collect-all, report-per-line** (FR-4): `validate` runs every (row × family) cell and reports all failures. Rationale: AC-1 says "specific errors" (plural); CI users need the full breach list in one run; each family's engine raises per accession, so the orchestrator catches `InvariantError` per cell and continues. Alternative (fail-fast) rejected: hides downstream errors, forces repeated runs.
- **D-2 — Empty panel fails** (FR-9): zero data rows ⇒ error, exit 1. Rationale: a vacuous PASS is the silent-corruption antipattern the repo's own provenance policy forbids (findings.md §2.12). Alternative (vacuous pass) rejected.
- **D-3 — `--out` is declarative in this slice** (FR-5): `run` requires `--out <dir>`, echoes it in the stub message, and **creates nothing, writes nothing**. Rationale: "Report file generation (separate slice)" (findings.md §1 Out of scope) — creating the directory would pre-implement half the next slice's contract (does it nest per-accession files? unknown) and force cleanup in every test. Alternative (`mkdir -p` only) rejected: side effect without a consumer.
- **D-4 — `repo_root` is an explicit parameter** of `validate_panel`; the CLI passes `Path.cwd()`. Rationale: panel paths are repo-root-relative (findings.md §2.8, DEC-a), CI/Makefile run from repo root (findings.md §2.4/§2.5), and an explicit root keeps the pure function testable against `tmp_path` panels. Alternative (derive root from the panel file's grandparent) rejected: breaks for any panel outside the committed layout.
- **D-5 — New module `src/venomtriage/pipeline.py` owns orchestration; `cli.py` owns parsing/exit codes.** Rationale: mirrors the repo's separation (invariants = pure checks, findings.md §2.6; cli = thin entry, §2.1) and gives tests an in-process seam (S) below the process seam (R).

### Files to Modify

| File | Change |
|------|--------|
| `src/venomtriage/cli.py` | Replace hand-rolled argv check with `argparse`: root parser `prog="venomtriage"`, `--version` via `action="version"` (prints `venomtriage 0.1.0`, exit 0 — preserves C-5), subparsers `validate` / `run` / `fetch`; `main(argv=None) -> int` returning exit codes (setuptools console-script + `python -m` semantics); no-args/missing subcommand → print `Usage: venomtriage [--version] <command>` to stdout, return 1 (preserve C-5 exactly); dispatch to `pipeline.validate_panel`; report stub message inline (D-3); fetch stub message inline (FR-7). |
| `README.md` | Add a **Commands** section documenting `validate` / `run` / `fetch` / `--version`: flags, exit-code table (0/1/2), output line formats (`validate: PASS …`, `validate: ERROR — {acc}: {family}: {detail}`, `validate: NOTE …`, stub messages), offline guarantees; update the Layout tree with `pipeline.py` and the new test files (C-8). |

### Files to Create

| File | Purpose |
|------|---------|
| `src/venomtriage/pipeline.py` | Panel-wide orchestration: `ValidationResult` NamedTuple (`checked`, `errors`, `notes` — all `list[str]`/int), `validate_panel(panel_path, repo_root) -> ValidationResult` running the three families per row (FR-2), collecting all errors (D-1), NOTE lines for `map_residues` unresolved positions (FR-8/DEC-i), empty-panel error (D-2), per-row missing-file errors. Imports: `venomtriage.invariants` public API + `venomtriage.invariants.pdb_chains` module path (C-4 idiom) + `json`/`pathlib` only. |
| `tests/test_pipeline.py` | Seam **S**: `validate_panel` contract — committed panel passes (expected literals from C-6), synthetic broken-fixture panels (via `tmp_path`, test-local data, never committed fixtures) trigger per-family error strings, empty panel errors, unresolved→NOTE not error. |
| `tests/test_cli_validate.py` | Seam **R**: `python -m venomtriage.cli validate --panel …` — rc 0 + PASS line on committed panel; rc 1 + specific `ERROR — {acc}: {family}:` line on a broken tmp panel; rc 1 + path-named error for missing panel (FR-10). |
| `tests/test_cli_run.py` | Seam **R**: `run --offline --panel … --out …` — rc 0, validate PASS line + stub message naming out dir, **no files created** (assert out dir does not exist); rc 1 on broken panel with stub message absent. |
| `tests/test_cli_fetch.py` | Seam **R**: `fetch --panel …` — rc 0, stub message, no-network (message asserts stub semantics; module imports contain no network stdlib — grep-style assertion); `--version` and no-args regression pairs (C-5). |

**Not modified:** `pyproject.toml` (entry point already correct, C-2), `Makefile` (gate unchanged, DEC-b), `.github/workflows/ci.yml` (already exercises install + `--version`, C-2), `tests/test_smoke.py` (regression anchor — must pass untouched), `data/fixtures/**` (DEC-a: no fixture added/changed), `src/venomtriage/invariants/*` (consumed as-is; no re-export churn — C-4 shows the module-path import idiom suffices).

### API Contracts

#### CLI — `venomtriage validate --panel <path>`
- **Flags:** `--panel PATH` (required).
- **Behavior:** runs composition, disulfides, pdb-chains over every panel row (FR-2).
- **Exit codes:** `0` all pass · `1` any invariant error, empty panel, or missing panel file.
- **stdout (pass):** `validate: PASS — 4 accessions × 3 families (composition, disulfides, pdb-chains)`
- **stdout (per failure):** `validate: ERROR — {accession}: {family}: {InvariantError message}` — one line per failing (row, family) cell, panel-row order (D-1, deterministic).
- **stdout (NOTE, exit-code-neutral):** `validate: NOTE — {accession}: pdb-chains: {n} unresolved mature positions: {…}` (FR-8, DEC-i).
- **stdout (missing panel):** `validate: ERROR — panel not found: {path}` (FR-10).
- **stdout (fail summary):** `validate: FAIL — {n} error(s)` then exit 1.

#### CLI — `venomtriage run --offline --panel <path> --out <dir>`
- **Flags:** `--panel PATH` (required), `--out DIR` (required), `--offline` (accepted flag; run is offline by construction — FR-6).
- **Behavior:** executes the validate pipeline (AC-2 "executes validate pipeline"); on pass prints the stub-report notice; writes **no files**, creates **no directories** (D-3).
- **Exit codes:** `0` validate passed (report stubbed) · `1` validate failed (stub line absent).
- **stdout (pass):** validate block, then `run: report generation is stubbed — no files written to {out} (report is a separate slice)`
- **stdout (fail):** validate `ERROR` lines, then `run: FAILED — validate errors; report stub not reached`

#### CLI — `venomtriage fetch --panel <path>`
- **Flags:** `--panel PATH` (required).
- **Behavior:** stub — prints a message, performs no network I/O (FR-7, AC-3).
- **Exit code:** `0`.
- **stdout:** `fetch: stub — no network performed (real fetch deferred to Phase 2+) — panel: {path}`

#### CLI — preserved contracts (C-5)
- `venomtriage --version` → stdout `venomtriage 0.1.0`, exit `0` (AC-4).
- `venomtriage` (no args) → stdout starts `Usage:`, exit `1`.
- Invalid flag / unknown subcommand → argparse usage on stderr, exit `2` (new, documented; FR-3).

#### Python API — `venomtriage.pipeline.validate_panel(panel_path, repo_root) -> ValidationResult`
```python
class ValidationResult(NamedTuple):
    checked: int        # rows × 3 families actually run
    errors: list[str]   # "{accession}: {family}: {detail}" — empty ⇒ pass
    notes: list[str]    # unresolved-position reports (never affect exit code)
```
- **Raises:** nothing for data problems — missing panel file / empty panel / invariant breaches all become `errors` entries (D-1/D-2); only genuine bugs (e.g. `TypeError`) propagate.
- **Pure/offline:** reads committed bytes under `repo_root`; imports stdlib + `venomtriage.*` only (FR-11).
- **Expected on committed panel** (independent literals, C-6): `errors == []`, `checked == 12` (4 rows × 3 families); `notes` values TBD by red-first run (C-7 — do not assert exact `notes` content until measured; assert only "notes never affect exit code").

### Database Changes
- None. No tables, no migrations (no persistence layer in this repo; fixtures are committed files, DEC-a).

### External Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| *(none new)* | — | Runtime stays stdlib-only: `argparse`, `sys`, `pathlib`, `json` (findings.md §1 Foundry fit; FR-11). |
| pytest | dev/CI only | existing test runner (`pip install pytest` in CI, findings.md §2.5) — unchanged. |

## Implementation Plan

> **Blocked by:** #2, #3, #4 — **SATISFIED** (header; findings.md §2.6–§2.10). The gate is open; no intra-plan task waits on it.
> Tracer-bullet slices: each is a complete vertical slice through its layers (orchestration or CLI → observable behavior), verifiable alone, sized for one fresh context. File sets are pairwise disjoint **except** the declared chains: `pipeline.py` (S1→S2→S3) and `cli.py` (S4→S5→S6) are shared files, which forces those edges.

| # | Sub-task | Complexity (1–5) | Depends On | Files |
|---|----------|------------------|------------|-------|
| S1 | **Composition tracer through `validate_panel`.** Create `pipeline.py`: panel parse (DEC-a), manifest offsets (DEC-e), composition family per row, `ValidationResult`, empty-panel error (D-2), collect-all semantics (D-1). Create `tests/test_pipeline.py`: committed panel passes composition; one synthetic unknown-residue row yields exactly one error line naming accession+family. | 2 | — | `src/venomtriage/pipeline.py` (create), `tests/test_pipeline.py` (create) |
| S2 | **Disulfide family.** Extend `validate_panel` with `pdb_chain_for_accession → parse_pdb_ssbonds → validate_disulfides` strict (DEC-f/DEC-g); error line format identical. Extend tests: committed panel passes disulfides (C-6 literals: Cys 10/10/10/8, bonds 5/5/5/4, confidence `annotated`); synthetic odd-Cys mature row raises→collected. | 2 | S1 | `src/venomtriage/pipeline.py` (modify), `tests/test_pipeline.py` (modify) |
| S3 | **PDB-chains family + NOTE channel.** Extend with `select_toxin_chain → verify_chain_identity → map_residues` (DEC-h/DEC-i); unresolved → `notes` (FR-8); wire 1YI7-style wrong-PDB row (panel row pointed at `data/fixtures/structures/1YI7.pdb` from a tmp panel — reads a committed fixture, commits nothing) as a permanent error case. Record actual unresolved counts per panel accession in `progress.md` (C-7 NEEDS VERIFICATION closes here). | 3 | S2 | `src/venomtriage/pipeline.py` (modify), `tests/test_pipeline.py` (modify) |
| S4 | **`validate` subcommand.** Rewrite `cli.py` with argparse (FR-1), `main(argv=None) -> int`, `validate` dispatch to `validate_panel(repo_root=Path.cwd())` (D-4), PASS/ERROR/NOTE/FAIL output contract, exit 0/1 (FR-3); preserve `--version` + no-args contracts exactly (C-5). Create `tests/test_cli_validate.py` (seam R, `PYTHONPATH` env idiom from §2.9). | 2 | S3 | `src/venomtriage/cli.py` (modify), `tests/test_cli_validate.py` (create) |
| S5 | **`run` subcommand.** Add `run --offline --panel --out`: validate block then stub-report line; no files/dirs written (D-3); exit semantics (AC-2). Create `tests/test_cli_run.py` incl. "out dir does not exist afterwards" assertion. | 1 | S4 | `src/venomtriage/cli.py` (modify), `tests/test_cli_run.py` (create) |
| S6 | **`fetch` stub + regression pinning.** Add `fetch --panel` stub line (AC-3/FR-7); create `tests/test_cli_fetch.py` incl. re-pins of `--version` rc 0 and no-args rc 1/`Usage:` at seam R (belt-and-braces over `test_smoke.py`, which stays untouched). | 1 | S5 | `src/venomtriage/cli.py` (modify), `tests/test_cli_fetch.py` (create) |
| S7 | **Docs + gate.** README **Commands** section (exit-code table, output formats, offline guarantees) + Layout tree update (C-8); run `make ci`; line-coverage pass on `cli.py`/`pipeline.py` ≥ 80% (stdlib trace idiom from `specs/issue-2-progress.md` if pytest-cov absent). | 1 | S4, S5, S6 | `README.md` (modify) |

**Parallelism note:** S1→S2→S3 and S4→S5→S6 are chains through shared files (`pipeline.py`, `cli.py`); S4 additionally needs the full `validate_panel` API (S3). The dispatcher can only overlap S7's README work with S6's test file (disjoint), so effectively sequential — acceptable for a 7-slice CLI issue.

### Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| R-1 — CLI refactor breaks the two pinned smoke contracts (no-args usage on **stdout**/rc 1 vs argparse's stderr/rc 2 default) | Medium | Explicit missing-subcommand branch prints the exact legacy line and returns 1 (S4); `tests/test_smoke.py` runs untouched in every focused run; S6 re-pins both at seam R. |
| R-2 — Panel PDBs may have non-zero `unresolved` positions (never pinned, C-7) and an implementation that treats gaps as errors would fail the committed panel | Medium | FR-8/DEC-i makes notes exit-code-neutral by design; S3 records the actual counts in `progress.md` red-first; seam-S test asserts "notes present-or-empty never changes errors==[]". |
| R-3 — Scope creep: `run` starts writing report files | Low | D-3 + seam-R assertion "out dir does not exist after run"; DoD checkbox. |
| R-4 — Network creeps into `fetch` or `run` (violates Constraints + CI hermeticity) | Low | Stubs are print-only; no `urllib`/`socket`/`requests` import in `cli.py`/`pipeline.py` (grep assertion in S6 test); code review + `make ci` offline. |
| R-5 — Strict disulfide default breaks on future panel data (DEC-f) | Low | Strict is the DEC-f mandate for callers; panel data verified `annotated` (C-6); if a future row trips it, the opt-in belongs to the caller slice that needs it, logged as a decision — not a silent CLI flag. |
| R-6 — Error-message coupling: tests over-match volatile text | Low | Tests match stable substrings (`{acc}: {family}:`, `PASS`, `FAIL`, `stub`) per repo idiom (`pytest.raises(match=…)` analogue, issue-2 C-6), not full lines. |

## Test Strategy

### Test Command
```bash
make ci                                                        # the required gate: pytest tests/ -v + compileall lint
python -m pytest tests/test_pipeline.py tests/test_cli_validate.py tests/test_cli_run.py tests/test_cli_fetch.py tests/test_smoke.py -v   # focused, this issue's seams
python -m pytest tests/test_pipeline.py -v                     # inner loop (seam S only, in-process, fast)
```
(All run from repo root, offline. Coverage, if needed: stdlib `sys.settrace` line-coverage idiom per `specs/issue-2-progress.md` — pytest-cov is not a declared dependency.)

### Seams
| Seam (public boundary under test) | Catches | Misses |
|-----------------------------------|---------|--------|
| **R** — CLI process boundary: `python -m venomtriage.cli <args>` subprocess (with `PYTHONPATH=<repo>/src` env injection, §2.9 idiom) — exit code + stdout/stderr | wiring, argparse surface, exit-code contract (FR-3), output formats, preserved `--version`/no-args behavior, no-side-effect `run`, stub `fetch` | which family produced an internal error string; pure-function semantics |
| **S** — `venomtriage.pipeline.validate_panel(panel_path, repo_root) -> ValidationResult` Python API | per-family orchestration correctness, collect-all semantics (D-1), empty-panel rule (D-2), NOTE-vs-error split (FR-8), error-line format | exit codes, argparse/flag parsing, stdout formatting |
| **T** — `make ci` gate (pytest + `compileall -q src tests`) + CI install step (`venomtriage --version` post-`pip install -e .`, findings.md §2.5) | collection errors, byte-compile breakage, packaging regression | behavioral detail |

Tests live at these three seams only — no tests import private helpers (`_run_*`, `_parse_*`) or monkeypatch internals.

### Unit Tests (seam S)
- [ ] `validate_panel` on committed panel → `errors == []`, `checked == 12` — seam: S — expected from C-6 literals (independent source: the three green panel suites' assertions, findings.md §2.10), not recomputed.
- [ ] Composition breach: tmp panel + tmp FASTA containing `X` (test-local bytes; committed fixtures untouched) → exactly one error matching `P01391: composition: unknown residue` — seam: S — expected wording source: `composition.py` raise contract (README table, findings.md §2.12).
- [ ] Disulfide breach: tmp panel whose mature has odd Cys count vs SSBOND-derived bonds → error matching `: disulfides:` + the DEC-f count-mismatch rule — seam: S — expected from DEC-f decision table (findings.md §2.11).
- [ ] PDB identity breach: tmp panel row with `pdb_path` → `data/fixtures/structures/1YI7.pdb` (committed permanent negative, DEC-k) → error matching `P60615: pdb-chains: ` + `MSE` or `no chain` — seam: S — expected from issue-4 permanent-negative behavior (findings.md §2.10, `test_1yi7_wrong_pdb_triggers_invariant_error`).
- [ ] Empty panel (header only) → `errors == ["panel: no data rows — refusing silent pass"]`-shaped single error — seam: S — expected from D-2 (this spec).
- [ ] Missing fixture file (panel row → nonexistent fasta) → error line naming the path, other rows still run (collect-all, D-1) — seam: S — expected from FR-10 analogue.
- [ ] NOTE channel: a row whose chain maps with gaps → message lands in `notes`, `errors` unaffected — seam: S — expected from DEC-i "reported, not raised" (independent ruling, not code).

### Integration Tests (seam R)
- [ ] `validate --panel data/fixtures/panel.tsv` → rc **0**, stdout contains `validate: PASS — 4 accessions × 3 families` — seam: R — AC-1; expected from C-6 (panel passes) + this spec's output contract.
- [ ] `validate --panel <tmp broken panel>` → rc **1**, stdout contains `validate: ERROR — ` + the failing accession + family substrings, and `validate: FAIL —` — seam: R — AC-1 fail branch.
- [ ] `validate --panel nonexistent.tsv` → rc **1**, stdout contains `panel not found: nonexistent.tsv` — seam: R — FR-10.
- [ ] `run --offline --panel data/fixtures/panel.tsv --out <tmp>/out` → rc **0**, stdout has PASS line + `report generation is stubbed` + the out path, and `<tmp>/out` **does not exist** afterwards — seam: R — AC-2 + D-3.
- [ ] `run --offline --panel <tmp broken> --out <tmp>/out` → rc **1**, ERROR lines present, stub line **absent** — seam: R — AC-2 fail branch (validate gate).
- [ ] `fetch --panel data/fixtures/panel.tsv` → rc **0**, stdout contains `fetch: stub` and `no network` — seam: R — AC-3/FR-7.
- [ ] `--version` → rc 0, `0.1.0` in stdout; no-args → rc 1, stdout startswith `Usage:` (re-pinned at seam R; `test_smoke.py` keeps them at its own seam) — seam: R — AC-4 + C-5 regression.

### E2E Scenarios (seam T)
- [ ] `make ci` green: full suite + `compileall -q src tests` — seam: T — light-spec Foundry-fit verification ("`make ci` passes", findings.md §1).
- [ ] Determinism: `validate --panel data/fixtures/panel.tsv` run twice → byte-identical stdout and rc — seam: R — FR-6/NFR determinism; expected value = self-equality (worked example: none needed; the property is the assertion).
- [ ] (CI-side, not local) `pip install -e .` then `venomtriage --version` + `make ci` — seam: T — DEC-c install path; already wired in `ci.yml` (findings.md §2.5), no workflow change.

### Edge Cases
- [ ] Panel row count ≠ 4 (e.g. 2-row tmp panel) → `checked == rows × 3`, no hardcoded 4 anywhere in `pipeline.py` — seam: S — guards against test-shaped implementation.
- [ ] `run` without `--out` / `validate` without `--panel` → argparse usage on stderr, rc **2** — seam: R — FR-3 documented branch.
- [ ] Unknown subcommand (`venomtriage bogus`) → rc **2** (argparse invalid choice) — seam: R — FR-3; distinct from the preserved no-args rc 1 (R-1).
- [ ] Fixture file present but corrupt (fasta with no sequence lines) → per-row error, other rows continue — seam: S — D-1 collect-all under `InvariantError` from `parse_fasta` (raise contract, findings.md §2.12 README table).
- [ ] `fetch --panel nonexistent` → **still rc 0 + stub message** (stub never reads the panel; reading it would pre-implement the real fetch) — seam: R — FR-7 scoping; expected from this spec's stub definition.
- [ ] Multiple failing families on the same accession → multiple ERROR lines, one per family, panel-row order — seam: S — D-1 + determinism NFR.

**Expected-value provenance:** every literal above traces to findings.md §2.8/§2.10 (committed data + green-test assertions), §2.9 (preserved contracts), decisions.md rulings (DEC-f table, DEC-h/i semantics), or this spec's stated output formats — never from re-running the code under test.

## Definition of Done
- [ ] All acceptance criteria satisfied — AC-1 (S3/S4, seams S+R), AC-2 (S5, seam R), AC-3 (S6, seam R), AC-4 (preserved C-5, seams R+T)
- [ ] Unit test coverage ≥ 80% for changed files (`src/venomtriage/cli.py`, `src/venomtriage/pipeline.py`) — measured via the repo's stdlib trace idiom
- [ ] Integration tests passing in CI — `make ci` green locally (seam T) and `.github/workflows/ci.yml` unchanged-and-green (install + `--version` + `make ci`, findings.md §2.5)
- [ ] API documentation updated — README **Commands** section + Layout tree (S7, C-8); no other doc surface exists (no `docs/` dir)
- [ ] No performance regressions — `make ci` wall time recorded vs issue-2 baseline 0.605s (`specs/issue-2-progress.md`), still < 2 min guardrail
- [ ] Code review approved — incl. checks: no network import in `cli.py`/`pipeline.py` (R-4), no writes to `--out` (R-3), `tests/test_smoke.py` and `data/fixtures/**` untouched (DEC-a, C-5)
- [ ] Preserved-contract gate: `tests/test_smoke.py` passes **unmodified** (C-5/R-1)
- [ ] C-7 closed: actual per-accession `unresolved` counts measured and recorded in `issue-5-progress.md`; no assertion invented for them
- [ ] Cross-issue decision recorded: the CLI orchestration contract (D-1/D-2/D-3 + NOTE-vs-error split) appended to root `decisions.md` (consumed by the future report-generation and real-fetch slices); Engram `mem_save` skipped — memory tools unavailable in this sandbox (logged per AGENTS.md Rule 9 fallback)

> **Gate (AGENTS.md Rule 6):** do not declare complete until every box above is checked with an `Evidence:` line in `issue-5-progress.md`.
