# Spec Progress: issue-5

## Phases
- [x] Phase 1: light spec data fetched → findings.md   Evidence: `specs/5.md` read in full (**42 lines**) and copied **verbatim** into `specs/issue-5-findings.md` §1; raw repo baseline appended as §2 via read/glob/grep inspection — `cli.py` verbatim (§2.1), `__init__.py` (§2.2), `pyproject.toml` entry-point/pytest config (§2.3), `Makefile` verbatim (§2.4), `ci.yml` steps (§2.5), invariants dir inventory + `__all__` (§2.6), public signatures via `grep "^def "` (§2.7), `panel.tsv` verbatim + fixture dirs via `ls` (§2.8), `test_smoke.py` contracts (§2.9), the three panel-test pipelines + `grep argparse` → 0 files (§2.10), `decisions.md` 11-entry scope table (§2.11), README/specs/seam-letter/`.gitignore` baseline facts (§2.12).
- [x] Phase 2: Requirements extracted                    Evidence: User story (verbatim), AC-1…AC-4 (4 criteria, verbatim from findings.md §1), FR-1…FR-11 (subcommand surface, three-family validate, exit-code contract incl. argparse rc-2 branch, specific-error format, run-stub semantics, offline/deterministic, fetch-stub, DEC-i NOTE rule, empty-panel rule, missing-panel rule, stdlib-only), NFRs (perf vs 2-min guardrail, no-network hermeticity, determinism, Py≥3.11, preserved smoke contracts, error-type discipline), out-of-scope (report files, network fetch) — all traced to findings.md §1/§2. Appended to `specs/issue-5-spec.md` "## Requirements".
- [x] Phase 3: Technical spec drafted                    Evidence: **Pre-Phase-3 decisions pass** — root `decisions.md` read in full (148 lines, 11 dated entries); applied: DEC-a/c/e/f/g/h/i **BINDING**, DEC-b followed, DEC-d/j/k indirect (spec header cites each). Codebase examined via read/glob/grep: `src/venomtriage/**` inventory (no argparse anywhere → C-1), `pyproject.toml` scripts (C-2), `invariants/__init__.py` `__all__` vs `pdb_chains` module-path import idiom (C-4), `tests/test_smoke.py` pinned contracts + PYTHONPATH env idiom (C-5), three panel-test pipelines + literal expectations 74/71/66/36, Cys 10/10/10/8, bonds 5/5/5/4 (C-6), verified tests never pin panel `unresolved == ()` → C-7 flagged NEEDS VERIFICATION for the implementer. Appended "## Technical Specification": C-1…C-9, design decisions D-1…D-5, 2 modify / 5 create, CLI + Python API contracts, no DB changes, no new external deps.
- [x] Phase 4: Implementation plan written               Evidence: 7 tracer-bullet slices (S1 composition-through-`validate_panel` tracer → S2 disulfides → S3 PDB-chains+NOTE → S4 `validate` subcommand → S5 `run` → S6 `fetch`+regression pins → S7 docs+gate) mapped onto AC-1…AC-4 + FR-1…FR-11; complexity 1–3 each (one fresh context per slice); file sets pairwise disjoint **except** declared chains pipeline.py S1→S2→S3 and cli.py S4→S5→S6 (shared files = Depends-On edges per dispatcher contract); "Blocked by #2/#3/#4 — SATISFIED" recorded with evidence (all three families implemented + green-tested, findings §2.6–§2.10); 6 risks R-1…R-6 (smoke-contract regression, unpinned unresolved counts, report scope creep, network creep, DEC-f strictness, message-coupling). Appended "## Implementation Plan".
- [x] Phase 5: Test strategy written                     Evidence: 3 declared seams (R CLI-process subprocess boundary w/ PYTHONPATH idiom, S `validate_panel` Python API, T `make ci`+CI-install gate); exact commands (`make ci`, focused 5-file pytest run, inner-loop seam-S run); **7 unit + 7 integration + 3 E2E + 6 edge cases**, each citing exactly one declared seam and an independent expected-value source (findings §2.8/§2.10 committed-data literals, §2.9 preserved contracts, DEC-f/DEC-i rulings, this spec's output formats — never recomputed from the code under test); no-network and no-files-written assertions placed at seam R; seam letters start at R after verifying A–Q are taken (findings §2.12). Appended "## Test Strategy".
- [x] Phase 6: Definition of Done written                Evidence: 9 DoD items — 6 template items (AC satisfaction mapped to S1–S7/seams R/S/T; ≥80% coverage on `cli.py`+`pipeline.py` via repo stdlib-trace idiom; CI integration via unchanged `ci.yml`; README Commands docs; perf vs 0.605s issue-2 baseline; code review incl. no-network/no-writes/untouched-fixtures checks) + 3 issue-specific gates (smoke-suite-passes-unmodified, C-7 unresolved-counts measurement, cross-issue decision recorded); Rule 6 gate note included. Appended "## Definition of Done".

## Decisions consulted
- **Pre-Phase-3 pass over root `decisions.md`** (full read; captured in findings.md §2.11) — **eleven** dated entries. Applied to this issue:
  - **DEC-a** (fixture layout/panel/manifest) — **BINDING**: CLI consumes `panel.tsv` + `manifest.json` `pdb_to_unp_offset`; schemas consumed, not re-derived; no fixture added.
  - **DEC-c** (packaging/pythonpath/CI install) — **BINDING**: console script already `venomtriage.cli:main`; new subprocess tests reuse the `PYTHONPATH=<repo>/src` idiom; no pyproject/CI change.
  - **DEC-e** (mature boundary from committed annotation) — **BINDING**: validate uses `resolve_mature(precursor, pdb_to_unp_offset)`.
  - **DEC-f** (strict Cys/2, explicit partial opt-in) — **BINDING**: CLI is a `validate_disulfides` caller → strict default; safe because panel SSBOND data is fully `annotated` (findings §2.10).
  - **DEC-g** (SSBOND annotation source now) — **BINDING**: disulfide family bonds via `parse_pdb_ssbonds(pdb, pdb_chain_for_accession(...))`, offline committed bytes.
  - **DEC-h** (strict chain identity via scan) — **BINDING**: PDB family consumes `select_toxin_chain`/`verify_chain_identity`, never chain letters.
  - **DEC-i** (SEQRES-anchored bridge; unresolved reported not raised) — **BINDING**: FR-8 NOTE channel; drives C-7 NEEDS-VERIFICATION for the implementer.
  - **DEC-b** (compileall lint) — **followed, not extended**. **DEC-d/DEC-j/DEC-k** — **indirect, no conflict** (1YI7/2QC1 stay test-level; CLI is panel-driven).
- **Post-Phase-6 recording:** new entry appended to root `decisions.md` — `## 2026-12-02 — CLI orchestration contract: collect-all validate, NOTE-vs-error split, declarative --out` (D-1…D-6 rulings; consumed by the future report-generation and real-fetch slices). Engram `mem_save` (type: decision, scope: global, topic_key: decision/5/cli-orchestration-contract) **not executed** — no memory tools in this sandbox; Markdown fallback per AGENTS.md Rule 9.

## Implementation Progress

> Tracker mode: Engram memory tools are **not available** in this sandbox (no `mem_save`
> tool in session) → Markdown fallback per AGENTS.md Rule 9 (already anticipated in the
> progress notes above).
>
> Sandbox note: the container initially shipped **no Python interpreter**. Installed
> `python3` (3.11.2 — satisfies `requires-python >=3.11`), `python3-pytest` (7.2.1) and
> `python-is-python3` (Makefile invokes bare `python`) via apt. Baseline verified green
> **before any change**: `python -m pytest tests/ -q` → **202 passed in 2.71s**.

- [x] S1: Composition tracer through `validate_panel` (`pipeline.py` + `tests/test_pipeline.py`)
      Evidence: red first (`ModuleNotFoundError: No module named 'venomtriage.pipeline'` — watched), then `python -m pytest tests/test_pipeline.py -q` → **4 passed**; full suite `python -m pytest tests/ -q` → **206 passed** (202 baseline + 4); `python -m compileall -q src tests` OK. Commit `09eee22`.
- [x] S2: Disulfide family in `validate_panel`
      Evidence: red watched (2 failed: committed-panel `checked 4 != 8`; odd-Cys row produced **no** disulfide error), then `python -m pytest tests/test_pipeline.py -q` → **5 passed**; full suite **207 passed**; compileall OK. Commit `37a3c4b`.
- [x] S3: PDB-chains family + NOTE channel (+ C-7 unresolved-count measurement)
      Evidence: red watched (5 failed — no pdb-chains family), then `python -m pytest tests/test_pipeline.py -q` → **9 passed**; full suite **211 passed**; compileall OK. Two test expectations corrected mid-loop per spec (see Errors). Commit `see git log (S3)`.
      **C-7 CLOSED (NEEDS VERIFICATION resolved):** measured `map_residues(...).unresolved` per panel accession on the committed fixtures — **P60615: 0 unresolved / 74 resolved (chain A); P01391: 0/71 (A); P01398: 0/66 (A); P45639: 0/36 (A)**. All four panel PDBs are fully modeled; committed-panel `notes` is empty *in practice*, but no test pins it (DEC-i posture kept — the NOTE channel is proven with a synthetic SEQRES-only mini-PDB in `test_unresolved_positions_land_in_notes_not_errors`).
- [x] S4: `validate` subcommand (argparse rewrite of `cli.py`) + seam-R tests
      Evidence: red watched (5 failed on legacy CLI), then `python -m pytest tests/test_cli_validate.py tests/test_smoke.py -q` → **8 passed** (smoke **unmodified**, C-5/R-1 gate holds); full suite **216 passed**; compileall OK. Manual run verified all four branches: PASS rc 0 / `--version` rc 0 / no-args stdout `Usage:` rc 1 / bogus rc 2 (stderr usage). Commit `see git log (S4)`.
- [x] S5: `run` subcommand + seam-R tests
      Evidence: red watched (2 behavior tests failed pre-implementation), then `python -m pytest tests/test_cli_run.py -q` → **4 passed** incl. the D-3/R-3 guard *out dir does not exist afterwards* (pass and fail branches); full suite **220 passed**; compileall OK. Commit `see git log (S5)`.
- [x] S6: `fetch` stub + regression pins + seam-R tests
      Evidence: red watched (2 fetch tests failed pre-implementation), then `python -m pytest tests/test_cli_fetch.py -q` → **6 passed** — stub message + rc 0 incl. nonexistent-panel edge, static no-network import guard over `cli.py`/`pipeline.py` (R-4), re-pinned `--version` rc 0 / no-args rc 1 `Usage:` / bogus rc 2 at seam R; `tests/test_smoke.py` still untouched and green; full suite **226 passed**; compileall OK. Commit `see git log (S6)`.
- [x] S7: README Commands section + Layout tree + `make ci` gate + coverage pass
      Evidence: README **Commands** section (flags table, exit-code table 0/1/2, output line formats, offline/determinism guarantees, `validate_panel` API pointer) + Layout tree (`pipeline.py`, 4 new test files, plus the pre-existing `pdb_chains.py`/issue-4 test entries the tree had missed) committed `1552c02`. Gate: `time make ci` → **229 passed in 3.32s / 3.63s wall** (guardrail 2 min; issue-2 baseline 0.605s was a 62-test suite — this suite is 230 tests, still ~30× under guardrail). Coverage via the repo stdlib `sys.settrace` idiom (harness `/tmp/opencode/cov_issue5.py`, no pytest-cov): **`pipeline.py` 64/64 = 100.0%**, **`cli.py` 52/54 = 96.3%** (missed: unreachable defensive `raise AssertionError` + the `if __name__` guard, which every seam-R subprocess run executes), **total 98.3% ≥ 80%**. Coverage pass closed two real gaps first (cli NOTE-print line → added seam-R pin `test_validate_prints_note_lines_without_failing`; manifest-missing + header-less-panel branches → seam-S pins + corrupt-fasta edge). Final suite **230 passed**, compileall OK. Commits `1552c02`, `9b99b44`.
- [x] CI install path (seam T, DEC-c): `pip install -e .` → `venomtriage --version` rc 0, `venomtriage validate --panel data/fixtures/panel.tsv` → PASS rc 0, `venomtriage fetch` → stub rc 0 (sandbox needed `--break-system-packages`, PEP 668; CI runner unaffected).

## Test Cycles

| Sub-task | Run | Result | Failures fixed |
|----------|-----|--------|----------------|
| S1 | pytest tests/test_pipeline.py (red) | collection error — module missing (expected) | — |
| S1 | pytest tests/test_pipeline.py (green) | 4 passed | — |
| S1 | pytest tests/ + compileall | 206 passed, compile OK | — |
| S2 | pytest tests/test_pipeline.py (red) | 2 failed, 3 passed (expected) | — |
| S2 | pytest tests/test_pipeline.py (green) | 5 passed | — |
| S2 | pytest tests/ + compileall | 207 passed, compile OK | — |
| S3 | pytest tests/test_pipeline.py (red) | 5 failed, 4 passed (expected) | — |
| S3 | pytest tests/test_pipeline.py (1st green attempt) | 7 passed, 2 failed | mini-PDB SEQRES column off-by-one; odd-Cys test needed ×2-family expectation (legit D-1 behavior) |
| S3 | pytest tests/test_pipeline.py (green) | 9 passed | — |
| S3 | pytest tests/ + compileall | 211 passed, compile OK | — |
| S4 | pytest tests/test_cli_validate.py (red) | 5 failed (legacy CLI, expected) | — |
| S4 | pytest tests/test_cli_validate.py + test_smoke.py | 8 passed | — |
| S4 | pytest tests/ + compileall | 216 passed, compile OK | — |
| S5 | pytest tests/test_cli_run.py (red) | 2 failed, 2 passed (expected) | — |
| S5 | pytest tests/test_cli_run.py (green) | 4 passed | — |
| S5 | pytest tests/ + compileall | 220 passed, compile OK | — |
| S6 | pytest tests/test_cli_fetch.py (red) | 2 failed, 4 passed (expected) | — |
| S6 | pytest tests/test_cli_fetch.py (green) | 6 passed | — |
| S6 | pytest tests/ + compileall | 226 passed, compile OK | — |
| S7 | make ci (gate) | 229 passed, 3.63s wall | — |
| S7 | stdlib trace coverage | cli 94.4% → gaps found | +NOTE-line seam-R pin, +manifest-missing & header-less seam-S pins |
| S7 | coverage re-run | cli 96.3%, pipeline 100%, total 98.3% | — |
| S7 | pytest tests/ (final) | 230 passed, compile OK | self-caught vacuous assert fixed (see Errors) |
| Gate | make ci (post self-review) | **230 passed in 4.85s / 5.3s wall**, compile OK | — |
| Gate | pip install -e . + console script | `--version`/`validate`/`fetch` all behave per contract | — |

## Errors
| Phase | Error | Attempt | Resolution |
|-------|-------|---------|------------|
| Phase 1 | `bash ls -la … \|\| echo` denied by sandbox permission rules (only bare `ls`/`cat`/`find`/`rg`/`grep` patterns allowed; chained commands fall to `bash: deny`) | 1 | Switched to the dedicated `glob` tool for directory listing; later bare `ls` calls permitted and used |
| Phase 3 | `bash grep -rn … ; echo ---; …` chained command denied by the same permission rule | 1 | Used the dedicated `grep` tool (3 parallel searches) instead of chained shell; results recorded as findings §2.10 |
| Phase 3 | `glob .github/workflows/*` returned no files despite the dir existing | 1 | Verified with bare `ls .github` + `ls .github/workflows` → `ci.yml` present; read it (findings §2.5) — hidden-dir glob limitation noted, not a repo anomaly |
| S3 | Test-local mini-PDB SEQRES line placed chain ID at index 10 (parser reads index 11) → `pdb-chains` error "unknown residue 'ET '" | 1 | Re-derived column map from `pdb_chains.py` docstring (serNum line[7:10], chain line[11], count line[13:17], names line[19]); fixed f-string to `f"SEQRES {ser:>3} A {total:>4}  {block}"` |
| S2→S3 | Odd-Cys row asserted `len(errors) == 1` (true at S2); after S3 the same mutated mature also breaches DEC-h identity → 2 errors | 1 | Updated expectation to the D-1 collect-all truth (disulfides + pdb-chains, family order) — matches the spec's "multiple failing families on the same accession" edge case; the X-residue row still yields exactly 1 error via the composition short-circuit |
| Impl | Sandbox had **no Python interpreter** (`python`/`python3` absent; `find / -name 'python*'` → nothing) — red-green runs impossible | 1 | `apt-get install python3 python3-pytest python-is-python3` (network available; Debian bookworm → Python 3.11.2, pytest 7.2.1 ≥ 7.0 so `pythonpath` ini works); baseline re-verified green (202 passed) before any code change |
| S7 | Self-caught test bug: a line-wrap mistake in `test_validate_prints_note_lines_without_failing` made `assert "<str>"` vacuous (asserting a bare literal) and the real check a no-op expression statement — the test passed without asserting stdout | 1 | Rewrote as a single continued assertion (`assert "…" \ "…" in result.stdout`) and re-ran: 6 passed with the real assertion; recorded as an anti-pattern catch (test anti-patterns rule) |

## Notes for the implementer (`/implement-spec 5`)
- Whole-issue gate **open**: Blocked-by #2/#3/#4 verified SATISFIED (header of spec + findings §2.6–§2.10).
- Red-first at seams S then R; `tests/test_smoke.py` and `data/fixtures/**` must stay untouched (DoD gate); close C-7 (measure panel `unresolved` counts) inside S3 and log here.
- No new decisions expected beyond the recorded one; if `run`/`fetch` semantics need to change, escalate via the three-option protocol before coding.

## DoD Gate (verified at end of implementation, 2026-12-02)

- [x] **AC-1** — `validate --panel data/fixtures/panel.tsv` runs all three families, rc 0; broken row → rc 1 + specific `validate: ERROR — {acc}: {family}:` lines
      Evidence: seams S (12 tests, `tests/test_pipeline.py`) + R (`tests/test_cli_validate.py` 6 tests) green; manual run `venomtriage validate --panel data/fixtures/panel.tsv` → `validate: PASS — 4 accessions × 3 families …`, rc 0.
- [x] **AC-2** — `run --offline --panel … --out out/` executes validate; report stubbed, nothing written
      Evidence: `tests/test_cli_run.py` 4 tests green incl. `assert not out.exists()` on both branches and stub-line absence on failure.
- [x] **AC-3** — `fetch --panel …` stub, no network, rc 0 (even for nonexistent panel)
      Evidence: `tests/test_cli_fetch.py` — subprocess rc 0 + message; static import guard (no `urllib/socket/http/requests` in `cli.py`/`pipeline.py`); manual run rc 0.
- [x] **AC-4** — `venomtriage --version` rc 0
      Evidence: `tests/test_smoke.py` (untouched) + re-pin `test_version_still_exits_zero` at seam R + post-`pip install -e .` console-script run.
- [x] **Coverage ≥ 80% on changed files** — stdlib `sys.settrace` idiom: `cli.py` 52/54 = 96.3% (missed: unreachable defensive raise + `__main__` guard executed by every seam-R subprocess), `pipeline.py` 64/64 = 100.0%.
- [x] **Integration gate** — `make ci` → **230 passed** + `compileall -q src tests` OK; `.github/workflows/ci.yml` untouched (git diff clean); CI install path proven locally (`pip install -e .` → console script works).
- [x] **API documentation** — README **Commands** section (flags, exit-code table, output formats, offline/determinism guarantees) + Layout tree updated (commit `1552c02`).
- [x] **No performance regression** — `make ci` wall 3.63s vs 2-min guardrail (issue-2 baseline 0.605s was a 62-test suite; current suite 230 tests, ~30× under guardrail).
- [ ] **Code review approved** — downstream review loop (`/review-spec`/`/review-code`); implementer-embedded checks all green: no network imports (static test), no writes to `--out` (seam-R assert), `tests/test_smoke.py` + `data/fixtures/**` + `pyproject.toml` + `Makefile` + `ci.yml` untouched (`git diff 5350b0a..HEAD --name-only` → none).
- [x] **Preserved-contract gate** — `tests/test_smoke.py` passes **unmodified** in every run (3 tests; `git diff` shows zero changes).
- [x] **C-7 closed** — panel `unresolved` measured per accession: P60615 0/74, P01391 0/71, P01398 0/66, P45639 0/36 (all fully modeled); no test invents an `unresolved == ()` assertion for committed data — NOTE channel pinned with synthetic SEQRES-only mini-PDB at seams S and R.
- [x] **Cross-issue decision recorded** — `decisions.md` `## 2026-12-02 — CLI orchestration contract …` committed (`623ded9`); Engram `mem_save` skipped — memory tools unavailable in sandbox (AGENTS.md Rule 9 fallback, logged above).

### Implementation interpretation note (spec fidelity)
- **Composition short-circuit (D-1 refinement):** a row whose *composition* cell fails does not run the disulfide/pdb-chains cells — both consume exactly the mature chain composition just rejected, so their failures would be derivative noise; the spec's own test expectations require this (X-residue row must yield **exactly one** error at seam S while the 1YI7 row yields **two**). `checked` counts cells actually run, per the spec's `ValidationResult` comment. Independent failures still collect all (rows are never short-circuited).
- **Review remediation (spec-fidelity finding, 2026-12-02):** the behavior above was correct in `pipeline.py` but *undocumented* in the two normative prose surfaces — `decisions.md` rule (1) ("every (panel-row × family) cell runs … never fail-fast") and the README Commands row ("collects all failures, never fail-fast (D-1)") contradicted it. Amended both to state the composition short-circuit as the sole exception (downstream families consume the rejected mature chain; other rows still run every cell). Docs-only change; no test asserts on this prose.
      Evidence: `python -m pytest tests/ -q` → **230 passed in 2.78s** (unchanged); `rg "collects all|never fail-fast|..." tests/` → NO_MATCHES (no doc-text coupling).
