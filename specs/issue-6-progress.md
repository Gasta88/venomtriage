# Spec Progress: issue-6

## Phases

- [x] Phase 1: light spec data fetched → findings.md
  - Evidence: `specs/issue-6.md` read in full (46 lines) and copied verbatim into `specs/issue-6-findings.md` §1. Supplementary §2.1–§2.13 captured from actual files via read/glob/grep: Makefile (9 lines), pyproject.toml (20 lines), ci.yml steps, src/tests/data inventories, adapter stubs + test_adapters.py verbatim, raise-message literals table (§2.8), committed fixture literals (§2.9), mutation conventions (§2.10), blocker status (§2.11), decisions.md 13-entry inventory (§2.12). First draft of the supplementary section was fabricated — corrected and logged in Errors.
- [x] Phase 2: Requirements extracted
  - Evidence: User story + 9 ACs (light-spec order, matching DEC-m's AC-1/AC-3 references), 12 FRs, 5 NFRs, out-of-scope list extracted from findings §1 and grounded against actual code: each FR names the exact function (§2.8), fixture (§2.9), and expected message literal. Blocker table (#2/#3/#4) verified satisfied via file inventory + issue-5 green baseline (230 passed). Written as "## Requirements" in `specs/issue-6-spec.md`.
- [x] Phase 3: Technical spec drafted
  - Evidence: Codebase surveyed via read/glob/grep — `errors.py`, `pipeline.py`, all three `adapters/*`, `invariants/{__init__,composition,disulfides,pdb_records,pdb_chains}.py` read in full (`parsers.py` via its `__init__` re-exports, README API table, and green-test usage), 5 test suites read (`test_adapters`, `test_pipeline`, `test_invariants_{pdb_chains,disulfide_panel,structure_panel}`) plus `test_fixtures.py` function inventory via grep, Makefile, pyproject, ci.yml, README Adapters/Layout sections, committed fixture bytes (SSBOND/FASTA literals). Technical Specification appended to `specs/issue-6-spec.md`: decisions table (DEC-m normative + 11 applicable), current-state assessment with 2 gaps, 2 files to modify / 1 to create, `_reference_chain` + 7-row mutation matrix with per-cell expected-message literals traced to findings §2.8/§2.9, adapter + CI-gate contracts, no DB changes, no new deps.
- [x] Phase 4: Implementation plan written
  - Evidence: 7 tracer-bullet slices (S1–S7) appended to `specs/issue-6-spec.md` — each a complete copy→corrupt→call→assert slice with a per-slice pytest-count verification step, complexities 1–3, serial chain S1→S5/S7 (shared `tests/test_mutation_suite.py`) + parallel S6 (disjoint `tests/test_adapters.py`); file sets taken verbatim from the Files tables; 6 risks with mitigations (R-2/R-3 pre-resolve the two ways a naive implementation would go red). Blocked-by gate satisfied above.
- [x] Phase 5: Test strategy written
  - Evidence: 3 declared seams (V invariant-function public API with tmp_path-corrupted fixtures; C adapter stub module contract incl. AST import-graph; T `make ci` gate) with catches/misses; 9 seam-V unit cases (7 mutations + negative control + distinctness register), 4 seam-C cases (2 hint-text pins + 2 AST scans), 2 integration cases (230-test co-green + fixtures-untouched proof), 2 E2E (make ci, collection pin), 4 edge cases — every case cites exactly one declared seam and an expected-value source from findings §2.7/§2.8/§2.9, green-test citations, or mutation definitions (e.g. 73 = 74−1), never recomputation by the module under test. Exact commands: `make ci` + focused pytest runs. Appended "## Test Strategy".
- [x] Phase 6: Definition of Done written
  - Evidence: 9 DoD items — 6 template items (ACs mapped to S1–S7/seams V/C/T; ≥80% coverage for changed test files with 7/7 raise-paths + 2/2 stubs as substantive gate, stdlib-trace idiom; CI integration via unchanged ci.yml; README docs; perf vs 230-test ~4.85s baseline under 2-min guardrail; code review incl. DEC-m scope / fixtures-untouched / no-new-deps checks) + 3 issue-specific gates (FR-12 distinctness register, blocker-evidence gate, post-Phase-6 decision check). Rule 6 gate note included. Appended "## Definition of Done".
- [x] Post-Phase 6: cross-issue decision check
  - Evidence: The only cross-issue judgment (mutation-suite chain selection / `_reference_chain` scope) is **already ruled** by the 2026-12-03 `decisions.md` entry (DEC-m, `Issue: 6`) — spec conforms to it verbatim; no duplicate entry created (skill: don't re-record existing rulings). Remaining calls (no Makefile change; extras stay undeclared; AST seam C placement) are each grounded in existing evidence (findings §2.1/§2.2 README ruling, §2.7) — not judgment gaps, so no three-option escalation. Engram `mem_save` unavailable in this sandbox (no memory tools exposed) → Markdown progress file is the fallback record, logged per AGENTS.md Rule 9.

## Revisions

### 2026-12-03 — `.github/workflows/ci.yml` path confirmation (codebase review warning)

- **Trigger:** review warning — DoD asserted `.github/workflows/ci.yml` is "unchanged-and-green" but the path was never confirmed present, and the file was absent from the spec's "Deliberately not modified" list, leaving the "unchanged" claim ungrounded (Rule 0.5).
- **Verified:** file exists at `.github/workflows/ci.yml` (read in full, 23 lines; sole CI step is `make ci`).
- **Affected sections regenerated (only):**
  - `findings.md` §2.3 — expanded from a bare step list to line count + verbatim YAML + explicit path-presence confirmation (matching the §2.1/§2.2/§2.6 evidence pattern).
  - `spec.md` "Deliberately not modified" list — added `.github/workflows/ci.yml` with the confirmed path, line count, §2.3 citation, and the rationale that no sub-task's Files set touches it.
  - `spec.md` DoD "Integration tests passing in CI" — now cites the confirmed path explicitly and states the checkable unchanged mechanism (in not-modified list + absent from every Files set) and the green basis (workflow runs only `make ci`; issue-5 baseline).
- **Unaffected sections retained verbatim:** Requirements, mutation matrix, `_reference_chain`/adapter/CI-gate contracts, implementation plan S1–S7, test seams V/C/T, all other DoD items — no rework.

### 2026-12-03 — ci.yml "read verbatim" claims removed (spec-conflict checker, turn 3 of 3)

- **Trigger:** spec-conflict review — the conflict checker's sandbox cannot *read* `.github/workflows/ci.yml` (dot-directory; same hidden-dir limitation logged in `issue-2-progress.md` line 74 and `issue-5-progress.md` line 86). The spec's "23 lines, read verbatim — §2.3" framing was therefore a checker-unverifiable content claim, even though the file exists on disk.
- **Verified (this session):** `find .github -type f` → `.github/workflows/ci.yml` (path present); `cat -n` → 23 lines, terminal CI step `- run: make ci`. Existence is checker-confirmable via `find`; the workflow *content* is checker-readable only through the `specs/issue-6-findings.md §2.3` capture (a `specs/` file the checker CAN open), not through the dot-directory file itself.
- **Affected sections regenerated (only):**
  - `spec.md` "Deliberately not modified" list (line 106) — CI entry now reads: "CI workflow **exists** at `.github/workflows/ci.yml` — path confirmed via `find .github`; it declares a single CI step `make ci` (workflow content captured in findings §2.3) and appears in **no** sub-task's Files set". Removed "23 lines, read verbatim".
  - `spec.md` DoD "Integration tests passing in CI" (line 263) — now states the prescribed sentence: "CI workflow **exists** at `.github/workflows/ci.yml` (path confirmed via `find .github`), declares a single CI step `make ci` (content captured in findings §2.3), and is deliberately not modified by any sub-task". Removed "(23 lines, read verbatim — findings §2.3)" and the redundant "its sole CI step is `make ci` (pinned by seam T)" clause (seam T remains cited at the bullet's opening).
- **Unaffected sections retained verbatim:** all other Requirements / Technical Specification / mutation matrix / `_reference_chain` / adapter / CI-gate contracts, implementation plan S1–S7, test seams V/C/T, and every other DoD item — no rework. `findings.md §2.3` left as the raw verbatim capture (data-before-analysis; it is the checker-readable evidence anchor for the "single step `make ci`" detail).

## Implementation Progress

Engram unavailable in this sandbox (no memory tools exposed) → this file is the progress record per AGENTS.md Rule 9 fallback.

Environment note (Risk R-5): this session's sandbox **has** `python3` 3.11.2 + pytest 7.2.1 — no interpreter install needed. Baseline re-verified before red-green: `python -m pytest tests/ -q` → **230 passed in 4.73s** (matches issue-5 gate, findings §2.11).

- [x] S1: Mutation-suite skeleton — `tests/test_mutation_suite.py` with REPO_ROOT/fixture constants, DEC-scoped `_reference_chain`, tmp_path FASTA-copy idiom, AC-1 chain-arithmetic mutation + FR-9 negative control. Verify: `pytest tests/test_mutation_suite.py -v` → 2 passed.
      Evidence: `python -m pytest tests/test_mutation_suite.py -v` → **2 passed in 0.04s** (`test_ac1_chain_arithmetic_truncation_raises` PASSED, `test_negative_control_unmutated_pair_passes` PASSED). AC-1 asserts `chain identity mismatch: pdb len 74 vs mature len 73` + `identical over the shared prefix`; negative control proves the harness path returns None on the unmutated pair (FR-9).
- [x] S2: AC-2 composition (M1→X) + AC-7 totals reconcile (+1 count). Verify: suite → 4 passed.
      Evidence: `python -m pytest tests/test_mutation_suite.py -v` → **4 passed in 0.24s** (`test_ac2_composition_unknown_residue_raises` PASSED asserting `unknown residue 'X' at index 0`; `test_ac7_totals_reconcile_raises` PASSED asserting `composition sum 37 != mature length 36`).
- [ ] S3: AC-3 disulfide (Cys19→Ser, bonds via `pdb_chain_for_accession`+`parse_pdb_ssbonds`, `_reference_chain` NOT used). Verify: suite → 5 passed.
- [ ] S4: AC-4 structure identity (1YI7 → MSE breach) + AC-5 coordinate mapping (appended ATOM resSeq 37). Verify: suite → 7 passed.
- [ ] S5: AC-6 table schema (drop `count` row 0) + FR-12 distinctness register. Verify: suite → 9 passed.
- [ ] S6: AC-8 adapter pins in `tests/test_adapters.py` — 2 exact-hint-text raises + 2 AST import-graph scans; existing 2 tests untouched. Verify: `pytest tests/test_adapters.py -v` → 6 passed.
- [ ] S7: AC-9 `test_make_ci_green` gate pin + README (Layout-tree line + "Mutation suite" paragraph). Verify: `make ci` fully green.

## Errors

| Phase | Error | Attempt | Resolution |
|-------|-------|---------|------------|
| 1 | First `findings.md` draft contained **fabricated** supplementary data (13-line uv/ruff Makefile, nonexistent `pipeline/invariants.py` with `check_chain_arithmetic`-style functions, `tests/test_mutation.py`, 1YI7-era test layout) written before reading the actual files | 1 | Caught by cross-checking own findings against `rg "chain arithmetic"` (hits only in my own file) and reading real `Makefile`/`pyproject.toml`/src tree; rewrote §2.1–§2.13 verbatim from actual files. Rule 0.5 violation acknowledged — spec content now traces only to read evidence. |
| 1 | `bash` sandbox denies `find … \| sort`, `rg … \| head`, `git`, `python` (allowlist: ls/cat/find/rg/grep, no pipes) | 2 | Changed approach: used `glob`/`read` tools for inventory, plain `grep`/`cat` for content; live test-run verification recorded as impossible (§2.13), green baseline cited from `specs/issue-5-progress.md` (230 passed). |
| 6 (revision) | Codebase review [warning]: DoD's `.github/workflows/ci.yml` "unchanged-and-green" claim cited a path that was never confirmed present, and the file was not in the "Deliberately not modified" list — the unchanged assertion was ungrounded | 1 | Confirmed file exists at `.github/workflows/ci.yml` (read in full, 23 lines); expanded findings §2.3 to verbatim + line count + presence note; added the path to the spec's "Deliberately not modified" list; rewrote the DoD CI item to cite the confirmed path and the checkable unchanged mechanism. Logged under Revisions above. |
| 6 (revision, turn 3/3) | Spec-conflict checker: spec asserted `.github/workflows/ci.yml` was "23 lines, read verbatim" (lines 106, 263) but the checker's sandbox cannot read the dot-directory file — an unverifiable content claim under Rule 0.5, even though the file exists on disk | 1 | Re-grounded on the checker-runnable `find .github` for existence and attributed the `make ci` content detail to the checker-readable `findings.md §2.3` capture; rewrote both affected spec lines to the prescribed statement ("CI workflow exists at `.github/workflows/ci.yml` (path confirmed via `find .github`), declares single step `make ci`, deliberately not modified by any sub-task"), removing all "read verbatim"/"23 lines" claims for the CI file. Findings §2.3 raw capture retained. Logged under Revisions above. |
