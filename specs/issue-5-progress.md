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

- [ ] S1: Composition tracer through `validate_panel` (`pipeline.py` + `tests/test_pipeline.py`)
- [ ] S2: Disulfide family in `validate_panel`
- [ ] S3: PDB-chains family + NOTE channel (+ C-7 unresolved-count measurement)
- [ ] S4: `validate` subcommand (argparse rewrite of `cli.py`) + seam-R tests
- [ ] S5: `run` subcommand + seam-R tests
- [ ] S6: `fetch` stub + regression pins + seam-R tests
- [ ] S7: README Commands section + Layout tree + `make ci` gate + coverage pass

## Test Cycles

| Sub-task | Run | Result | Failures fixed |
|----------|-----|--------|----------------|

## Errors
| Phase | Error | Attempt | Resolution |
|-------|-------|---------|------------|
| Phase 1 | `bash ls -la … \|\| echo` denied by sandbox permission rules (only bare `ls`/`cat`/`find`/`rg`/`grep` patterns allowed; chained commands fall to `bash: deny`) | 1 | Switched to the dedicated `glob` tool for directory listing; later bare `ls` calls permitted and used |
| Phase 3 | `bash grep -rn … ; echo ---; …` chained command denied by the same permission rule | 1 | Used the dedicated `grep` tool (3 parallel searches) instead of chained shell; results recorded as findings §2.10 |
| Phase 3 | `glob .github/workflows/*` returned no files despite the dir existing | 1 | Verified with bare `ls .github` + `ls .github/workflows` → `ci.yml` present; read it (findings §2.5) — hidden-dir glob limitation noted, not a repo anomaly |

## Notes for the implementer (`/implement-spec 5`)
- Whole-issue gate **open**: Blocked-by #2/#3/#4 verified SATISFIED (header of spec + findings §2.6–§2.10).
- Red-first at seams S then R; `tests/test_smoke.py` and `data/fixtures/**` must stay untouched (DoD gate); close C-7 (measure panel `unresolved` counts) inside S3 and log here.
- No new decisions expected beyond the recorded one; if `run`/`fetch` semantics need to change, escalate via the three-option protocol before coding.
