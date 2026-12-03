# Findings: issue-7

Raw light spec content, captured verbatim before analysis, followed by raw codebase
state captured by direct reads this session (no interpretation).

## Source

- File: `specs/7.md` (41 lines, read in full 2026-12-03)
- Origin: GitHub Issue #7 — https://github.com/Gasta88/venomtriage/issues/7
- Captured: 2026-12-03

## §1 Complete Raw Content (verbatim)

```markdown
# 7
<!-- Source: GitHub Issue #7 https://github.com/Gasta88/venomtriage/issues/7 -->
## Title
Report rendering & reconciliation
## Body
## User story
As a user, I want a deterministic CSV + JSON + Markdown report with provenance, so that I can review triage results with full traceability.

## Goal
`venomtriage run --offline` produces `report.md`, `report.json`, and `tables/*.csv`. Report header contains input SHA256 and tool version. Report totals reconcile with table sums. Missing adapters are labeled (not implied). A second run into a different output directory produces byte-identical files.

## Constraints
- Deterministic: two runs must produce byte-identical output
- Provenance header: SHA256 of inputs + tool version
- `docs/limits.md` draft states tool is not a predictor or validated model
- Report labels missing adapters rather than implying a result

## Out of scope
- Network fetch
- Adapter implementations

## Blocked by
- #5

## Acceptance criteria
- [ ] `venomtriage run --offline --panel data/fixtures/panel.tsv --out out/` produces `report.md`, `report.json`, and `tables/*.csv`
- [ ] Report header contains SHA256 of each input fixture and tool version
- [ ] Report totals equal sum of table rows (reconciliation)
- [ ] Second run into `out2/` produces byte-identical files (`diff -r out/ out2/`)
- [ ] CI enforces byte-identical rerun (`make ci` runs twice and diffs)
- [ ] `docs/limits.md` states tool is not a predictor, not validated, no clinical language

## Foundry fit
- Fit: yes
- Why: Deterministic output, CI-enforced byte-diff, no external dependencies
- Needs before Ready: none
- Verification: `make ci` passes (includes byte-diff of two runs)

## Context
The report is the primary deliverable — CSV, JSON, and Markdown with full provenance. Every number must trace to an input hash and pinned tool version. Report totals must reconcile with table sums (invariant #7). Missing adapters are explicitly labeled. `docs/limits.md` must say the tool is not a predictor, not validated, and makes no clinical claims. Out of scope: network fetch, adapter implementations.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e16530e6c7a9 (as of 2026-11-29)
```

## §2 Supplementary Raw Data (codebase state, captured verbatim by reads this session)

### §2.1 `src/venomtriage/cli.py` (128 lines, read in full)

argparse surface already exists with `validate` / `run` / `fetch` subcommands. The
`run` subparser (lines 43–52) already accepts `--panel` (required), `--out`
(required), `--offline` (store_true). The current stub that this issue replaces
(lines 85–98), verbatim:

```python
def _cmd_run(panel, out):
    """Validate, then the stub-report notice (FR-5, D-3).

    `--out` is declarative in this slice: the stub names the directory,
    writes no files and creates no directories — the report-generation
    slice owns that contract. A validate failure never reaches the stub.
    """
    rc = _cmd_validate(panel)
    if rc != 0:
        print("run: FAILED — validate errors; report stub not reached")
        return rc
    print(f"run: report generation is stubbed — no files written to {out} "
          "(report is a separate slice)")
    return 0
```

Preserved CLI contracts (docstring lines 9–13): `--version` → stdout
`venomtriage 0.1.0`, exit 0; no args → stdout `Usage: venomtriage [--version]
<command>`, exit 1; invalid flag/subcommand → stderr usage, exit 2.
`main(argv=None) -> int` at line 110. Imports only `argparse`, `sys`, `pathlib`,
`venomtriage` (stdlib-only, FR-11 of issue-5).

### §2.2 `src/venomtriage/pipeline.py` (194 lines, read in full)

Public API (lines 60–71, 132–141), verbatim signatures:

```python
class ValidationResult(NamedTuple):
    checked: int  # rows × families actually run
    errors: list  # "{accession}: {family}: {detail}" — empty ⇒ pass
    notes: list   # unresolved-position reports (never affect exit code)

def validate_panel(panel_path, repo_root): ...
```

Module docstring (lines 24–27): "Stdlib-only (FR-11) … no network, **no writes**
— the module reads committed bytes under an explicit `repo_root` (D-4) and is
deterministic (panel-row order × fixed family order, FR-6)."
Manifest offsets read from `data/fixtures/manifest.json`
(`_MANIFEST_RELATIVE`, line 57). Per-row family order: composition → disulfides →
pdb-chains; composition failure short-circuits that row's downstream cells (D-1).

### §2.3 `src/venomtriage/__init__.py` (3 lines, verbatim)

```python
"""venomtriage — Pre-synthesis developability triage for venom peptides."""

__version__ = "0.1.0"
```

### §2.4 Adapter stubs (both 8 lines, verbatim)

`src/venomtriage/adapters/mhci.py`:

```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def predict_mhci(*args, **kwargs):
    raise ModuleNotFoundError(
        "MHCflurry not installed. "
        "Install with: pip install venomtriage[mhci]"
    )
```

`src/venomtriage/adapters/sasa.py`:

```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def compute_sasa(*args, **kwargs):
    raise ModuleNotFoundError(
        "FreeSASA/Biopython not installed. "
        "Install with: pip install venomtriage[structure]"
    )
```

`src/venomtriage/adapters/__init__.py` (1 line): `"""Stub modules for Phase 1."""`
— the package exposes no registry; the two stub modules are its only submodules
(glob of `src/venomtriage/adapters/**` this session: `__init__.py`, `mhci.py`,
`sasa.py`).

### §2.5 `data/fixtures/panel.tsv` (5 lines, verbatim; header + 4 rows)

```
accession	protein_name	organism	fasta_path	pdb_path
P60615	Alpha-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P60615.fasta	data/fixtures/pdb/P60615.pdb
P01391	Alpha-cobratoxin	Naja kaouthia	data/fixtures/fasta/P01391.fasta	data/fixtures/pdb/P01391.pdb
P01398	Kappa-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P01398.fasta	data/fixtures/pdb/P01398.pdb
P45639	Chlorotoxin	Leiurus quinquestriatus quinquestriatus	data/fixtures/fasta/P45639.fasta	data/fixtures/pdb/P45639.pdb
```

### §2.6 `data/fixtures/manifest.json` (118 lines, read in full)

`schema_version: "1"`, `generated: "2026-12-01"`. Arrays: `fixtures` (4 entries),
`structures` (3), `annotations` (1). SHA256 literals per panel file (64-hex, over
exact committed bytes — DEC-a):

| path | sha256 |
|------|--------|
| data/fixtures/fasta/P60615.fasta | 74c49144512ba0b9339fb99d94aa4b8b49667b15b67519f71a221a1e3683aa05 |
| data/fixtures/pdb/P60615.pdb | 66ff0f8dcdb37f5eb3bc8a5c4dc358b5b4d9b3b2b1dadbdd05f3f28816b6617f |
| data/fixtures/fasta/P01391.fasta | 69ace05c69cfb40178fa4c9c71adaa84740557f853346330c04193d0c58db7dc |
| data/fixtures/pdb/P01391.pdb | c3ffa8e60abe4c02c595bac8f1bec5d6d6752ff2d8785a9d3775b29a6fa010ec |
| data/fixtures/fasta/P01398.fasta | 92063951b9835a495d946761a6c6b57030d39a7c6771a7f9ec0b331c9e912d53 |
| data/fixtures/pdb/P01398.pdb | e7d5a4b4410a01c34d8444fcac7b996fc9937bca42d903c89b96c0a5c95fbee8 |
| data/fixtures/fasta/P45639.fasta | 9b4da0ec5491b6a2f639ff7bdc7a369246655db264299356708e9d6a2f0f6241 |
| data/fixtures/pdb/P45639.pdb | 032a870200d61c62b2dde50578a793d5f6272f11aba6e9532cf52af01fe2a53e |

Note: `panel.tsv` itself has **no manifest entry** (manifest covers fixture
files per DEC-a shape); its SHA256 must therefore be computed at report time.
`pdb_to_unp_offset` per accession: P60615 21, P01391 0, P01398 21, P45639 0.

### §2.7 `Makefile` (9 lines, verbatim)

```make
.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests
```

No determinism/rerun target exists. `.github/workflows/ci.yml` (23 lines, read in
full; path confirmed via glob this session) runs: checkout → setup-python 3.11 →
`pip install pytest` → `pip install -e .` → `venomtriage --version` → `make ci`.

### §2.8 `pyproject.toml` (20 lines, read in full)

`[project.scripts] venomtriage = "venomtriage.cli:main"`;
`[tool.pytest.ini_options] pythonpath = ["src"], testpaths = ["tests"]`;
no runtime dependencies; `requires-python = ">=3.11"`; version `0.1.0`.

### §2.9 `tests/test_cli_run.py` (92 lines, read in full) — stub pins this issue supersedes

- `test_run_committed_panel_exits_zero_and_stubs_report` (lines 55–63): asserts
  rc 0, `validate: PASS — 4 accessions × 3 families` in stdout,
  `"report generation is stubbed" in result.stdout`, and **`assert not out.exists()`**
  (issue-5 D-3/R-3 guard).
- `test_run_broken_panel_exits_one_without_stub_line` (lines 68–78): rc 1,
  `run: FAILED — validate errors; report stub not reached` in stdout,
  `"stubbed" not in result.stdout`, `assert not out.exists()`.
- Lines 83–92: missing `--out` / missing `--panel` → rc 2 (argparse), unaffected.
- Subprocess idiom (lines 20–31): `sys.executable -m venomtriage.cli` with
  `PYTHONPATH=<repo>/src` env injection, `cwd=REPO_ROOT`.

### §2.10 `tests/test_smoke.py` (40 lines, read in full)

Pins `--version` → rc 0 + `"0.1.0" in stdout`; no-args → rc 1 + stdout
startswith `Usage:`; `from venomtriage import __version__; __version__ == "0.1.0"`.
(→ a version bump would break these; the report must read `__version__`
programmatically rather than hard-coding a new literal.)

### §2.11 README.md (415 lines, read in full) — relevant sections

- Commands table line 33: `run … --out` — "`--out` is **declarative**: no files
  are written and no directories created — report generation is a separate slice."
- Output line formats block (lines 47–57) includes the two `run:` stub lines.
- Provenance policy (lines 157–172): "Silent data corruption must be structurally
  impossible: every number traces to a hashed input"; `.gitattributes` pins
  `eol=lf` for `.fasta/.pdb/.tsv/.json`.
- Layout tree (lines 69–112) lists all current src/test files; no `docs/` entry.
- Adapters section (lines 406–411): stubs raise `ModuleNotFoundError` with install
  hint; extras `[structure]`/`[mhci]` "forward-looking and not yet defined".

### §2.12 `decisions.md` (168 lines, read in full) — entries whose Scope names report generation

- **DEC-a** (2026-12-01, fixture layout): scope "all later issues that consume the
  panel or add fixtures". SHA256 over exact committed bytes; `.gitattributes`
  `eol=lf` for `.fasta/.pdb/.tsv/.json`.
- **DEC-b** (2026-12-01, CI lint stdlib-only): scope `Makefile`,
  `.github/workflows/ci.yml`. `make lint` = `python -m compileall -q src tests`.
- **DEC-c** (2026-12-01, packaging): scope "every later test-adding issue".
  `pythonpath=["src"]`; CI installs editable before `make ci`.
- **DEC-f** (2026-12-02, disulfide semantics): scope "every later slice that
  consumes `AnnotationConfidence` (physchem, structure, **report generation**)".
- **DEC-h** (2026-12-02, chain identity): scope "every later issue that selects or
  trusts a PDB chain (structure metrics, SASA adapters, **report generation**)".
- **DEC-i** (2026-12-02, numbering bridge): scope "every later structure-consuming
  slice (SASA adapters, … **report generation**) … must take mature positions from
  `ResidueMap.numbering`, never raw PDB resSeq".
- **DEC-k** (2026-12-02, 2QC1 isoform): scope "every later structure-consuming
  slice (SASA, physchem, **report**)".
- **CLI orchestration contract** (2026-12-02, Issue 5), rule (4) verbatim:
  "`run --out` is declarative — `run` validates, prints a stub-report line naming
  the out dir, and writes/creates **nothing** until the report slice owns that
  contract"; Scope: "the report-generation slice (**consumes `ValidationResult` +
  owns `--out` writes**)".

### §2.13 `docs/` directory — does not exist

Glob `docs/**` (this session) → no files. `docs/limits.md` must be created fresh.

### §2.14 `.gitignore` (10 lines, verbatim)

```
# Build / editable-install artifacts (extdocs issue-1: "keep them out of git")
build/
dist/
*.egg-info/
__pycache__/
*.py[cod]
.pytest_cache/
.coverage
.coverage.*
htmlcov/
```

No entry for report-output directories (`out/`, `.ci-out-*`).

### §2.15 Seam letters in use (grep over `specs/` + `tests/` this session)

A, B, C, D, E, F (issues 1–2), H, I, J, K, L, M (issue 3), N, O, P, Q (issue 4),
R, S, T (issue 5), V (issue 6). Grep for `seam U` / `seam W` → **0 matches**; U,
W, X, Y, Z free. Issue-5 spec C-9 established "this spec's seams start at R".

### §2.16 Baseline measurements + panel literals (recorded in prior progress/spec files, read this session)

- `specs/issue-6-progress.md` lines 60/76/99: `make ci` → **244 passed**,
  compileall rc 0, wall **5.71–5.98s** (guardrail < 2 min); prior 230 + 14 new.
- `specs/issue-5-spec.md` C-6 (independent literals from green panel suites):
  mature lengths **74 / 71 / 66 / 36** (P60615 / P01391 / P01398 / P45639);
  Cys **10 / 10 / 10 / 8**; SSBOND intrachain bonds **5 / 5 / 5 / 4**;
  `interchain_bonds == ()`; `unpaired_cys == ()`; confidence `annotated` for all
  four.
- `specs/issue-5-progress.md` line 113 (C-7 closed): panel `unresolved` measured
  per accession: P60615 **0**/74, P01391 **0**/71, P01398 **0**/66, P45639
  **0**/36 — all fully modeled.

### §2.17 `src/venomtriage/invariants/__init__.py` (47 lines, read in full)

Re-exports: `parse_fasta`, `parse_uniprot_tsv`, `resolve_mature`, `composition`,
`check_composition`, `validate_composition_table`, `AnnotationConfidence`,
`CysSite`, `Disulfide`, `intrachain`, `interchain`, `cysteine_framework`,
`validate_disulfides`, `pdb_chain_for_accession`, `parse_pdb_ssbonds`,
`DISULFIDE_SCHEMA`, `validate_disulfide_table`. `pdb_chains` symbols
(`parse_pdb`, `select_toxin_chain`, `verify_chain_identity`, `map_residues`,
`ResidueMap`) are **not** re-exported — established idiom is the module path
`venomtriage.invariants.pdb_chains` (pipeline.py lines 46–51 uses it).
`DISULFIDE_SCHEMA` columns: `accession, chain, start, end, kind` (README lines
292–297). `validate_disulfides` returns a `DisulfideReport` NamedTuple with
`confidence, cys_positions, intrachain_bonds, interchain_bonds, unpaired_cys,
other_chain_bonds` (README lines 236–243).

### §2.18 Sandbox constraints (this session)

Bash allowlist: single `ls`/`cat`/`find`/`rg`/`grep` commands only (compound
`&&`/pipe chains denied by permission rules); `rg` binary absent from PATH
(`rg -c` → "command not found") — the `grep`/`glob`/`read` tools were used
instead. No `git`/`python` execution available → live test-run verification is
impossible during spec authorship; baseline figures cited from
`specs/issue-6-progress.md` (§2.16).
