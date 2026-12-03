# Spec: issue-6

Adapter stubs + mutation test suite. Source: `specs/issue-6-findings.md` §1 (GitHub issue #6, verbatim light spec).

## Blocked by

| Blocker | Required deliverable | Status | Evidence |
|---------|---------------------|--------|----------|
| #2 | Composition invariants (`resolve_mature`, `composition`, `check_composition`, `validate_composition_table`) | **satisfied** | `src/venomtriage/invariants/composition.py` present; `tests/test_invariants_composition.py`, `tests/test_invariants_panel.py` green (findings §2.4, §2.11) |
| #3 | Disulfide invariants (`validate_disulfides`, `validate_disulfide_table`, `pdb_chain_for_accession`, `parse_pdb_ssbonds`) | **satisfied** | `src/venomtriage/invariants/disulfides.py`, `pdb_records.py` present; three disulfide suites green (findings §2.11) |
| #4 | Structure identity + coordinate mapping (`verify_chain_identity`, `select_toxin_chain`, `map_residues`, 1YI7/2QC1 fixtures) | **satisfied** | `src/venomtriage/invariants/pdb_chains.py` present; `tests/test_invariants_pdb_chains.py`, `tests/test_invariants_structure_panel.py` green (findings §2.11) |

Gate: `specs/issue-5-progress.md` final `make ci` → **230 passed**, compile OK — all blocker suites green on the current tree. This issue is therefore **unblocked**.

## Requirements

### User Story

> As a developer, I want a mutation test suite that corrupts each invariant fixture and asserts the specific error, so that silent data corruption like F1 (fabricated tables) and F5 (wrong PDB) is structurally impossible.

(findings §1, verbatim.)

### Acceptance Criteria

Numbering follows the light spec's checkbox order (the order DEC-m, `decisions.md` 2026-12-03, references):

- [ ] **AC-1** — Mutation for chain arithmetic: corrupts fixture length, asserts specific `InvariantError`
- [ ] **AC-2** — Mutation for composition: adds unknown residue, asserts specific `InvariantError`
- [ ] **AC-3** — Mutation for disulfides: changes Cys to Ser at disulfide position, asserts specific `InvariantError`
- [ ] **AC-4** — Mutation for structure identity: swaps PDB to wrong structure (1YI7 case), asserts specific `InvariantError`
- [ ] **AC-5** — Mutation for coordinate mapping: adds residue not in mature chain, asserts specific `InvariantError`
- [ ] **AC-6** — Mutation for table schema: removes required column, asserts specific `InvariantError`
- [ ] **AC-7** — Mutation for totals reconcile: changes summary total, asserts specific `InvariantError`
- [ ] **AC-8** — `sasa.py` and `mhci.py` raise `ModuleNotFoundError` with install hint
- [ ] **AC-9** — `make ci` runs full mutation suite

### Functional Requirements

- **FR-1 (mutation harness)** — One new pytest module `tests/test_mutation_suite.py` (filename pinned by DEC-m). Each mutation test: (a) copies committed fixture bytes into pytest's `tmp_path`, (b) applies exactly one corruption, (c) calls the public invariant function that guards the corrupted relation, (d) asserts `pytest.raises(InvariantError, match=<specific message>)`. Committed fixtures are never modified (findings §2.10 convention; DEC-a provenance).
- **FR-2 (AC-1 chain arithmetic)** — Truncate the committed `P60615.fasta` copy by one residue; `resolve_mature(truncated, 21)` yields a 73-residue mature chain; `verify_chain_identity(<reference chain from P60615.pdb, 74 residues>, <73-residue mature>)` raises with message matching `chain identity mismatch: pdb len 74 vs mature len 73` + `identical over the shared prefix`. The reference chain is derived via the DEC-m helper `_reference_chain(pdb_path, fasta_path, offset)` — never a hard-coded sequence or chain letter (DEC-h).
- **FR-3 (AC-2 composition)** — Replace the first residue (`M` at index 0) of the committed `P45639.fasta` copy with `X`; `composition(parse_fasta(tmp_fasta))` raises matching `unknown residue 'X' at index 0`.
- **FR-4 (AC-3 disulfide)** — Change the Cys at mature position **19** (a bonded position per the committed SSBOND record `(2,19)`; findings §2.9) to `S` in a copy of `P45639.fasta`; bonds come from `parse_pdb_ssbonds(P45639.pdb, pdb_chain_for_accession(P45639.pdb, "P45639"))`; `validate_disulfides(mutated_mature, bonds)` raises matching `disulfide position 19 is 'S', not Cys`. Per DEC-m the SSBOND chain is resolved via `pdb_chain_for_accession` — `_reference_chain` is **never** used here.
- **FR-5 (AC-4 structure identity)** — Point the selector at the committed wrong-PDB fixture: `select_toxin_chain(data/fixtures/structures/1YI7.pdb, <P60615 mature>)` raises `InvariantError`; the specific, distinct message is the unknown-SEQRES-residue breach `SEQRES record names unknown residue 'MSE'` (actual raise path verified by green test `test_1yi7_rejection_names_the_offending_record`, findings §2.9/§2.11).
- **FR-6 (AC-5 coordinate mapping)** — Copy `P45639.pdb` bytes to `tmp_path` and append one ATOM record for chain A, resSeq **37** (one past the 36-residue mature chain), resName `ALA`, built at the documented fixed columns (findings §2.10 builder convention); `map_residues(tmp_pdb, <P45639 mature>)` raises matching `lies outside the mature chain: position 37 is not in 1..36`.
- **FR-7 (AC-6 table schema)** — Build composition-table rows from the committed P45639 mature chain (test-local Counter, independent of the module under test), delete the required `count` key from row 0; `validate_composition_table(rows)` raises matching `composition table row 0 missing required column 'count'`.
- **FR-8 (AC-7 totals reconcile)** — Compute `composition(<P45639 mature>)` (sum 36 by construction), increment one count by 1 → sum 37; `check_composition(mutated_counts, 36)` raises matching `composition sum 37 != mature length 36`.
- **FR-9 (negative control)** — For AC-1's helper: running `_reference_chain` + `verify_chain_identity` on the **unmutated** committed pair returns `None` (no raise) — proving the suite fails on corruption, not on a broken harness. (DEC-m: `_reference_chain` is used for AC-1 and this control only.)
- **FR-10 (AC-8 adapters)** — The stubs already raise `ModuleNotFoundError` with `pip install` hints and are pinned by `tests/test_adapters.py` (issue-1 S3, findings §2.6). This issue adds the missing pins for the light-spec constraint "stubs must not import heavy dependencies": an AST scan of `src/venomtriage/adapters/sasa.py` and `mhci.py` asserting no `Import`/`ImportFrom` node references `freesasa`, `biopython`/`Bio`, `tensorflow`, or `mhcflurry`, plus a pin of the exact install-hint text (`venomtriage[structure]`, `venomtriage[mhci]`). No stub source change is required (both files import nothing — findings §2.7).
- **FR-11 (AC-9 CI integration)** — `make ci` (`python -m pytest tests/ -v` + `compileall`) auto-collects `tests/test_mutation_suite.py` by the `testpaths = ["tests"]` config; no Makefile change is required (findings §2.1/§2.2). Pin this with a gate test in the `test_make_ci_green` idiom: subprocess `compileall -q src tests` rc 0 + `pytest --collect-only -q tests/test_mutation_suite.py` rc 0 with the file listed (self-run excluded to avoid recursion — findings §2.10).
- **FR-12 (distinctness)** — The seven expected message substrings are pairwise distinct by construction (table in API Contracts); each test asserts its own substring, satisfying "each mutation must trigger a specific, distinct error message" (findings §1 Constraints).

### Non-Functional Requirements

- **Determinism** — No network, no timestamps, no randomness; every expected value traces to committed bytes, findings §2.8/§2.9 literals, or the mutation definition itself (NFR-1, findings §1 "deterministic").
- **Stdlib + pytest only** — New tests import only `ast`, `json`, `pathlib`, `subprocess`, `sys`, `collections.Counter`, `pytest` and `venomtriage.*` (DEC-b posture; no new dependencies — findings §2.2).
- **Hermeticity** — Committed fixture bytes untouched: `tests/test_fixtures.py::test_manifest_sha256_matches_files` and `test_manifest_covers_all_fixture_paths` stay green unmodified (findings §2.9).
- **Performance** — Suite adds ≤ 15 tests, all in-process file copies of ≤ 400 KB fixtures; `make ci` wall time must stay far under the 2-minute guardrail (issue-5 baseline: 230 passed in ~4.85s, findings §2.11).
- **Isolation** — Adapter stubs import no heavy deps at module or call time (findings §1 Constraints; FR-10).

### Out of Scope (verbatim, findings §1)

- Real adapter implementations
- Network fetch

Also out (grounded): declaring `[structure]`/`[mhci]` extras in `pyproject.toml` — README §Adapters already rules the hints "forward-looking and not yet defined" (findings §2.2); and any change to `pipeline.py`/`cli.py` — the CLI orchestration contract is DEC-l's, owned by issue-5.

## Technical Specification

### Decisions consulted (pre-Phase 3, AGENTS.md Rule 3)

All 13 entries of root `decisions.md` were read (findings §2.12). Applicable to this issue:

| Entry | How it constrains this spec |
|-------|-----------------------------|
| **DEC-m** (2026-12-03, Issue: 6) | **Normative.** `tests/test_mutation_suite.py` is the suite filename; `_reference_chain(pdb_path, fasta_path, offset)` serves AC-1 + negative control **only**; AC-3's SSBOND chain comes from `pdb_chain_for_accession(committed PDB, "P45639")`, never from `_reference_chain`; both chains derived, never hard-coded. |
| DEC-a | Committed fixtures are SHA256-pinned data → mutations operate on `tmp_path` copies only; no new committed fixture files (corruptions are synthetic, test-local — findings §2.10). |
| DEC-b | Lint = `compileall` only → the new test file must byte-compile under `make lint`; no ruff-format dependency. |
| DEC-c | `pythonpath = ["src"]` + CI `pip install -e .` → tests import `venomtriage.*` directly; no packaging work here. |
| DEC-e | AC-1/AC-3 mature chains use the manifest `pdb_to_unp_offset` (P60615: 21; P45639: 0) via `resolve_mature` — consumed, not re-derived. |
| DEC-f | AC-3's raise is the endpoint-not-Cys row of the decision table (unconditional, not a count rule) — message literal §2.8. |
| DEC-g | AC-3's bond source: committed PDB SSBOND via `pdb_chain_for_accession` + `parse_pdb_ssbonds` (offline layer). |
| DEC-h | AC-1/AC-4 identity assertions go through `verify_chain_identity`/`select_toxin_chain` (scan-derived), never chain letters. |
| DEC-i | AC-5 exercises the numbering bridge's range guard (`resSeq 37 → position 37 ∉ 1..36`); unresolved-gap semantics untouched. |
| DEC-j / DEC-k | 1YI7 is the committed permanent wrong-PDB negative at `data/fixtures/structures/1YI7.pdb` — AC-4 consumes it read-only; no new structure fixtures. |
| DEC-l | CLI/pipeline contracts owned by issue-5; this suite calls **invariant functions directly** (the `InvariantError` is raised there; `validate_panel` stringifies them — different seam, already pinned by `tests/test_pipeline.py`). No `pipeline.py`/`cli.py` change. |

### Current-state assessment (evidence-backed)

| Area | State | Evidence (findings §) |
|------|-------|----------------------|
| 7 invariant functions | Implemented, green, message literals fixed | §2.4, §2.8, §2.11 |
| Adapter stubs | Exist; raise `ModuleNotFoundError` with `pip install` hints; import nothing | §2.6, §2.7 |
| Adapter stub tests | 2 tests pin raise + `"pip install"` substring (issue-1) | §2.6 |
| **Gap: heavy-import constraint** | Light-spec constraint "no TensorFlow, no FreeSASA" has **no test pin** | §2.6 (existing tests don't inspect imports) |
| **Gap: mutation suite** | `tests/test_mutation_suite.py` does not exist | §2.5 |
| `make ci` collection | `pytest tests/` + `testpaths=["tests"]` auto-collects any new `tests/test_*.py` — no Makefile change needed | §2.1, §2.2 |
| Hint-text extras | `[structure]`/`[mhci]` not declared in pyproject — README rules this intentional/forward-looking | §2.2 |

### Files to Modify

| File | Change |
|------|--------|
| `tests/test_adapters.py` | Append 4 tests (AC-8 completion): AST no-heavy-import scan for `sasa.py` and `mhci.py`; exact install-hint text pins (`venomtriage[structure]`, `venomtriage[mhci]`). Existing 2 tests untouched. |
| `README.md` | Layout tree (lines ~98–106): add `test_mutation_suite.py # seam V: fixture-mutation suite (issue-6)`; add a short "Mutation suite" paragraph under the Invariant layer section stating the 7-mutation matrix and that committed fixtures are mutated only in `tmp_path` copies. |

Deliberately **not** modified: `Makefile` (collection already satisfies AC-9 — §2.1; the gate test pins it), `pyproject.toml` (extras ruled forward-looking by README — §2.2), `.github/workflows/ci.yml` (CI workflow **exists** at `.github/workflows/ci.yml` — path confirmed via `find .github`; it declares a single CI step `make ci` (workflow content captured in findings §2.3) and appears in **no** sub-task's Files set, so the DoD "unchanged" claim is explicit and checkable), `src/venomtriage/adapters/*` (already satisfy AC-8 behavior — §2.7), `src/venomtriage/invariants/*` (invariants are the *subjects* under test, not the change), `data/fixtures/**` (DEC-a; read-only), `tests/test_smoke.py`/`tests/test_fixtures.py`/`tests/test_pipeline.py` (green contracts).

### Files to Create

| File | Purpose |
|------|---------|
| `tests/test_mutation_suite.py` | The 7-mutation suite + negative control + `make ci` gate pin (AC-1…AC-7, AC-9; filename pinned by DEC-m). |

### API Contracts

#### Test-local helper — `_reference_chain` (DEC-m scope: AC-1 + negative control ONLY)

```python
def _reference_chain(pdb_path, fasta_path, offset):
    """Derived reference chain sequence for the unmutated committed pair:
    mature = resolve_mature(parse_fasta(fasta_path), offset)   # DEC-e
    chain  = select_toxin_chain(pdb_path, mature)              # DEC-h scan
    return parse_pdb(pdb_path)[chain]                          # SEQRES bytes
    """
```

Never returns a hard-coded letter or sequence; never used by AC-3 (DEC-m).

#### Mutation matrix (normative — AC-1…AC-7)

| AC | Fixture copy source | Single corruption (in `tmp_path`) | Public call | Expected `InvariantError` match (distinct substring) | Expected-value source |
|----|--------------------|-----------------------------------|-------------|------------------------------------------------------|-----------------------|
| 1 chain arithmetic | `data/fixtures/fasta/P60615.fasta` | drop final residue (95→94) | `verify_chain_identity(_reference_chain(P60615.pdb, P60615.fasta, 21), resolve_mature(truncated, 21))` | `chain identity mismatch: pdb len 74 vs mature len 73` + `identical over the shared prefix` | §2.8 `pdb_chains.py:196`; 74 = mature literal §2.9; 73 = 74−1 by mutation definition |
| 2 composition | `data/fixtures/fasta/P45639.fasta` | position 1 `M`→`X` | `composition(parse_fasta(tmp_fasta))` | `unknown residue 'X' at index 0` | §2.8 `composition.py:43`; index 0 from §2.9 first byte |
| 3 disulfide | `data/fixtures/fasta/P45639.fasta` | Cys at mature position 19 → `S` | `validate_disulfides(mutated, parse_pdb_ssbonds(P45639.pdb, pdb_chain_for_accession(P45639.pdb, "P45639")))` | `disulfide position 19 is 'S', not Cys` | §2.8 `disulfides.py:132`; 19 is bonded per committed SSBOND `(2,19)` §2.9 |
| 4 structure identity | — (committed negative used read-only) | swap PDB → `data/fixtures/structures/1YI7.pdb` | `select_toxin_chain(1YI7.pdb, resolve_mature(parse_fasta(P60615.fasta), 21))` | `SEQRES record names unknown residue 'MSE'` | §2.8 `pdb_chains.py:98`; actual raise path pinned green by `test_1yi7_rejection_names_the_offending_record` |
| 5 coordinate mapping | `data/fixtures/pdb/P45639.pdb` | append ATOM chain A resSeq 37 `ALA` (fixed columns per findings §2.10 builders) | `map_residues(tmp_pdb, resolve_mature(parse_fasta(P45639.fasta), 0))` | `lies outside the mature chain: position 37 is not in 1..36` | §2.8 `pdb_chains.py:341`; 36 = mature length §2.9; 37 = 36+1 by mutation definition |
| 6 table schema | rows derived from committed P45639 mature (test-local `Counter`) | delete key `count` from row 0 | `validate_composition_table(rows)` | `composition table row 0 missing required column 'count'` | §2.8 `composition.py:82`; `COMPOSITION_SCHEMA` columns §2.8 |
| 7 totals reconcile | counts derived from committed P45639 mature | increment one count by +1 (sum 36→37) | `check_composition(counts_plus_1, 36)` | `composition sum 37 != mature length 36` | §2.8 `composition.py:56`; 36 = mature length §2.9 |

Distinctness (FR-12): the seven substrings share no common form — AC-2's match includes `at index 0` and AC-4's includes `MSE`, keeping the two "unknown residue" messages textually distinct per §2.8.

Negative control (FR-9): `_reference_chain(P60615.pdb, P60615.fasta, 21)` + `verify_chain_identity(ref, resolve_mature(parse_fasta(P60615.fasta), 21))` returns `None`.

#### Adapter stub contract (AC-8, FR-10)

```python
compute_sasa(*args, **kwargs)  -> raises ModuleNotFoundError
    # message: "FreeSASA/Biopython not installed. Install with: pip install venomtriage[structure]"
predict_mhci(*args, **kwargs)  -> raises ModuleNotFoundError
    # message: "MHCflurry not installed. Install with: pip install venomtriage[mhci]"
```

New pins in `tests/test_adapters.py`:
1. `ast.parse` each stub source; for every `ast.Import`/`ast.ImportFrom` node, the root module name must not be in `{freesasa, Bio, biopython, tensorflow, mhcflurry}` (the light-spec constraint is about the import graph itself; behavior-level import success in the dep-free CI env — §2.3 — is already exercised by the module-level imports of the existing tests).
2. `pytest.raises(ModuleNotFoundError, match=re.escape("pip install venomtriage[structure]"))` for `compute_sasa`; `…[mhci]` for `predict_mhci`.

#### CI gate contract (AC-9, FR-11)

`test_make_ci_green` in `tests/test_mutation_suite.py` (findings §2.10 idiom): subprocess `[sys.executable, "-m", "compileall", "-q", "src", "tests"]` rc 0 **and** `[sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/test_mutation_suite.py", "tests/test_adapters.py"]` rc 0 with `tests/test_mutation_suite.py` present in stdout. (This suite's own execution is the pytest half of the real `make ci` — no recursion.)

### Database Changes

- None. No tables, no migrations (test-only issue; `data/fixtures/**` untouched — DEC-a).

### External Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| — | — | **No new dependencies.** Existing: `pytest` (CI installs per §2.3), stdlib `ast`/`json`/`pathlib`/`subprocess`/`sys`/`collections`. |

## Implementation Plan

Tracer-bullet slices: each is a complete, independently verifiable vertical slice (fixture copy → corruption → public call → specific-message assertion) sized for one fresh context. All file sets come from the Technical Specification above.

| # | Sub-task | Complexity (1–5) | Depends On | Files |
|---|----------|------------------|------------|-------|
| S1 | Mutation-suite skeleton: `REPO_ROOT`/fixture path constants, DEC-scoped `_reference_chain` helper, `tmp_path` FASTA-copy idiom, **AC-1 chain-arithmetic mutation** (P60615.fasta −1 residue → `verify_chain_identity` → `pdb len 74 vs mature len 73` + `identical over the shared prefix`) **and FR-9 negative control** (unmutated pair returns `None`). Verify: `python -m pytest tests/test_mutation_suite.py -v` → 2 passed. | 3 | — (issue gate: Blocked-by #2/#3/#4 satisfied above) | Create: `tests/test_mutation_suite.py` |
| S2 | **AC-2 composition** (P45639.fasta M1→X → `unknown residue 'X' at index 0`) + **AC-7 totals reconcile** (test-local counts from committed mature, one +1 → `composition sum 37 != mature length 36`). Both guard `composition.py` with independent literals from findings §2.9. Verify: suite → 4 passed. | 2 | S1 (shared file) | Modify: `tests/test_mutation_suite.py` |
| S3 | **AC-3 disulfide** (P45639.fasta Cys19→Ser; bonds via `pdb_chain_for_accession` + `parse_pdb_ssbonds` per DEC-m/DEC-g — `_reference_chain` NOT used → `disulfide position 19 is 'S', not Cys`). Verify: suite → 5 passed. | 2 | S1, S2 (shared file) | Modify: `tests/test_mutation_suite.py` |
| S4 | **AC-4 structure identity** (committed `1YI7.pdb` read-only → `SEQRES record names unknown residue 'MSE'`) + **AC-5 coordinate mapping** (P45639.pdb bytes copied to `tmp_path`, append fixed-column ATOM chain A resSeq 37 ALA → `lies outside the mature chain: position 37 is not in 1..36`). Verify: suite → 7 passed. | 3 | S1–S3 (shared file) | Modify: `tests/test_mutation_suite.py` |
| S5 | **AC-6 table schema** (composition rows built test-local from committed mature, `count` key deleted from row 0 → `composition table row 0 missing required column 'count'`) + FR-12 distinctness register (static assertion that the seven expected substrings are pairwise distinct). Verify: suite → 9 passed. | 1 | S1–S4 (shared file) | Modify: `tests/test_mutation_suite.py` |
| S6 | **AC-8 adapter pins**: 2 exact-hint-text raises (`pip install venomtriage[structure]` / `[mhci]`) + 2 AST import-graph scans (no `freesasa`/`Bio`/`biopython`/`tensorflow`/`mhcflurry` Import nodes in either stub). Existing 2 tests untouched. Verify: `python -m pytest tests/test_adapters.py -v` → 6 passed. **Disjoint file set from S1–S5 — parallelizable in wave 1.** | 2 | — | Modify: `tests/test_adapters.py` |
| S7 | **AC-9 gate pin + docs**: `test_make_ci_green` in the mutation suite (compileall rc 0 + `--collect-only` lists `tests/test_mutation_suite.py`, findings §2.10 idiom, no recursion); README Layout-tree line + "Mutation suite" paragraph. Verify: `make ci` fully green. | 1 | S1–S6 (gate must collect the finished suites) | Modify: `tests/test_mutation_suite.py`, `README.md` |

Scheduling note (dispatcher): wave 1 = {S1, S6} (disjoint files); wave 2 = {S2}; wave 3 = {S3}; wave 4 = {S4}; wave 5 = {S5}; wave 6 = {S7}. S1–S5+S7 share `tests/test_mutation_suite.py`, hence the serial chain (shared-file → Depends On rule).

### Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| R-1: Expected message substrings drift if an invariant module's wording changes later | Low (modules are frozen green contracts; wording is README-documented) | Assertions match the stable raise-contract substrings tabled in the mutation matrix (findings §2.8); DoD requires the issue-2/3/4 suites to stay green unmodified, so wording changes surface as paired red tests, not silent staleness. |
| R-2: AC-4 implemented naively as "no chain … identity not established" (red — 1YI7 actually breaches the unknown-residue guard first) | Medium if the matrix is ignored | Matrix row AC-4 records the verified raise path with the green-test citation (`test_1yi7_rejection_names_the_offending_record`); implementer asserts `MSE`, not `no chain`. |
| R-3: Appending an ATOM record to the real P45639.pdb copy is fragile (column alignment, resSeq collision) | Medium | Use the documented fixed-column builder idiom (findings §2.10); resSeq 37 cannot collide (chain A ATOMs are 1..36). Fallback pre-approved without spec revision: hand-built minimal SEQRES+ATOM PDB (same idiom as `test_map_residues_out_of_range_raises`) — the expected message is identical. |
| R-4: AST scan false-positives on docstring/comment mentions of "FreeSASA" | Low | Scan `ast.Import`/`ast.ImportFrom` nodes only, never raw text. |
| R-5: Implementer sandbox lacks a Python interpreter (findings §2.13) | Medium (issue-5 hit exactly this) | Same resolution as issue-5's logged error: install `python3` + `pytest` (network was available then); record in progress.md Errors and re-verify the 230-test baseline before red-green. |
| R-6: tmp FASTA copy loses the `>` header → `parse_fasta` raises before the intended guard | Low | Copy bytes verbatim and mutate only the sequence line; FR-9 negative control proves the harness path is clean. |

## Test Strategy

### Test Command

```bash
make ci                                                                          # the required gate (AC-9): pytest tests/ -v + compileall lint
python -m pytest tests/test_mutation_suite.py tests/test_adapters.py -v          # focused, this issue's seams
python -m pytest tests/test_mutation_suite.py -v                                 # inner loop (seam V only)
```

(All from repo root, offline. If the sandbox has no interpreter, apply R-5 before red-green. Coverage, if needed: stdlib `sys.settrace` idiom per `specs/issue-5-progress.md` — pytest-cov is not a declared dependency.)

### Seams

| Seam (public boundary under test) | Catches | Misses |
|-----------------------------------|---------|--------|
| **V** — the seven invariant functions' public Python API (`venomtriage.invariants` re-exports + `pdb_chains`), driven with corrupted `tmp_path` fixture copies | silent acceptance of corrupted data; wrong raise type; wrong/missing message detail; harness self-deception (via negative control) | CLI exit codes and error-line formatting (issue-5 seams R/S); panel orchestration semantics (DEC-l) |
| **C** — adapter stub module contract: `venomtriage.adapters.sasa`/`mhci` import success + call behavior + AST import-graph of the stub source files | hint text loss, silent-return regression, heavy dependency creeping into the stubs' import graph | real backend behavior (out of scope), extras resolvability (README-ruled forward-looking) |
| **T** — `make ci` gate: subprocess `compileall -q src tests` + `pytest --collect-only` of the new suites | collection errors, byte-compile breakage, CI integration regression (AC-9) | behavioral detail |

Tests live at these three seams only — no test imports private helpers of `invariants/*` modules (`_check_endpoint`, `_read_seqres`, …) or monkeypatches internals. The only test-local helper is `_reference_chain` (DEC-m scope: AC-1 + negative control).

### Unit Tests (seam V)

- [ ] AC-1 chain arithmetic: truncated P60615 FASTA copy → `verify_chain_identity` raises, message matches `chain identity mismatch: pdb len 74 vs mature len 73` and `identical over the shared prefix` — seam: V — expected from findings §2.8 (`pdb_chains.py:196` skeleton) + §2.9 literals (74; 73 = 74−1 by mutation definition).
- [ ] AC-2 composition: P45639 FASTA copy with position-1 `X` → `composition` raises matching `unknown residue 'X' at index 0` — seam: V — expected from §2.8 (`composition.py:43`) + §2.9 first byte (`M`).
- [ ] AC-3 disulfide: P45639 copy with Cys19→Ser, bonds from `pdb_chain_for_accession`+`parse_pdb_ssbonds` (DEC-m/DEC-g) → `validate_disulfides` raises matching `disulfide position 19 is 'S', not Cys` — seam: V — expected from §2.8 (`disulfides.py:132`) + committed SSBOND `(2,19)` (§2.9).
- [ ] AC-4 structure identity: `select_toxin_chain(1YI7.pdb, P60615 mature)` raises matching `SEQRES record names unknown residue 'MSE'` — seam: V — expected from §2.8 (`pdb_chains.py:98`) + green-test evidence `test_1yi7_rejection_names_the_offending_record` (R-2).
- [ ] AC-5 coordinate mapping: P45639 PDB copy + appended ATOM resSeq 37 → `map_residues` raises matching `lies outside the mature chain: position 37 is not in 1..36` — seam: V — expected from §2.8 (`pdb_chains.py:341`) + §2.9 (mature 36; 37 = 36+1).
- [ ] AC-6 table schema: composition rows minus `count` key at row 0 → `validate_composition_table` raises matching `composition table row 0 missing required column 'count'` — seam: V — expected from §2.8 (`composition.py:82`) + `COMPOSITION_SCHEMA` columns.
- [ ] AC-7 totals reconcile: derived counts with one +1 → `check_composition(counts, 36)` raises matching `composition sum 37 != mature length 36` — seam: V — expected from §2.8 (`composition.py:56`) + §2.9 (sum 36 by construction; 37 = 36+1).
- [ ] FR-9 negative control: unmutated pair → `_reference_chain` + `verify_chain_identity` returns `None` — seam: V — expected from DEC-h equality contract (this spec, helper contract).
- [ ] FR-12 distinctness register: the seven expected substrings are pairwise distinct (static set check inside the suite) — seam: V — expected from findings §2.8 table (structurally distinct message prefixes).

### Unit Tests (seam C)

- [ ] `compute_sasa(anything)` raises `ModuleNotFoundError` matching `re.escape("pip install venomtriage[structure]")` — seam: C — expected from stub source verbatim (findings §2.7).
- [ ] `predict_mhci(anything)` raises `ModuleNotFoundError` matching `re.escape("pip install venomtriage[mhci]")` — seam: C — expected from §2.7 verbatim.
- [ ] AST scan `sasa.py`: no `Import`/`ImportFrom` root in `{freesasa, Bio, biopython, tensorflow, mhcflurry}` — seam: C — expected from light-spec constraint (findings §1) + §2.7 (stubs import nothing).
- [ ] AST scan `mhci.py`: same — seam: C — same source.

### Integration Tests (seam V + existing suites co-green)

- [ ] `python -m pytest tests/ -q` → all prior 230 tests **plus** the new suites pass together; `tests/test_fixtures.py` stays green unmodified, proving committed fixture bytes untouched by the mutation copies — seam: V (whole-suite run) — expected baseline from findings §2.11.
- [ ] Existing AC-8 pins (`tests/test_adapters.py` first 2 tests) still pass after S6 additions — seam: C — expected from §2.6 verbatim.

### E2E Scenarios (seam T)

- [ ] `make ci` green: full suite + `compileall -q src tests` — seam: T — light-spec Foundry-fit verification ("`make ci` passes", findings §1).
- [ ] Collection pin: `pytest --collect-only -q tests/test_mutation_suite.py` rc 0 with the file listed (AC-9 without Makefile change) — seam: T — expected from pyproject `testpaths` + Makefile `test` target (findings §2.1/§2.2).

### Edge Cases

- [ ] AC-5 boundary: resSeq 37 is exactly `len(mature)+1` — the smallest out-of-range add — seam: V — expected from §2.8 range guard (`mature_pos > len(mature_seq)`).
- [ ] AC-6 row index: the corrupted row is index 0 and the message names it (`row 0`) — seam: V — expected from §2.8 enumerate contract.
- [ ] AC-2 vs AC-4 non-collision: `unknown residue 'X' at index 0` (one-letter, FASTA side) and `unknown residue 'MSE'` (three-letter, SEQRES side) must not match each other's `match=` — seam: V — expected from §2.8 message shapes (R-2 guard).
- [ ] Header preservation: every FASTA copy keeps the `>` line so `parse_fasta` succeeds before the invariant under test runs — seam: V — expected from `parse_fasta` contract (README table, findings §2.4).

**Expected-value provenance:** every literal above traces to findings.md §2.8 (raise-message skeletons read from module source), §2.9 (committed fixture bytes), §2.7 (stub source), green-test citations, or the mutation definitions in this spec (e.g. 73 = 74−1) — never from re-running the code under test.

## Definition of Done

- [ ] All acceptance criteria satisfied — AC-1 (S1, seam V), AC-2/AC-7 (S2, V), AC-3 (S3, V), AC-4/AC-5 (S4, V), AC-6 (S5, V), AC-8 (S6 + existing pins, C), AC-9 (S7, T)
- [ ] Unit test coverage ≥ 80% for changed files — changed files are `tests/test_mutation_suite.py` + `tests/test_adapters.py` (every test function executes in the suite run; substantive gate: all 7 raise paths + both stubs exercised, 100% of the mutation matrix); if a number is required, repo stdlib-trace idiom (no pytest-cov)
- [ ] Integration tests passing in CI — `make ci` green locally (seam T) and `.github/workflows/ci.yml` **unchanged-and-green**: CI workflow **exists** at `.github/workflows/ci.yml` (path confirmed via `find .github`), declares a single CI step `make ci` (content captured in findings §2.3), and is deliberately not modified by any sub-task — listed in "Deliberately not modified" above and touched by **no** sub-task's Files set, so "unchanged" is explicit and checkable; "green" follows from the issue-5 baseline (230 passed, findings §2.11) since neither the workflow nor any file it runs changes; prior 230 tests stay green **unmodified** (findings §2.11)
- [ ] API documentation updated — README Layout-tree line + "Mutation suite" paragraph (S7); Adapters section already correct (findings §2.2), no change
- [ ] No performance regressions — `make ci` wall time recorded vs issue-5 baseline (230 passed, ~4.85s), guardrail < 2 min; new tests are in-process `tmp_path` copies of ≤ 400 KB fixtures
- [ ] Code review approved — incl. checks: DEC-m scope held (`_reference_chain` only in AC-1 + control; AC-3 uses `pdb_chain_for_accession`), `data/fixtures/**` byte-untouched (`test_fixtures.py` green), `tests/test_smoke.py`/`test_fixtures.py`/`test_pipeline.py` unmodified, no new dependencies, no network import in the new tests
- [ ] Distinctness gate: seven expected substrings pairwise distinct (FR-12 register test green)
- [ ] Blocker gate recorded: #2/#3/#4 satisfaction evidence (findings §2.11 + §2.13 baseline) present in `issue-6-progress.md`
- [ ] Post-Phase-6 decision check: DEC-m already covers the only cross-issue judgment; append a new `decisions.md` entry **only if** implementation reveals one (Engram unavailable in sandbox — file is the source of truth, logged per AGENTS.md Rule 9 fallback)

> **Gate (AGENTS.md Rule 6):** do not declare complete until every box above is checked with an `Evidence:` line in `issue-6-progress.md`.
