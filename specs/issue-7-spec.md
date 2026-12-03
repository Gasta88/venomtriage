# Spec: issue-7

**Title:** Report rendering & reconciliation
**Source:** `specs/issue-7-findings.md` §1 (GitHub issue #7, verbatim)
**Blocked by:** #5 *(findings.md §1, "Blocked by" section — this section gates the whole issue. **Blocker status: SATISFIED** — issue-5 shipped the CLI orchestration contract and explicitly deferred the `--out` write contract to this slice: `decisions.md` 2026-12-02 "CLI orchestration contract" entry exists and its Scope names "the report-generation slice (consumes `ValidationResult` + owns `--out` writes)" (findings.md §2.12); `specs/issue-5-progress.md` DoD is checked; the green baseline it left is **244 passed** (`specs/issue-6-progress.md` lines 60/76, findings.md §2.16). This issue may start immediately.)*

## Requirements

### User Story

As a user, I want a deterministic CSV + JSON + Markdown report with provenance, so that I can review triage results with full traceability.
*(verbatim — findings.md §1, "User story")*

### Acceptance Criteria

*(from findings.md §1, verbatim; IDs assigned for traceability)*

- [ ] **AC-1:** `venomtriage run --offline --panel data/fixtures/panel.tsv --out out/` produces `report.md`, `report.json`, and `tables/*.csv`
- [ ] **AC-2:** Report header contains SHA256 of each input fixture and tool version
- [ ] **AC-3:** Report totals equal sum of table rows (reconciliation)
- [ ] **AC-4:** Second run into `out2/` produces byte-identical files (`diff -r out/ out2/`)
- [ ] **AC-5:** CI enforces byte-identical rerun (`make ci` runs twice and diffs)
- [ ] **AC-6:** `docs/limits.md` states tool is not a predictor, not validated, no clinical language

### Functional Requirements

Derived from Goal + Constraints + Acceptance criteria + Context (findings.md §1):

- **FR-1 — `run` produces the report artifacts.** `venomtriage run --offline --panel PATH --out DIR` writes `report.md`, `report.json`, and `tables/*.csv` under `DIR`, creating `DIR` (and `DIR/tables/`) if absent. This **supersedes the issue-5 stub**: DEC-l rule (4) states `--out` was declarative "until the report slice owns that contract" — this slice owns it (findings.md §2.1, §2.9, §2.12). Artifact set (fixed, enumerated in this spec's API contract): `report.md`, `report.json`, `tables/composition.csv`, `tables/disulfides.csv`, `tables/chains.csv`, `tables/adapters.csv`.
- **FR-2 — Provenance header.** Every artifact carries (in its own format) the tool version and the **SHA256 of every input file the run reads**: `panel.tsv` plus each panel row's `fasta_path` and `pdb_path` file. Hashes are computed at report time over the exact bytes read (DEC-a convention: "SHA256 over the exact committed bytes", findings.md §2.12) — not copied from `manifest.json`; the manifest's literals serve as an independent test oracle (AC-2). `panel.tsv` has no manifest entry (findings.md §2.6), so runtime hashing is the only uniform mechanism.
- **FR-3 — Totals reconcile with table sums (invariant #7).** The report states per-accession and grand totals (mature length, composition count sum, disulfide bond counts, resolved/unresolved position counts); each stated total **equals the sum of the corresponding table rows**. The builder computes a reconciliation block (check name, left value, right value, equal?) and raises `venomtriage.errors.InvariantError` if any check fails — a report that cannot reconcile is never written (provenance policy: "silent data corruption must be structurally impossible", findings.md §2.11).
- **FR-4 — Missing adapters are labeled, not implied.** The report enumerates the adapter modules under `venomtriage.adapters` (currently `sasa`, `mhci` — findings.md §2.4) with an explicit `status` (`missing` for the `ModuleNotFoundError` stubs) and the stub's install-hint text, in `tables/adapters.csv` and the Markdown Adapters section. **No adapter-derived value appears anywhere** in the report; absence is stated, never inferred from a blank cell. Enumeration is derived from the package's submodules (stdlib `pkgutil`), not a hard-coded name list, so a future adapter appears automatically.
- **FR-5 — Deterministic byte-identical reruns.** Two runs with identical inputs + identical tool version into different `--out` directories produce byte-identical files (`diff -r out/ out2/` empty, AC-4). Normative content rules: **no timestamps or dates** in any artifact (provenance is hashes + version only); **no output-directory path** in any artifact content; input files named by their path **as given/resolved from the panel** (identical invocation ⇒ identical text); JSON serialized with `sort_keys=True` and fixed indent; CSV written with `lineterminator="\n"` (the `csv` module's default `\r\n` would break byte-equality); iteration order = panel-row order × fixed section order (mirrors DEC-l determinism, findings.md §2.2).
- **FR-6 — Validate gate preserved.** `run` executes `validate_panel` first (unchanged from issue-5); on any error it exits 1, prints the validate block and a failure line, and **writes no report files** (the existing fail-branch semantics, findings.md §2.9, carry over with reworded final line). On pass it prints the validate block, then a line naming the out directory.
- **FR-7 — CI enforces the rerun.** `make ci` gains a `determinism` target: run the CLI twice into two throwaway directories, `diff -r` them, fail the gate on any difference, clean up (AC-5; light-spec Verification: "`make ci` passes (includes byte-diff of two runs)"). `.github/workflows/ci.yml` stays **unmodified** — it already invokes `make ci` (findings.md §2.7), and DEC-b's scope (stdlib-only gate, no new tools) is respected: the target shells only to the CLI and `diff`.
- **FR-8 — `docs/limits.md`.** Create `docs/limits.md` stating, verbatim in substance: the tool is **not a predictor**, **not a validated model**, and makes **no clinical claims / uses no clinical language** (AC-6, findings.md §1 Constraints/Context). `report.md` links to it from the header provenance block so every artifact carries the limits pointer.
- **FR-9 — Stdlib-only.** New code imports only stdlib (`argparse`, `csv`, `hashlib`, `json`, `pathlib`, `pkgutil`, `sys`) plus `venomtriage.*` (issue-5 FR-11 precedent, findings.md §1 Foundry fit "no external dependencies").
- **FR-10 — Consume, don't re-derive.** Table data comes from the existing public APIs: `parse_uniprot_tsv`, `parse_fasta`, `resolve_mature` with manifest `pdb_to_unp_offset` (DEC-e), `composition` (DEC-a panel schema), `pdb_chain_for_accession` + `parse_pdb_ssbonds` + `validate_disulfides` strict (DEC-f/DEC-g), `select_toxin_chain` + `verify_chain_identity` + `map_residues` with positions from `ResidueMap.numbering`, never raw PDB resSeq (DEC-h/DEC-i, findings.md §2.12). `pipeline.py` and `invariants/**` are **not modified**.
- **FR-11 — Preserved CLI contracts.** `--version` → `venomtriage 0.1.0` rc 0; no-args → `Usage:` on stdout rc 1; invalid flag/subcommand → rc 2; `validate` and `fetch` behavior and output lines unchanged (findings.md §2.1, §2.10). The version literal stays `0.1.0` — `tests/test_smoke.py` pins it; the report embeds `venomtriage.__version__` programmatically so a future bump flows through without report-code edits.

### Non-Functional Requirements

- **Performance:** `make ci` stays well under the 2-minute guardrail; baseline **244 passed, 5.71–5.98s wall** (findings.md §2.16); this issue adds ~2 CLI runs + one `diff -r` (sub-second on 4-row fixtures) and in-process report tests. > NEEDS VERIFICATION: re-time `make ci` after S6 lands and record in `progress.md`.
- **Security / hermeticity:** no network (report reads committed bytes only; no `urllib`/`socket`/`http`/`requests` import in new modules — same grep-pinned guard as issue-5); writes confined to `--out`.
- **Determinism/reproducibility:** identical checkout ⇒ identical artifacts (FR-5); this is the issue's core property, enforced at seam R and in CI (FR-7).
- **Compatibility:** Python ≥ 3.11 (`pyproject.toml`, findings.md §2.8); stdlib `csv`/`json`/`hashlib`/`pkgutil` all 3.11-safe.
- **Regression safety:** `tests/test_smoke.py`, `tests/test_cli_validate.py`, `tests/test_cli_fetch.py`, `tests/test_pipeline.py`, `tests/test_fixtures.py`, `tests/test_adapters.py`, `tests/test_mutation_suite.py` pass **unmodified**; `tests/test_cli_run.py` is **deliberately updated** (stub pins → artifact pins) because DEC-l rule (4) transfers the `--out` contract to this slice — this is the only prior-test file whose assertions change, and only in the two `run` pass-branch/stub assertions.
- **Line endings:** all emitted text LF (`\n`) — consistent with DEC-a's `.gitattributes` `eol=lf` posture (findings.md §2.11); no platform-dependent newline leakage.

### Out of Scope (verbatim, findings.md §1)

- Network fetch
- Adapter implementations

## Technical Specification

> **Decisions consulted (pre-Phase-3 pass over root `decisions.md`, full read — findings.md §2.12):** thirteen dated entries; the following **apply** to this issue:
> - **DEC-l** — *CLI orchestration contract* (2026-12-02, issue-5). **BINDING handoff**: rule (4) — `run --out` was declarative "until the report slice owns that contract"; Scope — "the report-generation slice (consumes `ValidationResult` + owns `--out` writes)". This spec is that slice: `run` gates on `validate_panel`, then writes. Determinism posture (panel-row order × fixed order, no timestamps) carries over verbatim.
> - **DEC-a** — *Fixture layout, panel.tsv schema, manifest location.* **BINDING**. Report consumes panel columns and manifest offsets; adds **no fixture**; hashes exact bytes (the same hashing rule `tests/test_fixtures.py` uses as oracle).
> - **DEC-b** — *CI lint stdlib-only.* **Followed and extended within scope** (Scope names `Makefile`): the new `determinism` target shells only to the CLI + `diff` — no new tools, `ci.yml` untouched.
> - **DEC-c** — *Packaging / pytest idiom.* **BINDING** ("every later test-adding issue"): new tests reuse the `PYTHONPATH=<repo>/src` subprocess idiom (findings.md §2.9); no packaging change.
> - **DEC-e** — *Mature boundary from committed offset.* **BINDING**: composition table built from `resolve_mature(precursor, manifest pdb_to_unp_offset)` — consumed, not re-derived.
> - **DEC-f / DEC-g** — *Disulfide semantics + SSBOND source.* **BINDING** ("every later slice that consumes `AnnotationConfidence`"): report runs `validate_disulfides` strict (`allow_partial=False`, panel data verified `annotated`, findings.md §2.16) and reports `confidence`, `intrachain_bonds`, `interchain_bonds`, `unpaired_cys` as-is; bond rows via `pdb_chain_for_accession → parse_pdb_ssbonds`.
> - **DEC-h / DEC-i** — *Chain identity + numbering bridge.* **BINDING** (Scope names report generation): chain column comes from `select_toxin_chain`; resolved/unresolved from `map_residues` → `ResidueMap.numbering`/`.unresolved`, **never raw PDB resSeq**; unresolved counts are NOTE-class data, reported in the table, never a failure (DEC-i + DEC-l rule 2).
> - **DEC-k** — *2QC1/P60616:* **Indirect, no conflict** — `data/fixtures/structures/**` are test-only, not panel rows; the report is panel-driven and never touches them.
> - **2026-12-03 issue-6 `_reference_chain` scope:** reviewed; does not apply — Scope limited to `tests/test_mutation_suite.py` / `specs/issue-6-spec.md` / the issue-6 slice, none of which this spec touches.

### Current-state assessment (evidence-backed)

| # | Finding | Evidence |
|---|---------|----------|
| C-1 | **`run` writes nothing today.** `_cmd_run` prints `run: report generation is stubbed — no files written to {out} …` and the test suite pins `assert not out.exists()`. This slice supersedes both. | findings.md §2.1 (cli.py 85–98), §2.9 (test_cli_run.py 55–78). |
| C-2 | **`ValidationResult` carries no per-row data** — only `checked`/`errors`/`notes` strings. The report needs per-accession numbers (mature length, counts, bonds, chain, gaps), so the report module runs its own collection pass over the same public APIs; `pipeline.py` stays frozen (DEC-l contract + 12 green seam-S tests). | findings.md §2.2 (verbatim NamedTuple), §2.12. |
| C-3 | **Adapters are two stub modules** whose functions raise `ModuleNotFoundError` with exact install-hint strings; the package has no registry and imports nothing (issue-6 AST pins). `pkgutil` submodule enumeration + zero-arg probe can classify them without hard-coded names. | findings.md §2.4 (both files verbatim), §2.11 (README Adapters). |
| C-4 | **Manifest SHA256s are the independent oracle** for the 8 fixture files; `panel.tsv` itself has **no manifest entry**, so its header hash is runtime-computed and test-verified via stdlib `hashlib` on the same bytes. | findings.md §2.6 (literal table). |
| C-5 | **`make ci` = `test lint`** (pytest + compileall); CI workflow runs `make ci` verbatim; no determinism target exists. | findings.md §2.7 (Makefile verbatim, ci.yml step list). |
| C-6 | **`docs/` does not exist** — `docs/limits.md` is created fresh; README is the only other doc surface. | findings.md §2.13 (glob → no files), §2.11. |
| C-7 | **Seam letters:** A–T, V used; U/W/X free → this spec declares **W** (report Python API) and **X** (written-artifact bytes on disk), reuses **R** (CLI process) and **T** (`make ci` gate). | findings.md §2.15 (grep evidence). |
| C-8 | **Version literal pinned** `0.1.0` by `tests/test_smoke.py` (both `--version` stdout and `__version__`); no bump in this slice; report embeds `__version__` programmatically. | findings.md §2.10, §2.3. |
| C-9 | **Expected panel values (independent literals):** mature lengths 74/71/66/36 (sum **247**); Cys 10/10/10/8 (sum **38**); intrachain bonds 5/5/5/4 (sum **19**, and 2×19 = 38 closes DEC-f arithmetic); interchain 0; unpaired 0; confidence `annotated` ×4. **Unresolved positions:** measured 0/74, 0/71, 0/66, 0/36 (all fully modeled) — an *observation*, **not a test literal**: DEC-l rule 2 pins unresolved counts to zero nowhere in the repo, so the report passes `map_residues(...).unresolved` through as-is and tests derive expected unresolved counts from `map_residues` output rather than asserting `0` (revision 2026-12-03, conflict 1). | findings.md §2.16 (issue-5 spec C-6 + issue-5 progress C-7 closure); decisions.md DEC-l rule 2 ("deliberately **not** pinned to zero anywhere in the repo"). |
| C-10 | **`.gitignore` has no report-output entry**; the CI determinism dirs must be added (or live under the already-ignored `build/`). | findings.md §2.14 (verbatim). |
| C-11 | **`csv.writer` default line terminator is `\r\n`** (stdlib documented behavior) — a byte-level determinism trap; the writer must pass `lineterminator="\n"`. | Python 3.11 `csv` docs; > NEEDS VERIFICATION: confirm LF bytes red-first in S1 (assert artifact bytes contain no `\r`). |

### Design decisions taken in this spec (grounded, no invention)

- **D-1 — New module `src/venomtriage/report.py` owns collection + rendering + writing; `cli.py` stays thin.** Mirrors issue-5 D-5 (CLI owns parsing/exit codes; logic lives in an importable module) and gives tests an in-process seam (W) below the process seam (R).
- **D-2 — Report collection re-composes the public invariant APIs; `pipeline.py` is NOT modified.** Rationale: DEC-l froze `validate_panel`'s contract (and 12 seam-S tests pin it); widening `ValidationResult` to carry per-row data would churn a frozen boundary for one consumer. The double pass (validate gate + report collect) costs microseconds on 4 rows and is *self-checking*: both passes consume the same hashed bytes. Alternative (extend `pipeline.py` with a data-returning variant) rejected: modifies a frozen contract file, couples two slices' file sets.
- **D-3 — Adapter status by `pkgutil` enumeration + zero-arg probe.** For each submodule of `venomtriage.adapters` (sorted by name), call each public callable with no args: `ModuleNotFoundError` ⇒ `status="missing"` with the exception message as `detail`; any other outcome ⇒ `status="present"`. Grounded: the stubs accept `*args, **kwargs` and raise unconditionally (findings.md §2.4), so the probe is total. No hard-coded names → a future real adapter flips status without touching report.py. Alternatives (hard-coded registry — drift; import-time dependency check — stubs import nothing, §2.4/§2.11) rejected.
- **D-4 — Artifact content rules (the determinism mechanism):** no timestamps/dates anywhere in artifacts (provenance = hashes + version); no `--out` path in any artifact content; input paths recorded as given in panel rows / CLI arg (identical invocation ⇒ identical text); JSON `sort_keys=True, indent=2` + trailing `\n`; CSV `lineterminator="\n"`; `inputs` list sorted by path; per-accession rows in panel-row order; composition rows sorted by residue; disulfide rows sorted by (start, end, kind); adapters rows sorted by name. (FR-5; AC-4's mechanism.)
- **D-5 — Reconciliation is computed, stated, and gated.** The builder derives every total from the same row data the tables serialize, emits a reconciliation block (per-accession + grand checks), and raises `InvariantError` on any mismatch **before** any file is written — "totals reconcile" becomes a structural guarantee, not a convention (FR-3; provenance policy, findings.md §2.11).
- **D-6 — CI determinism via `make determinism` + `.gitignore` entries.** Target runs `PYTHONPATH=src python -m venomtriage.cli run --offline --panel data/fixtures/panel.tsv --out .ci-out-a` and `… --out .ci-out-b`, then `diff -r .ci-out-a .ci-out-b`, then cleans up; `ci: test lint determinism`. `ci.yml` untouched (it already runs `make ci`, findings.md §2.7). `.gitignore` gains `.ci-out-a/` and `.ci-out-b/`.

### Files to Modify

| File | Change |
|------|--------|
| `src/venomtriage/cli.py` | `_cmd_run`: after the validate gate passes, call `report.build_report(panel, Path.cwd())` + `report.write_report(data, Path(out))`; replace stub line with `run: wrote report — {out}/report.md, {out}/report.json, {out}/tables/*.csv`; reword fail line to `run: FAILED — validate errors; no report written` (no files on failure). `--offline` stays an accepted no-op (offline by construction). No other subcommand touched. |
| `tests/test_cli_run.py` | Pass-branch test: artifacts exist (`report.md`, `report.json`, `tables/` with 4 CSVs), `"stubbed" not in stdout`, new `run: wrote report` line; fail-branch test: rc 1 + `no report written` line + out dir still absent. rc-2 flag tests unchanged. (Deliberate supersession — DEC-l rule 4, C-1.) |
| `Makefile` | Add `determinism` target (D-6); `ci: test lint determinism`; extend `.PHONY`. |
| `.gitignore` | Append `.ci-out-a/` and `.ci-out-b/` (C-10). |
| `README.md` | Commands table: `run` row now describes real artifacts; output-line block: replace the two stub lines with the new lines; add a **Report** section (artifact list, provenance header shape, determinism rules D-4, reconciliation invariant, adapter labeling); Layout tree gains `report.py`, `test_report.py`, `test_report_cli.py`, `docs/limits.md`. |

### Files to Create

| File | Purpose |
|------|---------|
| `src/venomtriage/report.py` | `sha256_file(path) -> str`; `collect_adapters() -> list[dict]` (D-3 probe); `build_report(panel_path, repo_root) -> dict` (pure, offline, deterministic — provenance + rows + totals + reconciliation + adapters; raises `InvariantError` per D-5); `write_report(data, out_dir) -> list[Path]` (creates `out_dir`/`out_dir/tables`, serializes all six artifacts per D-4). Imports: stdlib `csv`, `hashlib`, `json`, `pathlib`, `pkgutil` + `venomtriage.*` only (FR-9). |
| `tests/test_report.py` | Seam **W**: `build_report`/`write_report` Python API — provenance hashes equal manifest literals (independent oracle, C-4); totals equal table sums (C-9 literals: 247/38/19 + interchain/unpaired 0); **expected unresolved counts derived from `map_residues(...)` output — never asserted as literal 0** (DEC-l rule 2; revision 2026-12-03, conflict 1); adapters labeled `missing` with exact hint strings; reconciliation raises on a corrupted synthetic panel; pure-function determinism (two builds → equal dicts); LF/no-`\r` byte checks. |
| `tests/test_report_cli.py` | Seam **R**: CLI `run` into `tmp_path/out` produces exactly the six artifacts; **second run into `tmp_path/out2` is byte-identical** (`diff -r` semantics via `filecmp.dircmp`/bytes compare, AC-4); artifact contents contain no absolute paths, no `\r`, version + sha256 lines present (AC-1/AC-2). AC-5/seam **T** is verified by the S6 `make ci` run-log evidence, **not** by a static Makefile pin in this file (S6 file-set discipline; revision 2026-12-03, conflict 2). |
| `docs/limits.md` | FR-8 / AC-6: states the tool is not a predictor, not a validated model, and makes no clinical claims (no clinical language), plus what it *is* (offline deterministic invariant checks over hashed inputs). |

**Deliberately not modified:** `src/venomtriage/pipeline.py`, `src/venomtriage/invariants/**`, `src/venomtriage/adapters/**` (consumed as-is; D-2/D-3), `data/fixtures/**` (DEC-a — no fixture added/changed), `pyproject.toml` (no new deps), `.github/workflows/ci.yml` (runs `make ci`, which now includes `determinism`), `tests/test_smoke.py`, `tests/test_cli_validate.py`, `tests/test_cli_fetch.py`, `tests/test_pipeline.py`, `tests/test_fixtures.py`, `tests/test_adapters.py`, `tests/test_mutation_suite.py` (all stay green untouched).

### API Contracts

#### CLI — `venomtriage run --offline --panel <path> --out <dir>` (supersedes stub)
- **Flags:** `--panel PATH` (required), `--out DIR` (required), `--offline` (accepted; run is offline by construction — unchanged).
- **Behavior (pass):** validate gate (rc from `validate_panel`, findings.md §2.2) → `build_report` → `write_report` (creates `DIR/` + `DIR/tables/`, writes the six artifacts).
- **Exit codes:** `0` report written · `1` validate errors (**no files written, no dirs created**) · `2` argparse usage (unchanged).
- **stdout (pass):** validate block, then `run: wrote report — {out}/report.md, {out}/report.json, {out}/tables/*.csv`
- **stdout (fail):** validate `ERROR` lines, then `run: FAILED — validate errors; no report written`

#### Artifacts (fixed set — FR-1)

| Path | Format | Determinism mechanism |
|------|--------|----------------------|
| `report.md` | Markdown | fixed section order (header → provenance → summary → totals → reconciliation → adapters → tables index) |
| `report.json` | JSON | `sort_keys=True`, `indent=2`, trailing `\n` |
| `tables/composition.csv` | `accession,residue,count` | panel-row order × residue-ascending |
| `tables/disulfides.csv` | `accession,chain,start,end,kind` (DISULFIDE_SCHEMA columns, findings.md §2.17) | panel-row order × (start, end, kind) |
| `tables/chains.csv` | `accession,chain,seqres_length,resolved,unresolved,unresolved_positions` | panel-row order; positions `;`-joined, empty cell when none |
| `tables/adapters.csv` | `adapter,status,detail` | adapter-name ascending |

All CSVs: `lineterminator="\n"` (C-11), UTF-8, no BOM.

#### Python API — `venomtriage.report`
```python
def sha256_file(path) -> str: ...            # hex digest over exact bytes (DEC-a rule)
def collect_adapters() -> list[dict]: ...    # [{"adapter": str, "status": "missing"|"present", "detail": str}] — D-3
def build_report(panel_path, repo_root) -> dict: ...  # pure/offline; raises InvariantError on reconciliation breach (D-5)
def write_report(data: dict, out_dir) -> list: ...    # returns written Paths; LF; sort_keys JSON (D-4)
```

#### `report.json` shape (committed-panel values from C-9/C-4; `…` = 64-hex. `inputs` is path-sorted — `panel.tsv` sits **between** the `fasta/` and `pdb/` entries (`pa` < `pd`; revision 2026-12-03, conflict 3). `unresolved_positions` values shown are the measured pass-through of `map_residues(...).unresolved` (findings §2.16) — illustrative only, **not** a test-pinned literal (DEC-l rule 2; conflict 1))
```json
{
  "adapters": [
    {"adapter": "mhci", "detail": "MHCflurry not installed. Install with: pip install venomtriage[mhci]", "status": "missing"},
    {"adapter": "sasa", "detail": "FreeSASA/Biopython not installed. Install with: pip install venomtriage[structure]", "status": "missing"}
  ],
  "inputs": [
    {"path": "data/fixtures/fasta/P01391.fasta", "sha256": "69ace05c…b7dc"},
    {"path": "data/fixtures/fasta/P01398.fasta", "sha256": "92063951…2d53"},
    {"path": "data/fixtures/fasta/P45639.fasta", "sha256": "9b4da0ec…6241"},
    {"path": "data/fixtures/fasta/P60615.fasta", "sha256": "74c49144…3a05"},
    {"path": "data/fixtures/panel.tsv", "sha256": "<runtime-computed>"},
    {"path": "data/fixtures/pdb/P01391.pdb", "sha256": "c3ffa8e6…10ec"},
    {"path": "data/fixtures/pdb/P01398.pdb", "sha256": "e7d5a4b4…bee8"},
    {"path": "data/fixtures/pdb/P45639.pdb", "sha256": "032a8702…a53e"},
    {"path": "data/fixtures/pdb/P60615.pdb", "sha256": "66ff0f8d…617f"}
  ],
  "limits": "docs/limits.md — not a predictor; not a validated model; no clinical claims",
  "reconciliation": [
    {"check": "P60615 composition sum == mature length", "equal": true, "lhs": 74, "rhs": 74},
    {"check": "totals.composition_counts_sum == sum(tables/composition.csv[count])", "equal": true, "lhs": 247, "rhs": 247}
  ],
  "rows": [
    {"accession": "P60615", "annotation_confidence": "annotated", "chain": "A", "cys_count": 10,
     "interchain_bonds": 0, "intrachain_bonds": 5, "mature_length": 74, "organism": "Bungarus multicinctus",
     "protein_name": "Alpha-bungarotoxin", "resolved_positions": 74, "unpaired_cys": 0, "unresolved_positions": 0},
    {"accession": "P01391", "annotation_confidence": "annotated", "chain": "A", "cys_count": 10,
     "interchain_bonds": 0, "intrachain_bonds": 5, "mature_length": 71, "organism": "Naja kaouthia",
     "protein_name": "Alpha-cobratoxin", "resolved_positions": 71, "unpaired_cys": 0, "unresolved_positions": 0},
    {"accession": "P01398", "annotation_confidence": "annotated", "chain": "A", "cys_count": 10,
     "interchain_bonds": 0, "intrachain_bonds": 5, "mature_length": 66, "organism": "Bungarus multicinctus",
     "protein_name": "Kappa-bungarotoxin", "resolved_positions": 66, "unpaired_cys": 0, "unresolved_positions": 0},
    {"accession": "P45639", "annotation_confidence": "annotated", "chain": "A", "cys_count": 8,
     "interchain_bonds": 0, "intrachain_bonds": 4, "mature_length": 36, "organism": "Leiurus quinquestriatus quinquestriatus",
     "protein_name": "Chlorotoxin", "resolved_positions": 36, "unpaired_cys": 0, "unresolved_positions": 0}
  ],
  "tool": {"name": "venomtriage", "version": "0.1.0"},
  "totals": {"accessions": 4, "composition_counts_sum": 247, "cys_count_sum": 38,
             "interchain_bonds": 0, "intrachain_bonds": 19, "mature_length_sum": 247,
             "unresolved_positions": 0}
}
```
> NEEDS VERIFICATION (red-first in S1, not invented here): (a) the `chain` letters above assume `select_toxin_chain` returns `"A"` for all four panel PDBs — issue-3/4 evidence shows 1ABT/1CTX/1KBA/1CHL toxin chains are A, but the report tests must derive the expectation from `select_toxin_chain` itself only if a literal is not already pinned in green tests; (b) exact `panel.tsv` runtime SHA256 (no manifest literal exists — computed via stdlib `hashlib` in tests); (c) whether `composition()` emits zero-count rows (README §2.17 says "over the 20 standard codes" — pipeline uses `sorted(counts.items())`; composition.csv row count per accession TBD red-first, totals unaffected).

#### `report.md` skeleton (section order fixed; content per D-4)
```markdown
# venomtriage report

- tool: venomtriage 0.1.0
- limits: docs/limits.md — not a predictor; not a validated model; no clinical claims

## Provenance (input SHA256)
| path | sha256 |            ← same rows as report.json inputs, path-ascending

## Summary
| accession | protein_name | organism | mature_length | composition_sum | cys | confidence | intrachain | interchain | unpaired | resolved | unresolved |

## Totals
- accessions: 4
- mature_length_sum: 247
- composition_counts_sum: 247
- cys_count_sum: 38
- intrachain_bonds: 19
- interchain_bonds: 0
- unresolved_positions: 0

## Reconciliation
| check | lhs | rhs | equal |       ← per-accession + grand checks (invariant #7)

## Adapters
| adapter | status | detail |
No adapter-derived values are reported; `missing` means no result was computed.

## Tables
- tables/composition.csv · tables/disulfides.csv · tables/chains.csv · tables/adapters.csv
```

#### `docs/limits.md` (AC-6 — required statements)
Must state, in these terms: the tool is **not a predictor** (it computes deterministic invariants over committed inputs; it predicts no property), **not a validated model** (no benchmark, no validation dataset, no accuracy claim), and makes **no clinical claims** — it must not be used for clinical decision-making and contains no clinical language. Plus scope: offline, fixture-driven triage of venom peptide sequences (Phase 1).

#### Preserved contracts (unchanged, C-8/§2.1)
- `venomtriage --version` → `venomtriage 0.1.0`, rc 0 · no args → `Usage:` stdout, rc 1 · invalid flag/subcommand → stderr usage, rc 2 · `validate` and `fetch` lines and exit codes byte-identical to issue-5.

## Implementation Plan

> **Blocked by:** #5 — **SATISFIED** (header; findings.md §2.12 DEC-l entry exists, issue-5 progress DoD checked, 244-test green baseline per findings.md §2.16). The gate is open; no intra-plan task waits on it.
> Tracer-bullet slices: S1+S2 together form the first end-to-end bullet (panel → CLI → bytes on disk); each later slice completes another vertical through the same layers and is verifiable alone. Shared files (`report.py` + `test_report.py` in S1→S3→S4) force those edges; S2 and S3 are disjoint and may run in parallel after S1.

| # | Sub-task | Complexity (1–5) | Depends On | Files |
|---|----------|------------------|------------|-------|
| S1 | **Report core + first artifact pair (seam W).** Create `report.py`: `sha256_file`, `build_report` (provenance `inputs` sorted by path; per-row composition data via DEC-e/DEC-a consumption; `totals`), `write_report` (`report.json` with `sort_keys=True, indent=2`, LF; `tables/composition.csv` with `lineterminator="\n"`). Create `tests/test_report.py`: committed panel → header hashes **equal manifest literals** (C-4 oracle); `totals.mature_length_sum == 247`, `composition_counts_sum == 247` (C-9); no `\r` bytes (C-11 closes here). | 2 | — | `src/venomtriage/report.py` (create), `tests/test_report.py` (create) |
| S2 | **CLI wiring — supersede the stub (seam R).** `cli.py::_cmd_run`: gate → `build_report` → `write_report`; new pass line `run: wrote report — {out}/…`, fail line `run: FAILED — validate errors; no report written` (no files/dirs on failure). Update the two stub-pinned tests in `tests/test_cli_run.py` to artifact pins (deliberate supersession, DEC-l rule 4 — C-1); rc-2 tests untouched. | 2 | S1 | `src/venomtriage/cli.py` (modify), `tests/test_cli_run.py` (modify) |
| S3 | **Disulfide + chains tables + adapter labeling (seam W).** Extend `build_report`/`write_report`: disulfide rows (DEC-f/DEC-g strict, `DisulfideReport` fields verbatim), chains rows (DEC-h/DEC-i — `select_toxin_chain` letter, `ResidueMap.numbering`/`.unresolved` counts), `collect_adapters` probe (D-3), `tables/disulfides.csv`, `tables/chains.csv`, `tables/adapters.csv`, full `report.md` render (skeleton sections incl. Adapters "no adapter-derived values" line). Tests: C-9 literals (Cys 10/10/10/8, bonds 5/5/5/4, interchain/unpaired 0, confidence `annotated` ×4); unresolved counts asserted **as derived from `map_residues(...).unresolved`, not literal 0** (DEC-l rule 2; revision 2026-12-03, conflict 1); adapter rows `missing` + exact hint strings (findings.md §2.4). | 3 | S1 | `src/venomtriage/report.py` (modify), `tests/test_report.py` (modify) |
| S4 | **Reconciliation gate + determinism hardening (seam W).** Reconciliation block in `report.json`/`report.md` (per-accession + grand checks, D-5); `InvariantError` before any write on mismatch (test: tmp panel with corrupted composition row via test-local bytes — committed fixtures untouched); determinism audit per D-4: two `build_report` calls → equal dicts; JSON key-sorted; `inputs` path-sorted; no out-dir path or date-like string in any artifact (regex scan). | 2 | S3 | `src/venomtriage/report.py` (modify), `tests/test_report.py` (modify) |
| S5 | **Byte-identical rerun at the CLI seam (seam R).** Create `tests/test_report_cli.py`: `run … --out out/` then `run … --out out2/` (same cwd, same panel) → every file byte-equal, same file set (AC-4, `diff -r` semantics); exactly six artifacts; artifact bytes contain no absolute paths, no `\r`, no timestamps; header contains `0.1.0` + all nine input hashes (AC-1/AC-2 at process boundary). | 2 | S2, S4 | `tests/test_report_cli.py` (create) |
| S6 | **CI determinism gate + docs (seam T).** `Makefile`: `determinism` target (two runs into `.ci-out-a/`, `.ci-out-b/` via `PYTHONPATH=src python -m venomtriage.cli`, `diff -r`, cleanup) + `ci: test lint determinism` + `.PHONY`; `.gitignore` += the two dirs; create `docs/limits.md` (AC-6 statements); README Commands/output-lines/Report section + Layout tree. Verify `make ci` green incl. new target; add static Makefile pin to `tests/test_report_cli.py`? — **no** (file-set discipline): pin lives as a seam-T check inside this slice's manual run + DoD evidence. | 1 | S5 | `Makefile` (modify), `.gitignore` (modify), `docs/limits.md` (create), `README.md` (modify) |

**Parallelism note:** after S1, the frontier is {S2, S3} (disjoint file sets — runnable in parallel); then S4 (needs S3), S5 (needs S2+S4), S6 (needs S5). `report.py`+`test_report.py` chain S1→S3→S4; `cli.py`+`test_cli_run.py` isolated to S2; `test_report_cli.py` isolated to S5; docs/gate files isolated to S6.

### Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| R-1 — Superseding `tests/test_cli_run.py` stub pins is mistaken for a regression (issue-5 DoD pinned "no files written") | Medium | DEC-l rule (4) explicitly transfers the `--out` contract to this slice; the update is an owned Files entry in S2, and the fail-branch "no files on validate error" guarantee stays pinned. Spec + progress record the authorization. |
| R-2 — Byte nondeterminism leaks (csv `\r\n`, dict order, JSON keys, path/timestamp leakage) | Medium | D-4 rules normative; C-11 closed red-first in S1; S4 static scans (no `\r`, no date-like strings, no out path); S5 is the byte-identity proof; S6 re-proves in CI. |
| R-3 — Adapter probe calls a future real implementation with wrong arity | Low | Probe catches only `ModuleNotFoundError`; any other exception ⇒ `present` (D-3); current stubs accept `*args, **kwargs` (findings.md §2.4), so the probe is total today; `tests/test_adapters.py` pins stay untouched. |
| R-4 — Report totals silently diverge from validate results (two passes, D-2) | Low | Both passes consume the same hashed bytes and the same public APIs; S4 reconciliation raises before writing; S5/W tests pin totals to C-9 literals that the green seam-S/R suites independently assert. |
| R-5 — Version bump temptation (report "needs" a new version) breaks `tests/test_smoke.py` pins | Low | FR-11/C-8: version stays `0.1.0`; report embeds `__version__` programmatically; DoD requires smoke green **unmodified**. |
| R-6 — `make ci` runtime grows past guardrail | Low | Two extra CLI runs + `diff -r` on six small files ≈ sub-second vs 5.71–5.98s baseline (findings.md §2.16); S6 records re-timed wall in `progress.md`. |
| R-7 — Composition table shape (zero-count rows emitted or not) guessed into tests | Low | Explicitly flagged NEEDS VERIFICATION in the API contract; S1 measures it red-first and records it in `progress.md` before asserting row counts; totals are shape-independent (`sum(count) == mature_length` either way). |

### External Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| *(none new)* | — | Runtime stays stdlib-only: `csv`, `hashlib`, `json`, `pathlib`, `pkgutil`, `argparse`, `sys` (FR-9; Foundry fit "no external dependencies"). |
| pytest | dev/CI only | existing runner (`pip install pytest` in CI) — unchanged. |

## Test Strategy

### Test Command

```bash
python -m pytest tests/test_report.py tests/test_report_cli.py -v   # new suites (repo root; pyproject pythonpath=["src"], findings §2.8)
python -m pytest tests/ -v                                          # full suite — baseline 244 passed (findings §2.16) + new
make ci                                                             # gate: test + lint + determinism (new target, S6)
make determinism                                                    # seam T alone: two CLI runs + diff -r + cleanup
```
> Recorded for the implementer: the spec-authorship sandbox cannot execute Python (findings.md §2.18) — these commands are the verification contract; results land in `issue-7-progress.md` at implementation time (AGENTS.md Rule 7).

### Seams

| Seam (public boundary under test) | Catches | Misses |
|-----------------------------------|---------|--------|
| **W** — `venomtriage.report` Python API (`sha256_file`, `collect_adapters`, `build_report`, `write_report`), in-process | collection/reconciliation logic, hash-oracle mismatches, adapter labeling, `build_report` purity, `InvariantError` gate | CLI wiring, exit codes, stdout contract |
| **R** — CLI subprocess `python -m venomtriage.cli run …` (DEC-c idiom, findings.md §2.9) | flag parsing, validate gate, exit codes, stdout lines, artifact creation end-to-end, rerun byte-identity | internal purity (observed only through process effects) |
| **X** — written-artifact bytes read back from `--out` (produced via W's `write_report` or R's run) | byte-level nondeterminism: `\r\n` (C-11), JSON key order, path/timestamp leakage, missing hash/version lines | process semantics (rc, stdout) |
| **T** — `make ci` gate incl. the new `determinism` target | CI-level nondeterminism, missing target wiring, runtime growth | unit-level detail. Verified by **run-log evidence in S6/DoD only — no pytest pin** (S6 file-set discipline; revision 2026-12-03, conflict 2) |

Tests live at these four declared seams only; the implementer works red-green and may not write tests against `report.py` internals (private helpers are unobservable by design — everything routes through W/R/X/T).

### Unit Tests

- [ ] Header hashes for the committed panel equal the manifest literals for the 8 fixture files; `panel.tsv` hash equals stdlib `hashlib.sha256` over the same bytes — expected from findings.md §2.6 (independent oracle, C-4) — seam: W
- [ ] `totals.mature_length_sum == 247` and `totals.composition_counts_sum == 247`; per-row sums equal totals — expected from findings.md §2.16 (issue-5 spec C-6 literals) — seam: W
- [ ] `cys_count_sum == 38`, `intrachain_bonds == 19` (2×19 = 38 closes DEC-f arithmetic), `interchain_bonds == 0`, `unpaired_cys == 0`, confidence `annotated` ×4 — findings.md §2.16 — seam: W
- [ ] `unresolved_positions` per row and in totals equals the count of `map_residues(pdb, mature).unresolved` computed in the test — **derived, never literal 0** (DEC-l rule 2; revision 2026-12-03, conflict 1; the independent guarantee that gaps are *reported, not raised* comes from DEC-i) — seam: W
- [ ] `collect_adapters()` → rows for `mhci` and `sasa` with `status == "missing"` and `detail` equal to the exact install-hint strings — findings.md §2.4 (verbatim) — seam: W
- [ ] Two `build_report` calls on the committed panel → equal dicts (pure determinism, D-4) — seam: W
- [ ] Corrupted synthetic panel (test-local bytes in a tmp dir; committed fixtures untouched) → `InvariantError` raised and **no artifact written** (D-5) — seam: W
- [ ] `composition()` zero-count-row shape: measured red-first, then asserted (NEEDS VERIFICATION item (c) in the API contract); the totals assertions above are shape-independent — seam: W

### Integration Tests

- [ ] `run --offline --panel data/fixtures/panel.tsv --out <tmp>/out` → rc 0 and exactly the six artifacts (`report.md`, `report.json`, 4 × `tables/*.csv`) — AC-1 — seam: R
- [ ] stdout: validate block, then `run: wrote report — {out}/report.md, {out}/report.json, {out}/tables/*.csv`; `"stubbed" not in stdout` — this spec's CLI contract (supersedes issue-5 stub pins, DEC-l rule 4) — seam: R
- [ ] Broken panel → rc 1, `run: FAILED — validate errors; no report written`, out dir **absent** (no files, no dirs) — FR-6 — seam: R
- [ ] Second run into `<tmp>/out2` → same file set, every file byte-equal — AC-4 — seam: R (bytes observed at X)
- [ ] Artifact text contains `0.1.0` and all nine input hashes; no absolute paths, no `\r` bytes — AC-2 + FR-5 content rules — seam: X

### E2E Scenarios

- [ ] `make ci` green: `test` + `lint` + new `determinism` target (two CLI runs into `.ci-out-a/`/`.ci-out-b/`, `diff -r` empty, cleanup, dirs gitignored) — AC-5 — seam: T (run-log recorded in `progress.md`; **not** a pytest static pin — conflict-2 revision)
- [ ] `make ci` wall time recorded; still well under the 2-minute guardrail vs 5.71–5.98s / 244-passed baseline (findings.md §2.16, NFR Performance) — seam: T

### Edge Cases

- [ ] `inputs` list is path-sorted with `panel.tsv` **between** the `fasta/` and `pdb/` entries (`pa` < `pd`) — D-4 + revision 2026-12-03, conflict 3 — seam: X
- [ ] `tables/chains.csv`: unresolved-positions cell is empty when `map_residues` reports none (Artifacts table contract) — seam: X
- [ ] JSON stability: two `write_report` calls → byte-identical (`sort_keys=True`, `indent=2`, trailing `\n`, D-4) — seam: X
- [ ] CSV line endings: no `\r` in any table (C-11 — stdlib `csv` default `\r\n` trap) — seam: X
- [ ] Adapter probe totality: stubs accept `*args, **kwargs` and raise unconditionally (findings.md §2.4); any non-`ModuleNotFoundError` outcome ⇒ `present` (D-3) — seam: W
- [ ] Preserved CLI contracts stay green **unmodified**: `--version` rc 0 / no-args rc 1 / invalid flag rc 2 (C-8/FR-11; `tests/test_smoke.py` untouched) — seam: R

## Definition of Done

- [ ] All acceptance criteria satisfied: AC-1 (S2/S5 — six artifacts), AC-2 (S1/S5 — hashes + version), AC-3 (S4 — reconciliation gate, `InvariantError` before write), AC-4 (S5 — byte-identical rerun), AC-5 (S6 — `make ci` runs the determinism target twice + diffs), AC-6 (S6 — `docs/limits.md` states not-a-predictor / not-validated / no clinical claims)
- [ ] Unit test coverage ≥ 80% for changed files — DEC-b keeps CI stdlib-only (no coverage plugin), so the check is a seam-mapping audit: every public function of `report.py` and both `_cmd_run` branches exercised at seams W/R/X; method + result recorded in `progress.md` (attach a coverage number only if a local run is possible)
- [ ] Integration tests passing in CI: `make ci` (test + lint + determinism) green, including the updated `tests/test_cli_run.py` and new `tests/test_report.py` / `tests/test_report_cli.py`
- [ ] API documentation updated: README Commands/output-lines/Report sections + Layout tree; `docs/limits.md` in place; shipped artifact bytes match this spec's contract tables
- [ ] No performance regressions: `make ci` re-timed in S6 and recorded (baseline 5.71–5.98s / 244 passed, findings.md §2.16; guardrail < 2 min)
- [ ] Code review approved: `/review-spec 7` on this revision + `/review-code` pass; the three 2026-12-03 conflict findings resolved as recorded in `issue-7-progress.md`
- [ ] Regression safety: `tests/test_smoke.py`, `test_cli_validate.py`, `test_cli_fetch.py`, `test_pipeline.py`, `test_fixtures.py`, `test_adapters.py`, `test_mutation_suite.py` green **unmodified**; `data/fixtures/**`, `pipeline.py`, `invariants/**`, `adapters/**`, `.github/workflows/ci.yml` untouched; **no test anywhere pins unresolved counts to zero** (DEC-l rule 2)
