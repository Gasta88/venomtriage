# Spec Progress: issue-1

## Phases
- [x] Phase 1: light spec data fetched → findings.md   Evidence: `specs/1.md` read in full (44 lines) and copied verbatim into `specs/issue-1-findings.md` §1; raw repo baseline (12-file inventory + contents of 10 scaffold files, env facts) appended as §2 via read/glob/find/cat/rg inspection.
- [x] Phase 2: Requirements extracted                    Evidence: User story (verbatim), 7 unique ACs (light-spec duplicate `make ci` noted), FR-1…FR-8, NFRs (offline CI, stdlib-only, provenance, MIT, Py≥3.11), out-of-scope — all traced to findings.md §1 line refs; appended to `specs/issue-1-spec.md` "## Requirements".
- [x] Phase 3: Technical spec drafted                    Evidence: Codebase examined — findings.md §2.3 verbatim contents of all 10 scaffold files (pyproject.toml, Makefile, ci.yml, cli.py, __init__.py, adapters/*, test_smoke.py, README.md); `glob **/*` (12 files, no conftest/LICENSE/data/decisions.md); `find` on setuptools 66.1.1 (no `backends/` module → C-1); `rg` for fixture/manifest/panel refs (0 hits → C-5/C-6). Appended "## Technical Specification" with C-1…C-8 assessment, 4 modify / 9 create entries, 5 API/data contracts, no DB changes, deps table. decisions.md consultation: file absent at the Phase-1 baseline snapshot → no constraints applied *at that time*; **revised 2026-12-01** — the file now exists with four 2026-12-01 `Issue: 1` entries that govern this spec (see "Decisions consulted" and "Revisions").
- [x] Phase 4: Implementation plan written               Evidence: 5 tracer-bullet slices (S1 package/licence, S2 fixtures+manifest+panel, S3 adapter contract tests, S4 CI gate, S5 docs) mapped 1:1 onto AC-1…AC-7 + C-1…C-8; rationale: slice count minimized to the light spec's 8 ACs with pairwise-disjoint file sets enabling `--max-parallel 3` wave {S1,S2,S3} → S4 → S5; "Blocked by: None" recorded from findings.md §1; 6 risks (R-1…R-6) with mitigations incl. no-fabrication rule for fixtures.
- [x] Phase 5: Test strategy written                     Evidence: 6 declared seams (A CLI process, B import API, C adapter functions, D committed data contract, E make ci gate, F editable install); 7 unit + 4 integration + 1 E2E + 4 edge-case cases, each citing exactly one declared seam and an independent expected-value source (AC literals / manifest literals / format conventions / frozen current behavior); exact commands `make ci`, focused pytest runs, `pip install -e . && venomtriage --version`; all offline.
- [x] Phase 6: Definition of Done written                Evidence: 8 DoD items — 6 template items (AC-satisfaction, ≥80% coverage with scope rationale, CI integration, docs, perf baseline, review) + provenance audit + decisions-recorded gate; each mapped to plan slices/ACs/seams; Rule 6 gate note included.
- [x] Post-Phase 6: cross-issue decisions recorded       Evidence: "Would another team benefit?" → YES (layout, lint, packaging, and fixture-provenance rules bind all Phase 2+ issues). Created root `decisions.md` with 4 dated entries (2026-12-01: fixture layout/panel schema; stdlib-only lint; build_meta+pythonpath+CI editable install; UniProt-xref PDB selection). Engram `mem_save` unavailable in sandbox (see Engram note) → file-only per fallback rule.

## Decisions consulted
- **Revised 2026-12-01 (spec-conflict fix):** repo root `decisions.md` **exists** and carries four dated entries (all `2026-12-01`, `Issue: 1`) that are the **governing constraints** for this spec — DEC-a *Fixture layout, panel.tsv schema, and manifest location*; DEC-b *CI lint gate stays stdlib-only (`compileall`), no ruff/flake8*; DEC-c *Packaging: canonical `setuptools.build_meta` backend, pytest `pythonpath=["src"]`, editable install in CI*; DEC-d *PDB fixture selection strictly via UniProt cross-refs*. Verified via `grep -n "^Issue:\|^## 2026" decisions.md` (4 entries, all `Issue: 1`) and full read of the file. The spec's approach agrees with every entry's Decision text.
- *History:* the original Pre-Phase-3 check recorded `decisions.md` as absent (`ls -a` / `glob **/*` at Phase-1 baseline — accurate then); the file was created post-Phase 6 (see Post-Phase 6 line above) with exactly these four entries, so the "does not exist / no prior constraints apply" reading is superseded.

## Revisions
- **2026-12-01 — decisions.md existence conflict (spec-conflict loop → spec-analyst revision).** `specs/issue-1-spec.md` asserted root `decisions.md` "does not exist" and directed DEC-a…DEC-d to be *appended* after Phase 6, but the file exists with all four Issue-1 decisions already recorded (dated 2026-12-01). The spec's technical approach matched every entry; only the existence claim and the append step were wrong. Changes made (spec only — no code, no `decisions.md` edit):
  1. `## Technical Specification` "Decisions consulted (Pre-Phase 3)" note → rewritten to cite the four existing 2026-12-01 entries as governing constraints (with a reconciliation note for the stale §2.1 baseline reading).
  2. `## Implementation Plan` post-Phase-6 line → "confirm the existing entries cover DEC-a…DEC-d; append only any gap"; removed the "(it does not exist yet)" parenthetical.
  3. `## Definition of Done` "Cross-issue decisions recorded" box → "confirm the four existing entries cover DEC-a…DEC-d; append only any gap, never duplicate."
  Inline `DEC-a`/`DEC-c`/`DEC-d` references (Files-to-Create rows, API-contract note, S2, R-4) left unchanged — still valid, now resolving to the existing entries.

## Engram
- `mem_save` / `mem_search` tools are not available in this sandbox (not in toolset). Per AGENTS.md Rule 9 fallback: Markdown `progress.md` is authoritative; cross-issue decisions go to root `decisions.md` only.

## Errors
| Phase | Error | Attempt | Resolution |
|-------|-------|---------|------------|
| 1 | Bash denied: compound command `ls … && echo … && ls …` violated sandbox allow-list (only single commands starting with `ls`/`cat`/`find`/`rg`/`grep` are permitted) | 1 | Switched to single allow-listed commands; used `glob`/`read` tools for the rest |
| 1 | Bash denied: `git branch --show-current …` — `git` is not in the sandbox allow-list | 1 | Branch/base info taken from task brief + `ci.yml` lines 5–7 (trigger branches `main`, `ai/integration`); recorded as a finding, not re-derived |
| 1 | `cat /home/agent/workspace/.git/HEAD` → "Not a directory" | 1 | `.git` is a gitdir pointer file; read via `cat .git` → Code Foundry worktree `feat-1` of repo `venomtriage` |
| 3 | Cannot empirically run `pip install -e .` / `pytest` in this sandbox (bash allow-list excludes them) | 1 | Spec keeps all such claims as implementer verification steps with red-first tests; static evidence recorded instead: local setuptools 66.1.1 has no `setuptools/backends/` module (`find … -path "*backend*"` → empty), so `build-backend = "setuptools.backends._legacy:_Backend"` is unverifiable and treated as suspect |
| impl/S1 | `pytest tests/` after `pythonpath=["src"]`: subprocess seam-A test still failed — pytest's pythonpath does not reach `sys.executable -m …` children | 1 | Test now injects `PYTHONPATH=<repo>/src` into the subprocess env (minimal change preserving seam A + the spec's "green without install" requirement); logged as deviation in Implementation Progress |
| impl/Coverage | First `--cov` run showed `cli.py` 0% (subprocess untraced); legacy `COVERAGE_PROCESS=startfile` hook silently no-op in coverage 7.x (no debug file even with `COVERAGE_DEBUG`) | 2 | Read `coverage.process_startup` source → modern trigger is `COVERAGE_PROCESS_START=<rc file>`; re-ran with `.pth` + rc → `cli.py` 100% |

## Notes
- Spec file: `specs/issue-1-spec.md` (written progressively, Phases 2–6).
- Findings file: `specs/issue-1-findings.md`.
- This progress file tracked spec authorship (Phases 1–6); the "Implementation Progress" section below was appended by `/implement-spec 1` (spec-implementer).

## Implementation Progress
<!-- appended by /implement-spec 1 (spec-implementer), 2026-12-01. Engram mem_save unavailable in sandbox (not in toolset) → Markdown fallback per AGENTS.md Rule 9. -->
- [x] S1: Installable package + licence + test importability
      Red (watched fail): `python3 -m pytest tests/test_smoke.py` → 2 failed (`ModuleNotFoundError: No module named 'venomtriage'`, confirms C-2); `/tmp/opencode/s1venv/bin/pip install -e .` → build error `ModuleNotFoundError: No module named 'setuptools.backends'` (confirms C-1; Risk R-2 resolved — backend string is genuinely broken, not merely non-canonical).
      Green: `pyproject.toml` — backend → `setuptools.build_meta`, added `license = {text = "MIT"}` + MIT classifier (spec-literal form; extdocs SETTLING note: deprecated-but-working under the spec's `>=68` pin — spec wins, warning accepted), added `[tool.pytest.ini_options] pythonpath=["src"], testpaths=["tests"]`; created `LICENSE` (MIT, "Copyright (c) 2026 Francesco Gastaldello").
      Evidence: `python3 -m pytest tests/ -v` → **3 passed** without install (incl. new seam-A edge `test_cli_no_args_exits_one`); clean-venv `pip install -e .` → "Successfully installed venomtriage-0.1.0"; `venomtriage --version` → `venomtriage 0.1.0`, exit 0 (AC-1, AC-2).
      Deviation note (logged per Rule 4): `tests/test_smoke.py` subprocess test now passes `PYTHONPATH=<repo>/src` in its env — pytest's `pythonpath` ini does not reach subprocesses, and the spec's own S1 verification ("pytest green **without** install") is unsatisfiable otherwise. Seam A preserved (process boundary, exit code + stdout); assertions unchanged.
- [x] S2: Protein fixtures + manifest + panel + data-contract tests
      Red (watched fail): `python3 -m pytest tests/test_fixtures.py -v` → **14 failed** (files absent, C-5).
      Green: fetched once at implementation time (network allowed only here, per offline-CI constraint): 4 UniProt canonical FASTAs (`rest.uniprot.org/uniprotkb/{ACC}.fasta`), 4 entry JSONs for name/organism/PDB-xrefs (FR-8 — values read from fetched entries, not memory), 4 RCSB legacy PDBs (`files.rcsb.org/download/{ID}.pdb`, `/download` per extdocs) using DEC-d first-listed PDB xref: P60615→**1ABT**, P01391→**1CTX**, P01398→**1KBA**, P45639→**1CHL**. Wrote `panel.tsv` (DEC-a header + 4 rows), `manifest.json` (schema_version 1, generated/retrieved 2026-12-01 = actual retrieval date, SHA256 over exact committed bytes), `.gitattributes` (`eol=lf` for .fasta/.pdb/.tsv/.json, Risk R-5).
      Risk R-3 resolved by fetched data: entry names are Alpha-bungarotoxin / Alpha-cobratoxin / Kappa-bungarotoxin / Chlorotoxin — matching the Context mapping α-BTX/α-CTX/κ-BTX/chlorotoxin. Risk R-4 not triggered (every accession had ≥1 PDB xref).
      Evidence: `python3 -m pytest tests/test_fixtures.py -v` → **14 passed** offline (AC-4, AC-5, AC-6; seams D incl. edge cases no-extra-rows / no-dangling-paths / hash-drift).
      Provenance audit (DoD): re-fetched 2 of 8 `source_url`s (P60615.fasta, P01398.pdb); live SHA256 == manifest SHA256 for both (`74c49144512ba0b9…`, `e7d5a4b4410a01c3…`).
- [x] S3: Adapter stub contract tests
      Wrote `tests/test_adapters.py` pinning C-6 (AC-7): both stubs raise `ModuleNotFoundError` with `match="pip install"` (pytest-raises contract form per extdocs). No `src/` change needed — stubs already conform (spec anticipated green-on-arrival for this slice).
      Evidence: `python3 -m pytest tests/test_adapters.py -v` → **2 passed**. Non-vacuity check: negative control run (hint-less `ModuleNotFoundError` message) → `AssertionError` raised by the same `pytest.raises(..., match=...)` shape → "NEG-CONTROL OK: hint-less message fails the contract test".
- [x] S4: CI gate hardening
      `Makefile` `lint:` → `python -m compileall -q src tests` (C-3; DEC-b stdlib-only, no ruff); `.github/workflows/ci.yml` — inserted `pip install -e .` after `pip install pytest` and a `venomtriage --version` step before `make ci` (exercises AC-1/AC-2 in the required gate; DEC-c). Triggers/permissions untouched (C-7).
      Evidence: `time make ci` → **19 passed** (pytest) + compileall silent-success, **0.343s** wall (perf baseline for DoD "<2 min" guardrail; NFR marked NEEDS VERIFICATION at authoring — now recorded). Workflow YAML: actionlint absent in sandbox → PyYAML `safe_load` parse (venv) succeeded; printed step list confirms order checkout → setup-python → `pip install pytest` → `pip install -e .` → `venomtriage --version` → `make ci` (AC-3, seam E).
- [x] S5: Docs
      `README.md` rewritten: quickstart (`pip install -e .` / `venomtriage --version` / `make ci`), repo + fixture layout, panel.tsv column table (DEC-a schema), manifest.json example (schema per spec), provenance policy (offline CI, SHA256-of-committed-bytes, UniProt-xref PDB selection, "never commit academic-tool outputs", `.gitattributes` eol=lf), adapter-stub note (forward-looking `[structure]`/`[mhci]` extras, per spec API-contract note), MIT licence note.
      Evidence: every command in README was executed in S1–S4 and matches committed files (`venomtriage --version` → `venomtriage 0.1.0`; `make ci` re-run after README → **19 passed**, lint silent).
      Hygiene addition beyond the spec Files list (justified, logged): `.gitignore` for `build/`, `dist/`, `*.egg-info/`, `__pycache__/`, `.pytest_cache/`, `.coverage*` — extdocs setuptools section: "Editable/build runs create build/, dist/, *.egg-info — keep them out of git"; verified `git status --short` shows none of these as committable.

## Coverage measurement (DoD item 2)
`pytest --cov=src/venomtriage` run in a dev venv (pytest/pytest-cov = dev-env tools; runtime stays stdlib-only). Seam-A subprocess CLI tests are invisible to in-process tracing, so coverage's documented subprocess hook was enabled in the venv only (`.pth` → `coverage.process_startup()` + `COVERAGE_PROCESS_START` pointing at a `parallel = true` rc; note: legacy `COVERAGE_PROCESS=startfile` is a no-op in coverage 7.x — diagnosed via `inspect.getsource`). Result: **`src/venomtriage/*` = 100%** (`__init__.py` 1/1, `cli.py` 10/10 incl. subprocess-traced main, `adapters/sasa.py` 2/2, `adapters/mhci.py` 2/2, `adapters/__init__.py` 0 stmts); 19 passed. Exceeds the ≥80% DoD bar. Repo left clean: `.coverage*` removed + gitignored.

## Definition of Done gate (implementation pass, 2026-12-01)
- [x] **All acceptance criteria satisfied** — AC-1: clean-venv *and* clean-clone `pip install -e .` → "Successfully installed venomtriage-0.1.0". AC-2: `venomtriage --version` → `venomtriage 0.1.0`, exit 0 (console script + subprocess seam-A tests). AC-3: `make ci` green (19 passed + compileall) in workspace and in a fresh clone. AC-4/5/6: `tests/test_fixtures.py` 14 green offline over the committed panel + 8 fixtures + manifest. AC-7: `tests/test_adapters.py` 2 green (negative control proved non-vacuous).
- [x] **Unit test coverage ≥ 80% for changed files** — 100% of `src/venomtriage/*` runtime code (see Coverage measurement above); data/config files gated at seams D/E/F per the DoD's own scope note.
- [x] **Integration tests passing in CI** — *locally verified at the exact CI boundary*: fresh `git clone` → `pip install pytest` → `pip install -e .` → `venomtriage --version` (exit 0) → `make ci` → 19 passed, 0.293s. The remote Actions run necessarily follows the governor's push (implementer never pushes, Foundry Push Protocol) — first green on `ai/integration` is the remaining external confirmation.
- [x] **API documentation updated** — README covers install/quickstart, `--version` contract, panel.tsv + manifest.json schemas, fixture layout, provenance/offline policy, MIT licence; every command in it was executed.
- [x] **No performance regressions** — `make ci` wall time **0.343s** (workspace) / **0.293s** (clean clone) vs the <2 min guardrail; recorded as the Phase-1 baseline.
- [ ] **Code review approved** — owned by the downstream `/review-code` stage (three reviewers + filter), not self-certifiable by the implementer; implementation left commit-clean for it (5 slice commits: S1 `b15aa7e`, S2 `41893f8`, S3 `b709dd7`, S4 `df64a0a`, S5 `8345752`).
- [x] **Provenance audit passed** — 2 of 8 `source_url`s (P60615.fasta, P01398.pdb) re-fetched at implementation time; live SHA256 == manifest for both. Fixture *selection* auditable via DEC-d rule (first-listed UniProt PDB xref: 1ABT/1CTX/1KBA/1CHL recorded in manifest).
- [x] **Cross-issue decisions recorded** — confirmed by full read of root `decisions.md`: the four 2026-12-01 `Issue: 1` entries map 1:1 to DEC-a (fixture layout/panel/manifest/eol), DEC-b (compileall lint), DEC-c (build_meta/pythonpath/CI install+version steps), DEC-d (UniProt-xref PDB selection). Implementation followed every entry; **no gap found → nothing appended** (spec's post-Phase-6 instruction: never duplicate). The two implementation-time deviations (test_smoke PYTHONPATH env, `.gitignore`) are slice-level mechanics, not cross-issue rulings — documented above instead.

## Test cycles (fallback table — Engram unavailable in sandbox)
| Sub-task | Run | Result | Failures fixed |
|----------|-----|--------|----------------|
| S1 red | `pytest tests/test_smoke.py` | 2 failed (ModuleNotFoundError — C-2) | — |
| S1 red | `pip install -e .` (clean venv) | build error: `No module named 'setuptools.backends'` (C-1, R-2 resolved) | — |
| S1 green | `pytest tests/` (no install) | 2 passed → subprocess test still failed → PYTHONPATH env fix + edge test added → **3 passed** | 1 (subprocess not covered by pytest pythonpath) |
| S1 verify | clean-venv `pip install -e .` + `venomtriage --version` | installed; `venomtriage 0.1.0`, exit 0 | 0 |
| S2 red | `pytest tests/test_fixtures.py` | **14 failed** (files absent — C-5) | — |
| S2 green | `pytest tests/test_fixtures.py` (offline) | **14 passed** | 0 |
| S2 audit | re-fetch 2/8 source_urls, compare SHA256 | both match | 0 |
| S3 green | `pytest tests/test_adapters.py` | **2 passed** | 0 |
| S3 control | hint-less message vs `match="pip install"` | AssertionError → test non-vacuous | 0 |
| S4 green | `time make ci` | **19 passed**, lint silent, 0.343s | 0 |
| S4 verify | PyYAML parse of ci.yml (actionlint absent) | OK; step order confirmed | 0 |
| Coverage | `pytest --cov=src/venomtriage` + subprocess hook | 100% of runtime code (first attempt 33%: legacy env var no-op → fixed with `COVERAGE_PROCESS_START`) | 1 |
| E2E | fresh clone → install → version → `make ci` | all green, 0.293s | 0 |






