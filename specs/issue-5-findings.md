# Findings: issue-5

## §1 Light spec — verbatim

Source: `specs/5.md` (42 lines), itself mirrored from GitHub Issue #5 —
https://github.com/Gasta88/venomtriage/issues/5. Copied verbatim, no
interpretation (skill rule 2: data before analysis).

```markdown
# 5
<!-- Source: GitHub Issue #5 - https://github.com/Gasta88/venomtriage/issues/5 -->

## Title
CLI entry points

## Body
## User story
As a user, I want CLI commands to run the pipeline end-to-end, so that I can execute validation and report generation from the command line.

## Goal
Wire up `venomtriage validate` (runs all invariant checks and reports errors), `venomtriage run` (orchestrates validate → report, offline), `venomtriage fetch` (stub, no network), and `venomtriage --version`. The run command is a stub until report rendering is complete.

## Constraints
- `run` is offline and deterministic; only `fetch` touches network
- `fetch` is a stub in this slice — real implementation deferred to Phase 2+
- No network calls in CI

## Out of scope
- Report file generation (separate slice)
- Network fetch implementation

## Blocked by
- #2
- #3
- #4

## Acceptance criteria
- [ ] `venomtriage validate --panel data/fixtures/panel.tsv` runs composition, disulfide, and PDB invariants; exits 0 if all pass, 1 with specific errors if any fail
- [ ] `venomtriage run --offline --panel data/fixtures/panel.tsv --out out/` executes validate pipeline; report generation is stubbed
- [ ] `venomtriage fetch --panel data/fixtures/panel.tsv` is a stub (no network, prints message)
- [ ] `venomtriage --version` exits 0

## Foundry fit
- Fit: yes
- Why: CLI wiring, no network, stdlib-only
- Needs before Ready: none
- Verification: `make ci` passes

## Context
The CLI is the orchestrator — no DAG or external runtime. Three commands: `fetch` (network, refreshes cache/manifest), `run` (offline, deterministic, produces report), `validate` (invariants only, used by CI). In this slice, `run` orchestrates validate but stubs report output; `fetch` is a no-op. Out of scope: report generation, network fetch.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e6c7a9 (as of 2026-11-29)
```

## §2 Repo baseline — raw inspection (read/glob/grep only, 2026-12-02)

### §2.1 `src/venomtriage/cli.py` — verbatim (16 lines)

```python
"""CLI entry point."""

from venomtriage import __version__


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--version":
        print(f"venomtriage {__version__}")
        sys.exit(0)
    print("Usage: venomtriage [--version] <command>")
    sys.exit(1)


if __name__ == "__main__":
    main()
```

Hand-rolled argv inspection; **no** `argparse`, **no** subcommands. Two observable
contracts: `--version` → stdout `venomtriage 0.1.0`, exit 0; anything else
(including no args) → stdout `Usage: venomtriage [--version] <command>`, exit 1.

### §2.2 `src/venomtriage/__init__.py` — verbatim (3 lines)

```python
"""venomtriage — Pre-synthesis developability triage for venom peptides."""

__version__ = "0.1.0"
```

### §2.3 `pyproject.toml` — relevant lines (20 lines total)

- `[build-system]`: `requires = ["setuptools>=68.0"]`, `build-backend = "setuptools.build_meta"` (DEC-c).
- `[project]`: `name = "venomtriage"`, `version = "0.1.0"`, `requires-python = ">=3.11"`.
- `[project.scripts]`: `venomtriage = "venomtriage.cli:main"` (line 16) — console
  script already points at `cli:main`.
- `[tool.pytest.ini_options]`: `pythonpath = ["src"]`, `testpaths = ["tests"]` (DEC-c).
- **No third-party runtime dependencies declared.**

### §2.4 `Makefile` — verbatim (9 lines)

```make
.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests
```

### §2.5 `.github/workflows/ci.yml` — steps (23 lines)

checkout → setup-python 3.11 → `pip install pytest` → `pip install -e .` →
`venomtriage --version` → `make ci` (DEC-c: the installed console script is
exercised by the required gate before `make ci`).

### §2.6 `src/venomtriage/invariants/` — file inventory (glob)

```
src/venomtriage/invariants/__init__.py   (47 lines — public re-exports)
src/venomtriage/invariants/parsers.py
src/venomtriage/invariants/composition.py
src/venomtriage/invariants/disulfides.py
src/venomtriage/invariants/pdb_records.py
src/venomtriage/invariants/pdb_chains.py
```

`invariants/__init__.py` `__all__` (verbatim): `parse_fasta`, `parse_uniprot_tsv`,
`resolve_mature`, `composition`, `check_composition`, `validate_composition_table`,
`AnnotationConfidence`, `CysSite`, `Disulfide`, `intrachain`, `interchain`,
`cysteine_framework`, `validate_disulfides`, `pdb_chain_for_accession`,
`parse_pdb_ssbonds`, `DISULFIDE_SCHEMA`, `validate_disulfide_table`.
**Note:** `pdb_chains` symbols (`parse_pdb`, `verify_chain_identity`,
`select_toxin_chain`, `map_residues`, `ResidueMap`, `THREE_TO_ONE`) are **not**
re-exported in `__init__.py`; `tests/test_invariants_structure_panel.py` imports
them from `venomtriage.invariants.pdb_chains` directly (module-path import is the
established idiom for issue-4 symbols).

### §2.7 Public invariant function signatures (grep `^def ` over the five modules)

```
composition.py:  resolve_mature(precursor, signal_start)
                 composition(sequence)
                 check_composition(counts, mature_length)
                 validate_composition_table(rows, schema=COMPOSITION_SCHEMA)
disulfides.py:   intrachain(i, j) · interchain(i, partner_chain, j)
                 cysteine_framework(mature)
                 validate_disulfides(mature, annotated_disulfides, *, allow_partial=False)
                 validate_disulfide_table(rows, schema=DISULFIDE_SCHEMA)
                 MATURE_CHAIN = ""  ·  AnnotationConfidence (StrEnum)
parsers.py:      parse_fasta(path) · parse_uniprot_tsv(path)
pdb_records.py:  pdb_chain_for_accession(path, accession)
                 parse_pdb_ssbonds(path, chain=None)
pdb_chains.py:   parse_pdb(path) · verify_chain_identity(pdb_chain_seq, mature_seq)
                 select_toxin_chain(path, mature_seq) · map_residues(path, mature_seq)
                 ResidueMap(chain, numbering, unresolved)  (NamedTuple)
```

`errors.py`: `VenomtriageError(Exception)` base; `InvariantError(VenomtriageError)`
— the single invariant-breach type (docstring: issue-2 FR-8).

### §2.8 `data/fixtures/panel.tsv` — verbatim (header + 4 rows, tab-separated)

```
accession	protein_name	organism	fasta_path	pdb_path
P60615	Alpha-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P60615.fasta	data/fixtures/pdb/P60615.pdb
P01391	Alpha-cobratoxin	Naja kaouthia	data/fixtures/fasta/P01391.fasta	data/fixtures/pdb/P01391.pdb
P01398	Kappa-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P01398.fasta	data/fixtures/pdb/P01398.pdb
P45639	Chlorotoxin	Leiurus quinquestriatus quinquestriatus	data/fixtures/fasta/P45639.fasta	data/fixtures/pdb/P45639.pdb
```

Row paths are **repo-root-relative** (`data/fixtures/...`). Fixture dirs (ls):
`data/fixtures/fasta/` = {P01391,P01398,P45639,P60615}.fasta ·
`data/fixtures/pdb/` = same four `.pdb` ·
`data/fixtures/structures/` = {1YI7.pdb, 2QC1.pdb, P60616.fasta} (DEC-j) ·
`data/fixtures/manifest.json`, `data/fixtures/disulfides.tsv` present.

### §2.9 Existing CLI-adjacent test contract — `tests/test_smoke.py` (40 lines)

- `_env_with_src()`: injects `PYTHONPATH=<repo>/src` into subprocess env (pytest's
  `pythonpath` ini does not reach `sys.executable -m …` children — issue-1 logged
  deviation, `specs/issue-1-progress.md` line 47).
- `test_version_exits_zero`: `python -m venomtriage.cli --version` → rc 0, `"0.1.0" in stdout`.
- `test_cli_no_args_exits_one`: `python -m venomtriage.cli` → rc 1, `stdout.startswith("Usage:")`.
- `test_import`: `from venomtriage import __version__ == "0.1.0"`.

These two exit-code contracts **must survive** any CLI refactor (regression anchors).

### §2.10 Panel-pipeline orchestration exists only in tests (reads)

- `tests/test_invariants_panel.py::_run_pipeline(acc, fasta_path)`:
  `parse_fasta → resolve_mature(precursor, manifest pdb_to_unp_offset) →
  composition → check_composition → validate_composition_table`.
  Expected mature lengths (independent literals, findings §2.6 of issue-2):
  **P60615 74 · P01391 71 · P01398 66 · P45639 36**.
- `tests/test_invariants_disulfide_panel.py::_run_pipeline(acc)`:
  `parse_fasta → resolve_mature → pdb_chain_for_accession → parse_pdb_ssbonds →
  validate_disulfides(mature, bonds)` (strict default `allow_partial=False`),
  plus `_table_rows` → `validate_disulfide_table`. Panel expectations (issue-3
  findings §2.4/§2.5): Cys **10/10/10/8**, intrachain bonds **5/5/5/4**,
  `interchain_bonds == ()`, `unpaired_cys == ()`, `confidence == "annotated"`
  for all four via the SSBOND route.
- `tests/test_invariants_structure_panel.py::test_panel_fixtures_pass_structure_invariants`:
  per panel acc: `select_toxin_chain(pdb, mature)` → `verify_chain_identity(parse_pdb(pdb)[chain], mature)`
  → `map_residues(pdb, mature)`; asserts `result.chain == chain` and the
  numbering∪unresolved partition of `1..len(mature)`. **The tests do not assert
  `unresolved == ()` for the four panel fixtures** (only for 2QC1, line 322) —
  the panel PDBs' unresolved counts are not pinned anywhere in the repo.
- Offsets are read from `data/fixtures/manifest.json`:
  `{entry["accession"]: entry["pdb"]["pdb_to_unp_offset"] for entry in manifest["fixtures"]}`
  (all three panel test files repeat this idiom; DEC-e).
- **No `src/` module orchestrates the three families together** — grep for
  `validate|fetch|--panel` in `src/` hits only the invariant functions themselves;
  grep for `argparse|subparsers|add_parser` in `src/` → **0 files**.

### §2.11 `decisions.md` — 11 dated entries (full read, 148 lines)

| Label | Title (date) | Scope relevance to issue-5 |
|-------|--------------|----------------------------|
| DEC-a | Fixture layout, panel.tsv schema, manifest location (2026-12-01) | BINDING — "all later issues that consume the panel"; CLI consumes panel.tsv + manifest.json, must not re-derive header/paths/schema |
| DEC-b | CI lint stays stdlib-only `compileall` (2026-12-01) | Followed — new `src/`+`tests/` files are byte-compiled by the existing gate; no linter added |
| DEC-c | Packaging: `setuptools.build_meta`, pytest `pythonpath=["src"]`, editable install in CI (2026-12-01) | BINDING — "every later test-adding issue"; console script `venomtriage.cli:main` already wired; CI runs `venomtriage --version` before `make ci` |
| DEC-d | PDB selection via UniProt cross-refs (2026-12-01) | Indirect — consumed via `pdb_chain_for_accession`, not re-derived |
| DEC-e | Mature-chain boundary from committed annotation (2026-12-02) | BINDING — "every later invariant slice that resolves precursor→mature"; CLI validate must use `resolve_mature(precursor, manifest pdb_to_unp_offset)` |
| DEC-f | Disulfide strict Cys/2 with explicit partial opt-in (2026-12-02) | BINDING — "every `validate_disulfides` caller"; CLI is a caller → strict default (`allow_partial=False`); panel SSBOND data is fully annotated (§2.10) so strict passes |
| DEC-g | Disulfide annotation source: committed PDB SSBOND now (2026-12-02) | BINDING — CLI validate's disulfide layer sources `parse_pdb_ssbonds(pdb, pdb_chain_for_accession(...))` (offline, committed bytes) |
| DEC-h | Chain identity strict SEQRES==mature via scan (2026-12-02) | BINDING — "every later issue that selects or trusts a PDB chain … must consume `select_toxin_chain`/`verify_chain_identity` rather than hard-coded chain letters" |
| DEC-i | Residue numbering bridge SEQRES-anchored (2026-12-02) | BINDING — structure layer runs `map_residues`; unresolved positions are **reported, never raised** |
| DEC-j | Non-panel structure fixtures in `data/fixtures/structures/` (2026-12-01) | Indirect — CLI validate is panel-driven; 1YI7/2QC1 stay test-level permanent negatives |
| DEC-k | 2QC1 toxin is P60616 isoform (2026-12-02) | Indirect — test-level ruling; no CLI surface |

### §2.12 Other baseline facts

- `README.md` (333 lines): documents Quickstart (`venomtriage --version`), Layout
  tree, panel/manifest contracts, and the full invariant API (issues 2–4 sections).
  No CLI command reference beyond `--version`.
- `specs/` inventory (glob): `1.md`, `2.md`, `5.md`, `issue-1-{findings,progress,spec,extdocs}.md`,
  `issue-2-{findings,progress,spec}.md`. **`issue-3-*` and `issue-4-*` spec files are
  absent** even though `src/venomtriage/invariants/pdb_chains.py` docstring and
  `tests/test_invariants_structure_panel.py` reference `specs/issue-4-progress.md`
  — observation only; issues 3/4 are implemented in the baseline regardless (§2.10
  green-test evidence).
- Seam letters already used across specs/tests: **A–Q** (issue-1 A–E, issue-2 A–G,
  issue-3 H–M, issue-4 N–Q). New seams for this issue start at **R**.
- `.gitignore` covers build artifacts; no `out/` entry.
- `.github/workflows/ci.yml` exists (§2.5).
