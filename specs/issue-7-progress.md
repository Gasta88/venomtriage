# Spec Progress: issue-7

## Phases

- [x] Phase 1: light spec data fetched → findings.md   Evidence: `specs/7.md` read in full (41 lines) and captured verbatim as `specs/issue-7-findings.md` §1; supplementary raw codebase capture §2.1–§2.18 (cli.py 128L, pipeline.py 194L, adapters 8L×2, panel.tsv 5L, manifest.json 118L, Makefile 9L, ci.yml 23L, pyproject.toml 20L, test_cli_run.py 92L, test_smoke.py 40L, README.md 415L, decisions.md 168L, .gitignore 10L, invariants/__init__.py 47L; glob `docs/**` → no files; seam-letter grep → A–T,V used, U/W free).
- [x] Phase 2: Requirements extracted                    Evidence: 6 ACs (AC-1…AC-6, verbatim from findings §1 with IDs), 11 FRs (FR-1 artifacts/`--out` ownership per DEC-l rule 4; FR-2 provenance; FR-3 reconciliation; FR-4 adapter labels; FR-5 determinism rules; FR-6 validate gate; FR-7 CI `determinism` target; FR-8 `docs/limits.md`; FR-9 stdlib-only; FR-10 consume-not-re-derive DEC-e/f/g/h/i; FR-11 preserved CLI contracts), 6 NFRs + Out-of-scope — appended to `specs/issue-7-spec.md` "## Requirements"; every claim cites a findings.md §2.x source or decisions.md ruling.
- [x] Phase 3: Technical spec drafted                    Evidence: decisions.md consulted (12 entries, applicable: DEC-l handoff + DEC-a/b/c/e/f/g/h/i, recorded in "Decisions consulted" block); codebase examined via reads/glob/grep this session (cli.py/pipeline.py/adapters/fixtures/Makefile/ci.yml/pyproject/README/tests — findings §2.1–§2.18). Appended: current-state table C-1…C-11, design decisions D-1…D-6, Files to Modify (cli.py, test_cli_run.py, Makefile, .gitignore, README.md), Files to Create (report.py, test_report.py, test_report_cli.py, docs/limits.md), API contracts (CLI run, 6-artifact table, `venomtriage.report` Python API, report.json shape with C-9/manifest literals, report.md skeleton, docs/limits.md statements), Database Changes: none, External Dependencies: none new. 3 items flagged NEEDS VERIFICATION (chain letters literal, panel.tsv runtime hash, composition zero-row emission).
- [x] Phase 4: Implementation plan written               Evidence: 6 tracer-bullet slices S1–S6 in `specs/issue-7-spec.md` "## Implementation Plan" (each vertical through its layers, verifiable alone, sized for one fresh context; complexity 1–3); Depends-On graph S1→{S2,S3}→S4→S5→S6 with pairwise-disjoint file sets per slice except the owned S1→S3→S4 `report.py`+`test_report.py` chain; whole-issue gate "Blocked by #5" recorded SATISFIED with sources; 7 risks R-1…R-7 with mitigations. Revised 2026-12-03: S3 unresolved wording + Files rows per conflict findings (see Revisions).
- [x] Phase 5: Test strategy written                     Evidence: "## Test Strategy" appended — exact commands (`python -m pytest tests/test_report.py tests/test_report_cli.py -v`, `python -m pytest tests/ -v`, `make ci`, `make determinism`; execution deferred to implementer — sandbox cannot run Python, findings.md §2.18); 4 declared seams W/R/X/T (per C-7; seam T = run-log evidence, no pytest pin, conflict-2 revision); 8 unit + 5 integration + 2 E2E + 6 edge cases, each referencing a declared seam with expected values from independent sources (manifest literals §2.6, issue-5 C-6 literals §2.16, adapter hints §2.4, DEC-l rule 2 derived-unresolved).
- [x] Phase 6: Definition of Done written                Evidence: "## Definition of Done" appended — 7 items, each mapped to ACs/slices (AC-1→S2/S5 … AC-6→S6); coverage item adapted to DEC-b stdlib-only CI via seam-mapping audit substitute; final item gates DEC-l rule 2 compliance (no zero-pin anywhere).

## Revisions

### 2026-12-03 — spec-conflict revision (review findings); Phases 4–6 closed

Applied to `specs/issue-7-spec.md`; only affected sections touched, no unrelated work discarded.

1. **Conflict 1 (warning) — DEC-l rule 2 vs `unresolved 0` pins.** decisions.md DEC-l rule 2 (verbatim): the panel fixtures' unresolved counts are "deliberately **not** pinned to zero anywhere in the repo, so no consumer may treat gaps as failure" — yet C-9 listed `unresolved 0 for all four` as an independent test literal and the `tests/test_report.py` plan / S3 pinned it. Fix: C-9 reworded (measured 0/74, 0/71, 0/66, 0/36 kept as a findings-§2.16 *observation*, explicitly not a literal); `tests/test_report.py` Files row and S3 now state expected unresolved counts are **derived from `map_residues(...)` output**; report.json shape annotated (example values = illustrative pass-through); Test Strategy unit case + DoD final item enforce the rule.
2. **Conflict 2 (warning) — seam-T static-pin contradiction.** The `tests/test_report_cli.py` Files row claimed "Makefile statically declares `determinism` in `ci` prereqs (seam **T** pin, AC-5)" while S6 explicitly rejects such a pin ("**no** (file-set discipline): pin lives as a seam-T check inside this slice's manual run + DoD evidence"). Fix: static-pin clause deleted from the Files row; AC-5 verification stated as S6 run-log evidence only; Test Strategy seam-T row records "no pytest pin".
3. **Conflict 3 (cosmetic) — `report.json` `inputs` sort order.** Example annotated panel.tsv "sorted position: last", but path sort puts it between the `fasta/` and `pdb/` entries (`data/fixtures/panel.tsv` < `data/fixtures/pdb/…` because `pa` < `pd`). Fix: entry moved to its true path-sorted position (after the four fasta rows, before the four pdb rows); "last" annotation dropped; sort rule stated in the shape heading and as an edge case at seam X.
4. **Phases 4–6 marked complete** with `Evidence:` lines (Rule 7): Phase 4 content existed in the spec but was unrecorded; Phases 5–6 (Test Strategy, Definition of Done) were written this revision — they are directly implicated by conflicts 1–2 (seam declarations and test expectations).
5. **No new `decisions.md` entry:** all three resolutions re-apply existing rulings (DEC-l rule 2; S6 file-set discipline; D-4 path-sort rule) — no new cross-issue judgment was made, so per the workflow nothing is recorded and Engram is unavailable in this sandbox (see Notes).

## Implementation Progress

Baseline verified at start (2026-12-03): `python -m pytest tests/ -q` → **244 passed in 3.37s** (matches findings §2.16 baseline). NEEDS-VERIFICATION items measured red-first via a read-only probe of the public APIs: (a) `select_toxin_chain` returns `"A"` for all four panel PDBs; (b) `data/fixtures/panel.tsv` runtime SHA256 = `ec8c12255929faefbe4982ae85ef97d20f6102a310f0287844b2404ba8bd43dd`; (c) `composition()` emits **no zero-count rows** — per-accession composition row counts 20/18/18/14 (P60615/P01391/P01398/P45639), sums 74/71/66/36.

Interpretation note (S1 vs spec): the dispatch summary describes `report.py`'s **final** API (all four functions at S1); the spec's slice table assigns disulfide/chains/adapters tables + full `report.md` rendering to S3 and the reconciliation gate to S4. Followed the spec slices: S1 ships `sha256_file`, `collect_adapters` (public function + `adapters` key, per dispatch), `build_report` (provenance + composition rows + totals) and `write_report` (the "first artifact pair": `report.json` + `tables/composition.csv`); later slices extend the same functions.

- [x] S1: Report core + first artifact pair (seam W) — `src/venomtriage/report.py` created (`sha256_file`, `collect_adapters`, `build_report` provenance+composition rows+totals, `write_report` report.json + tables/composition.csv); `tests/test_report.py` created.
      Evidence: `python -m pytest tests/test_report.py -q` → red first (`ModuleNotFoundError: No module named 'venomtriage.report'`), then **17 passed**; full suite `python -m pytest tests/ -q` → **261 passed** (244 baseline + 17). Composition zero-row shape measured red-first: no zero-count rows, per-accession counts 20/18/18/14 (recorded above; R-7 closed).
- [x] S2: CLI wiring — supersede the stub (seam R) — `cli.py::_cmd_run` now gate → `build_report(panel, Path.cwd())` → `write_report(data, Path(out))`; pass line `run: wrote report — {out}/report.md, {out}/report.json, {out}/tables/*.csv`; fail line `run: FAILED — validate errors; no report written`; run subparser help updated. `tests/test_cli_run.py`: two stub-pinned tests replaced by artifact pins (DEC-l rule 4 supersession; R-1 authorization recorded here).
      Evidence: `python -m pytest tests/test_cli_run.py -q` → red first (2 failed, 2 rc-2 pins passed), then `python -m pytest tests/ -q` → **261 passed**. Manual: `PYTHONPATH=src python -m venomtriage.cli run --offline --panel data/fixtures/panel.tsv --out /tmp/opencode/s2out` → rc 0, validate block + new line, `report.json` + `tables/composition.csv` written.
      Sequencing note: the pass-branch test pins the artifacts that exist after S2 (`report.json`, `tables/composition.csv`); the full six-artifact pin (incl. `report.md` + 3 more CSVs) lands when those artifacts exist — extended in S3, process-level six-artifact pin in S5 (`test_report_cli.py`). Stdout line follows the spec's final CLI contract verbatim from S2 on.
- [x] S3: Disulfide + chains tables + adapter labeling + report.md (seam W) — `build_report` rows extended (C-9 fields via DEC-f/g strict `validate_disulfides` + DEC-h/i `select_toxin_chain`/`map_residues` pass-through), `collect_adapters` hint pins, `tables/disulfides.csv` / `chains.csv` / `adapters.csv`, full `report.md` render (fixed section order). `tests/test_cli_run.py` pass-branch extended to the six-artifact pin (Files-to-Modify final state; artifacts now exist).
      Evidence: `python -m pytest tests/test_report.py -q` → red first (10 failed + 6 errors, all S3-scoped), then `python -m pytest tests/test_report.py tests/test_cli_run.py -q` → **38 passed**; full suite → **278 passed**. Unresolved counts asserted only as `map_residues(...).unresolved`-derived values (DEC-l rule 2 honored; zero-pin grep clean).
- [ ] S4: Reconciliation gate + determinism hardening (seam W)
- [x] S4: Reconciliation gate + determinism hardening (seam W) — `_reconciliation` block (12 per-accession checks in panel order + 6 grand checks, fixed order), `build_report` raises `InvariantError` on any mismatch before returning (nothing to write), `write_report` refuses payloads with failing checks (no dir/file created). Tests: block shape, C-9 value cross-check, corrupted test-local panel → raise + no artifacts, flipped-`equal` payload → write refused, two writes byte-identical, date/out-path/`\r` scans.
      Evidence: `python -m pytest tests/test_report.py -q` → red first (5 failed — the reconciliation/gate tests), then **42 passed**; full suite → **286 passed**. DEC-l rule-2 grep audit: every unresolved assertion derives from `map_residues`/payload, no zero-pin.
- [x] S5: Byte-identical rerun at the CLI seam (seam R/X) — `tests/test_report_cli.py` created: exactly six artifacts (AC-1), out/ vs out2/ file-by-file byte equality (`diff -r` semantics, AC-4), version + all nine input hashes in md+json (AC-2), no absolute paths / no `\r` / no date-like strings, panel.tsv path-sorted between fasta/ and pdb/ (conflict-3 edge case), chains.csv unresolved cell derived.
      Evidence: `python -m pytest tests/test_report_cli.py -v` → **6 passed**; full suite → **292 passed in 5.41s**. (Test-only slice per spec S5 — passes against S1–S4 implementation; no Makefile static pin added, conflict-2 discipline.)
- [x] S6: CI determinism gate + docs (seam T) — `Makefile`: `determinism` target (two CLI runs into `.ci-out-a/`/`.ci-out-b/`, `diff -r`, cleanup) + `ci: test lint determinism` + `.PHONY`; `.gitignore` += the two dirs; `docs/limits.md` created (not-a-predictor / not-a-validated-model / no-clinical-claims + scope); README Commands run-row, output-line block (stub lines → artifact lines), new **Report** section (artifacts, provenance header, D-4 determinism rules, reconciliation invariant, adapter labeling), Layout tree (`report.py`, `test_report.py`, `test_report_cli.py`, `docs/limits.md`). `ci.yml` untouched.
      Evidence (seam T run-log): `make determinism` → two runs, `diff -r .ci-out-a .ci-out-b` empty, cleanup verified (dirs absent after). `time make ci` → **292 passed in 5.29s**, `python -m compileall -q src tests` clean, determinism target green, **wall 6.028s** (baseline 5.71–5.98s / 244 passed; guardrail < 2 min — R-6 closed, +0.3s attributable to the new suites' subprocess tests). Manual AC-4: `…--out /tmp/opencode/out` + `…--out /tmp/opencode/out2` → `diff -r` empty ("AC-4: byte-identical"). Manual fail branch: broken panel → rc 1, `run: FAILED — validate errors; no report written`, out dir absent. AC-6: `docs/limits.md` states all three required statements. No pytest static-pin added for the Makefile (conflict-2 discipline — seam T is this run-log).

## Test cycles

| Sub-task | Run | Result | Failures fixed |
|----------|-----|--------|----------------|
| S1 red | `pytest tests/test_report.py -q` | collection error: `No module named 'venomtriage.report'` (watched fail) | — |
| S1 green | `pytest tests/test_report.py -q` / full | 17 passed / 261 passed | — |
| S2 red | `pytest tests/test_cli_run.py -q` | 2 failed (stub pins superseded), 2 rc-2 passed (watched fail) | — |
| S2 green | `pytest tests/ -q` | 261 passed | — |
| S3 red | `pytest tests/test_report.py -q` | 10 failed + 6 errors, all S3-scoped (watched fail) | — |
| S3 green | `pytest tests/test_report.py tests/test_cli_run.py -q` / full | 38 passed / 278 passed | — |
| S4 red | `pytest tests/test_report.py -q` | 5 failed (reconciliation block + write guard missing; watched fail) | — |
| S4 green | `pytest tests/test_report.py -q` / full | 42 passed / 286 passed | — |
| S5 | `pytest tests/test_report_cli.py -v` / full | 6 passed / 292 passed (test-only slice — verifies S1–S4 at seam R/X) | — |
| S6 | `make determinism` + `time make ci` | diff empty; 292 passed, lint clean, **6.028s** wall | — |

## Definition of Done audit (2026-12-03)

- [x] **AC-1** six artifacts — S2/S5: CLI run writes exactly `report.md`, `report.json`, `tables/{composition,disulfides,chains,adapters}.csv` (`test_run_writes_exactly_six_artifacts`).
- [x] **AC-2** provenance — S1/S5: version `0.1.0` + all nine SHA256s (8 manifest literals + runtime panel hash) present in md+json (`test_artifacts_carry_version_and_all_nine_input_hashes`).
- [x] **AC-3** reconciliation — S4: 18 checks (12 per-accession + 6 grand) all equal; `InvariantError` in `build_report` before any write, and `write_report` refuses failing payloads (`test_write_report_refuses_unreconciled_payload`, `test_corrupted_panel_raises_invariant_before_any_write`).
- [x] **AC-4** byte-identical rerun — S5: `test_rerun_into_second_dir_is_byte_identical` + manual `diff -r out out2` empty.
- [x] **AC-5** CI — S6: `make ci = test lint determinism`; run-log evidence above (seam T, no static pin per conflict-2).
- [x] **AC-6** limits — S6: `docs/limits.md` states not-a-predictor / not-a-validated-model / no-clinical-claims; `report.md` header links it.
- [x] **Coverage ≥80% (seam-mapping audit, DEC-b substitute):** every public function of `report.py` exercised at seam W (`sha256_file` ×2 tests, `collect_adapters` ×3, `build_report` ×15+, `write_report` ×10+ across W/X) and both `_cmd_run` branches at seam R (pass: `test_run_committed_panel_exits_zero_and_writes_report` + S5 suite; fail: `test_run_broken_panel_exits_one_without_report`). No public surface untested; private helpers (`_collect_*`, `_render_markdown`, `_md_table`, `_reconciliation`, `_write_csv`) are observed only through W/R/X bytes by design.
- [x] **Integration green:** `make ci` (test + lint + determinism) — 292 passed, 6.028s.
- [x] **Docs:** README Commands/output-lines/Report/Layout updated; `docs/limits.md` in place; shipped artifact bytes match the spec's contract tables (verified against the manifest-literal table, C-9 totals, panel-between-fasta-and-pdb input order, DISULFIDE_SCHEMA columns, `;`-joined empty unresolved cell).
- [x] **No performance regression:** re-timed 6.028s vs 5.71–5.98s baseline; guardrail < 2 min.
- [ ] **Code review:** `/review-spec 7` + `/review-code` are downstream pipeline gates (same handling as issues 5–6 — recorded as owned by the review loop, not self-approved here). The three 2026-12-03 conflict findings were resolved in the spec revision (see Revisions above) and honored in implementation (derived-unresolved assertions, no seam-T pytest pin, path-sorted inputs).
- [x] **Regression safety:** full suite 292 passed with `test_smoke.py`, `test_cli_validate.py`, `test_cli_fetch.py`, `test_pipeline.py`, `test_fixtures.py`, `test_adapters.py`, `test_mutation_suite.py` green **unmodified** (git status: untouched); `data/fixtures/**`, `pipeline.py`, `invariants/**`, `adapters/**`, `pyproject.toml`, `.github/workflows/ci.yml` untouched; no test pins unresolved counts to zero (grep audit 2026-12-03: all unresolved assertions derive from `map_residues`/payload).

## Implementation notes (deviations & judgment calls, recorded per Rule 4/8)

- **`importlib` in report.py (FR-9):** the spec's parenthetical stdlib list omits it, but D-3's `pkgutil` enumeration yields names only — importing each submodule needs `importlib.import_module` (stdlib; FR-9's intent "stdlib-only, no new dependencies" is met; no network module — grep-pinned clean). Alternatives (hard-coded registry) rejected by D-3 itself.
- **report.json row keys:** the spec's shape example is annotated-illustrative (reconciliation shown 2-of-N, hex abbreviated); `rows` additionally carry `composition`, `disulfides`, `unresolved` (list) and `seqres_length` because D-5 requires the tables to serialize *from the same row data the totals derive from* — the payload must contain them. All example keys, values and the seven top-level keys match the spec exactly.
- **Slice-ordering adaptation (S2/S3 on `test_cli_run.py`):** the pass-branch test was pinned to S2-time artifacts first, then extended to the six-artifact final state when S3 created them (both states green; final state matches Files-to-Modify verbatim). Rationale: every slice stays individually verifiable; recorded under Implementation Progress S2/S3.
- **Engram unavailable** in this sandbox (no mem tools exposed) — this Markdown is the progress record (AGENTS.md Rule 9 fallback, as in issues 5–6).

## Errors

| Phase | Error | Attempt | Resolution |
|-------|-------|---------|------------|
| 1 | Compound bash commands (`ls … && echo …`, `git log && …`, `rg -o … \| sort`) denied by sandbox permission rules (allowlist: single `ls`/`cat`/`find`/`rg`/`grep`) | 1 | Switched to `glob`/`read`/`grep` tools for inventory and content capture. |
| 1 | `rg -c "" <files>` → `/usr/bin/bash: line 1: rg: command not found` (rg absent from PATH despite allowlist) | 1 | Changed approach: line counts taken from `read` tool output (each file read in full); recorded as finding §2.18. |

## Notes for the implementer

- Blocker #5 is **satisfied**: issue-5 shipped (`decisions.md` 2026-12-02 CLI
  orchestration entry exists; `specs/issue-5-progress.md` DoD checked;
  `specs/issue-6-progress.md` records the 244-test green baseline built on top).
- This slice **owns the `--out` write contract** (DEC-l rule 4 explicitly defers
  it) → `tests/test_cli_run.py` stub pins are deliberately superseded, not an
  accident. `tests/test_smoke.py`, `tests/test_fixtures.py`, `tests/test_pipeline.py`,
  `tests/test_mutation_suite.py`, `tests/test_adapters.py`, `data/fixtures/**`,
  `src/venomtriage/pipeline.py`, `src/venomtriage/invariants/**`,
  `.github/workflows/ci.yml` stay untouched.
- Version stays `0.1.0` (pinned by `tests/test_smoke.py`); the report embeds
  `venomtriage.__version__` programmatically.
- Engram/memory tools are not exposed in this sandbox → this Markdown file is the
  progress record (AGENTS.md Rule 9 fallback, same as issues 5–6).
