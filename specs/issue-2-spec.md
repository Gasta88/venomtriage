# Spec: issue-2

**Title:** Invariants: composition & physchem
**Source:** `specs/issue-2-findings.md` §1 (GitHub issue #2, verbatim) · **Base branch:** `ai/integration`
**Blocked by:** #1 — Bootstrap: package, fixtures, provenance, CI *(findings.md §1, "Blocked by" section; this section gates the whole issue. **Blocker status: SATISFIED** — issue-1 is implemented in this baseline: package importable via `pythonpath=["src"]`, four FASTA fixtures + `panel.tsv` + `manifest.json` committed and hash-verified, `make ci` green (findings.md §2.1). This issue may start immediately.)*

## Requirements

### User Story
As a protein engineer, I want composition and physchem invariants validated before downstream analysis, so that incorrect sequences are caught immediately.
*(verbatim — findings.md §1, "User story")*

### Acceptance Criteria
*(from findings.md §1, verbatim; IDs assigned for traceability)*

- [ ] **AC-1:** `parse_fasta()` returns sequence from committed fixtures
- [ ] **AC-2:** `resolve_mature(precursor, signal_start)` returns correct mature chain for all four toxins
- [ ] **AC-3:** `composition(sequence)` returns amino-acid counts that sum to mature length
- [ ] **AC-4:** `InvariantError` raised if counts don't sum to mature length
- [ ] **AC-5:** `InvariantError` raised if unknown residues present
- [ ] **AC-6:** Table schema validation passes on composition output
- [ ] **AC-7:** All four panel fixtures pass composition invariants

### Functional Requirements
Derived from Goal + Acceptance criteria (findings.md §1):

- **FR-1 — FASTA parsing.** `parse_fasta(path)` reads a committed `data/fixtures/fasta/{ACC}.fasta` file, drops the `>` header line, strips whitespace, and returns the concatenated one-letter sequence string (AC-1). Reuses the FASTA idiom already committed in `tests/test_fixtures.py` (findings.md §2.7): `"".join(ln.strip() for ln in text.splitlines() if ln and not ln.startswith(">"))`.
- **FR-2 — UniProt TSV parsing.** `parse_uniprot_tsv(path)` reads a tab-separated UniProt-style table (`data/fixtures/panel.tsv` is the committed instance, DEC-a header `accession	protein_name	organism	fasta_path	pdb_path`) and returns a list of row dicts keyed by the header columns (Goal: "Parse FASTA and UniProt TSV inputs"). Field-count mismatch per row is a violation → `InvariantError`.
- **FR-3 — Precursor→mature resolution.** `resolve_mature(precursor, signal_start)` returns `precursor[signal_start:]` — the mature chain obtained by splitting the precursor at the signal-peptide boundary (AC-2). `signal_start` is a 0-indexed split position supplied by the caller **from a UniProt annotation** (Constraint: "Mature resolution uses UniProt annotations, not pipeline output"); the committed `manifest.json` `pdb_to_unp_offset` is the annotation-derived value used to drive it for the four panel toxins (findings.md §2.6).
- **FR-4 — Amino-acid composition.** `composition(sequence)` returns a mapping of one-letter residue → integer count over the 20 standard amino acids (AC-3). For a mature chain it must satisfy `sum(composition(mature).values()) == len(mature)`.
- **FR-5 — Sum-to-length invariant.** If the counts produced/validated do not sum to the mature length, raise `InvariantError` (AC-4). This is the core "no residue silently dropped or double-counted" guard.
- **FR-6 — Unknown-residue invariant.** If the sequence contains any character outside the 20 standard codes (e.g. `X`, `U`, `B`, `Z`, `J`, digits, whitespace), raise `InvariantError` (AC-5).
- **FR-7 — Composition table + schema validation.** Composition is emitted as a table (rows with declared columns); a schema validator enforces required columns, per-column types, and declared value ranges, and passes on well-formed composition output (AC-6; Constraint: "Table schemas enforced: required columns, types, declared value ranges").
- **FR-8 — Specific error type.** All invariant violations raise the package-specific `InvariantError` (not a bare `ValueError`/`AssertionError`), so downstream stages can distinguish invariant breaches from ordinary errors (Goal; AC-4, AC-5).
- **FR-9 — Panel-wide pass.** Running the composition invariant pipeline over all four committed panel fixtures (P60615, P01391, P01398, P45639) succeeds with no `InvariantError` (AC-7).

### Non-Functional Requirements
- **Constraint — stdlib only, no network:** runtime imports limited to the Python standard library; no network calls (findings.md §1, Constraints). Parsing, splitting, counting, and schema checks are all pure stdlib (`pathlib`, `csv`, `collections.Counter`). Dev/test tooling (pytest) is exempt — not a runtime dependency.
- **Constraint — mature from annotation, not pipeline:** the signal-peptide boundary is taken from committed UniProt-derived annotation (`manifest.json` `pdb_to_unp_offset`), never from a tool/pipeline run output (findings.md §1, Constraints).
- **Constraint — schema enforcement:** every intermediate table is validated before the next stage runs (findings.md §1, Context: "every intermediate table is validated before the next stage runs").
- **Performance:** pure in-memory logic over ≤95-character sequences × 4 fixtures — negligible; `make ci` must stay well under its 2-minute guardrail (issue-1 baseline 0.343s, `issue-1-progress.md`). > NEEDS VERIFICATION: re-time `make ci` after this issue's tests are added (budget: still < 2 min).
- **Determinism/reproducibility:** identical checkout ⇒ identical `make ci` result; no timestamps, no network, no randomness in the invariant code or its tests.
- **Correctness / provenance:** "Silent data corruption must be structurally impossible — every number must trace to a hashed input" (issue-1 Context, carried forward). The composition invariant is the sequence-level expression of that rule.
- **Compatibility:** Python 3.11+ (`requires-python = ">=3.11"`, findings.md §2.7 pyproject).

### Out of Scope (verbatim, findings.md §1)
- Disulfide validation (separate slice)
- PDB/structure validation (separate slice)
- Report generation (separate slice)

> **Scope gap (physchem):** the light-spec **Title** is "Invariants: composition & physchem" and the **User story** mentions "composition and physchem invariants", but the **Goal** and **all seven acceptance criteria** enumerate only composition-level checks (findings.md §1, §2.9). No physicochemical property (pI, molecular weight, extinction coefficient, GRAVY, …) has an acceptance criterion. This spec therefore implements **composition invariants only** and defers **physchem** to a follow-up slice. > NEEDS VERIFICATION (human): confirm physchem is intentionally deferred (not an omission). If a physchem AC is required for this issue, it must be added to the light spec before implementation — this spec does not invent physchem thresholds or formulas. Tracked as Risk R-2 and logged in `progress.md`.

## Technical Specification

> **Decisions consulted (revised 2026-12-02):** root `decisions.md` **exists** with **five** dated entries — four from `2026-12-01` (`Issue: 1`) plus one from `2026-12-02` (`Issue: 2`, added post-Phase 6 for this very issue) — verified via full read of the live file (supersedes the four-entry snapshot in findings.md §2.8, which predated the fifth entry). Three entries **directly constrain** this issue; two are **indirect**:
> - **DEC-a** — *Fixture layout, panel.tsv schema, and manifest location.* Scope explicitly includes "**all later issues that consume the panel or add fixtures**" → **BINDING**. This issue consumes `panel.tsv` (FR-2) and reads `manifest.json` `pdb_to_unp_offset` as the mature-boundary annotation (FR-3). It must **not** re-derive the panel header, fixture paths, or manifest schema, and must **not** add fixtures without a manifest entry.
> - **DEC-c** — *Packaging: canonical `setuptools.build_meta` backend, pytest `pythonpath=["src"]`, editable install in CI.* Scope explicitly includes "**every later test-adding issue**" → **BINDING**. New tests import the src-layout package via `pythonpath=["src"]`; no `conftest.py` sys.path hacks; `make ci` remains the gate.
> - **DEC-b** — *CI lint gate stays stdlib-only (`compileall`).* Indirect: this issue adds `src/` modules that the existing `compileall -q src tests` gate will byte-compile; no new linter is introduced. **Followed, not extended.**
> - **DEC-d** — *PDB fixture selection strictly via UniProt cross-refs.* Indirect: this issue does **not** touch PDB selection (structure validation is out of scope); it only consumes the already-committed `pdb_to_unp_offset`. **No conflict.**
> - **DEC-e** — *Mature-chain boundary from committed annotation* (`2026-12-02`, `Issue: 2`). Scope explicitly includes `src/venomtriage/invariants/composition.py` (`resolve_mature`), `data/fixtures/manifest.json` (only if Option B triggers), and "every later invariant slice that resolves precursor→mature" → **BINDING**. This entry **already rules** the mature-boundary source that was escalated during drafting: **Option A confirmed** — `signal_start == pdb_to_unp_offset`, mature chain `precursor[offset:]`, **gated by** the PDB-SEQRES equivalence test, with **Option B** (`signal_peptide_end` from UniProt `FT SIGNAL`, hashed into `manifest.json` per DEC-a) as the documented fallback if that test ever fails. The spec's approach **matches this ruling verbatim** and must **not** re-derive it.
>
> Every judgment call below agrees with these entries; the plan and DoD reference them by these labels (DEC-a…DEC-e). **The mature-boundary-source decision is already recorded** — `decisions.md` `## 2026-12-02 — Mature-chain boundary from committed annotation` (DEC-e) captures the Option-A-with-equivalence-test ruling and the Option-B fallback. **No new `decisions.md` entry is required** (see Decision Escalation and the DoD "Cross-issue decisions confirmed" box below); appending a duplicate is prohibited.

### Current-state assessment (evidence-backed)

| # | Finding | Evidence |
|---|---------|----------|
| C-1 | **No invariant layer exists.** `src/venomtriage/` contains only `__init__.py`, `cli.py`, and `adapters/*`; there is no `parse_fasta`, `resolve_mature`, `composition`, `InvariantError`, or schema validator anywhere in `src/`. | findings.md §2.2 (file inventory), §2.3 (`grep` for the six symbols → **0 files found**). |
| C-2 | **Fixtures are a precursor/mature mix.** P60615 (95 aa) and P01398 (87 aa) begin with the 21-residue signal peptide `MKTLLLTLVVVTIVCLDLGYT` and carry `pdb_to_unp_offset=21`; P01391 (71 aa) and P45639 (36 aa) carry `pdb_to_unp_offset=0`. Mature lengths (precursor − offset) = **74 / 71 / 66 / 36**. | findings.md §2.4 (verbatim sequences + char counts), §2.6 (offset table + arithmetic). |
| C-3 | **Mature-boundary convention already committed.** `tests/test_fixtures.py::test_pdb_seqres_matches_fasta_at_offset` defines the mature chain as `fasta_seq[pdb_to_unp_offset:]` and asserts it equals PDB SEQRES — this is the repo's existing, passing definition of the split. | findings.md §2.3 (grep hit), §2.7 (test excerpt lines 196–226). |
| C-4 | **FASTA-parse idiom exists in tests, not in `src/`.** The header-drop + strip + join recipe lives inline in `test_fixtures.py`; FR-1 promotes it to a reusable `src/` function so production and tests share one parser. | findings.md §2.7 (test excerpt). |
| C-5 | **All four sequences are standard-residue only.** No `X`/`U`/`B`/`Z`/`J`/digit/whitespace inside any committed sequence line → AC-5 (unknown-residue) and AC-7 (panel passes) are satisfiable on the committed data as-is. | findings.md §2.4 (raw observation). |
| C-6 | **`pytest.raises(match=...)` is the established error-contract idiom.** | findings.md §2.7 (`test_adapters.py` excerpt). |
| C-7 | **Gate + import config already in place** (`pythonpath=["src"]`, `testpaths=["tests"]`, `make ci` = `test`+`lint`=`compileall`). No packaging change needed to add code+tests. | findings.md §2.7 (pyproject, Makefile), §2.1. |

### Decision Escalation (mature-boundary source) — **ALREADY RULED (DEC-e, `2026-12-02`): Option A confirmed**

> **Status:** this was escalated as an open judgment call during drafting; it is now **resolved and recorded** in `decisions.md` `## 2026-12-02 — Mature-chain boundary from committed annotation` (DEC-e), whose Scope covers `src/venomtriage/invariants/composition.py`. **Option A is the adopted ruling** (Option B is its documented fallback). The analysis below is retained as the rationale that produced DEC-e and is **not** re-opened; the plan and DoD implement it directly.

**The question (now answered by DEC-e):** what is the committed *UniProt annotation* that supplies `signal_start` for `resolve_mature` (FR-3, AC-2)? The Constraint forbids "pipeline output" and mandates "UniProt annotations"; the only committed sequence-offset field is `manifest.json` `pdb_to_unp_offset` (findings.md §2.6), a *PDB↔UniProt numbering* offset rather than a UniProt *signal-peptide feature*.

- **Option A (ADOPTED by DEC-e):** Reuse `pdb_to_unp_offset` as `signal_start`. It is committed, provenance-backed (DEC-d: derived from the UniProt entry's own PDB cross-ref at retrieval), and already equals the signal length for both precursors (21) and 0 for both already-mature fixtures — so `precursor[offset:]` yields the correct mature chain for all four (findings.md §2.6, C-2/C-3).
- **Option B (documented fallback per DEC-e):** Add a dedicated `signal_peptide_end` field per accession to `manifest.json`, fetched from the UniProt entry's `FT SIGNAL` annotation at implementation time (network allowed only then, per offline-CI rule), and drive `resolve_mature` from it. Triggered **only if** the equivalence test fails for some accession.
- **Ruling (DEC-e): Option A**, with the **equivalence test** asserting `resolve_mature(parse_fasta(acc), pdb_to_unp_offset)` equals the committed PDB SEQRES mature chain for all four accessions. Rationale: A is verifiable entirely offline against committed bytes and reuses the repo's existing passing convention (C-3); B needs a live UniProt `FT SIGNAL` fetch that this sandbox cannot perform (bash allow-list blocks network; extdocs already flagged UniProt REST as UNRESOLVED in issue-1). B remains the cleaner long-term contract and is the recorded fallback if the offline gate ever fails.

> **NEEDS VERIFICATION (implementer, red-first):** the DEC-e gate is the **offline** equivalence test — assert `resolve_mature(parse_fasta(acc), pdb_to_unp_offset)` equals the SEQRES-derived mature chain already pinned green by `tests/test_fixtures.py::test_pdb_seqres_matches_fasta_at_offset` (C-3) for all four accessions; this needs no network. If it ever fails for an accession, DEC-e directs the upgrade to Option B (add `signal_peptide_end`, fetched + hashed into `manifest.json` per DEC-a) and logging it in `progress.md` — do **not** silently reinterpret the offset.

### Files to Modify

| File | Change |
|------|--------|
| `data/fixtures/manifest.json` | **Only if the DEC-e fallback (Option B) triggers** at implementation (equivalence test fails): add `signal_peptide_end` per accession (fetched from UniProt `FT SIGNAL`). Under DEC-e's adopted Option A, **no manifest change** (DEC-a: never add fixtures/fields without provenance). |
| `README.md` | Add an "Invariant layer" section documenting `parse_fasta`, `parse_uniprot_tsv`, `resolve_mature`, `composition`, the composition table schema, and `InvariantError` semantics (DoD "API documentation updated"). No schema/fixture changes to document under Option A. |

### Files to Create

| File | Purpose |
|------|---------|
| `src/venomtriage/errors.py` | Define `InvariantError(Exception)` (and a base `VenomtriageError` if desired) — the single specific exception type for all invariant violations (FR-8, AC-4/AC-5). |
| `src/venomtriage/invariants/__init__.py` | Package marker for the invariant layer; re-export the public API (`parse_fasta`, `parse_uniprot_tsv`, `resolve_mature`, `composition`, `validate_composition_table`). |
| `src/venomtriage/invariants/parsers.py` | `parse_fasta(path)` and `parse_uniprot_tsv(path)` — stdlib-only readers over committed fixtures (FR-1, FR-2, AC-1). |
| `src/venomtriage/invariants/composition.py` | `resolve_mature(precursor, signal_start)`, `composition(sequence)`, `check_composition(counts, mature_length)` (sum + unknown-residue invariants), and the composition-table schema + `validate_composition_table(rows)` (FR-3…FR-7). |
| `tests/test_invariants_parsers.py` | Seams **A/B** contract tests: FASTA + TSV parsing against committed fixtures (AC-1, FR-1/FR-2). |
| `tests/test_invariants_composition.py` | Seams **C/D/E**: `resolve_mature` for all four toxins, `composition` sum invariant, `InvariantError` on bad sum / unknown residues, schema validation (AC-2…AC-6). |
| `tests/test_invariants_panel.py` | Seam **F**: end-to-end composition invariants over all four committed panel fixtures (AC-7). |

### API Contracts

#### Python API — `venomtriage.errors`
```python
class InvariantError(Exception):
    """Raised when a data invariant (composition sum, unknown residue, table
    schema, parse shape) is violated. Distinct from ValueError/AssertionError."""
```
- Message must name the failing accession/sequence and the breached rule (e.g. `"composition sum 73 != mature length 74 (P60615)"`, `"unknown residue 'X' at index 12 (P01391)"`). Tests assert on the exception **type** and a stable substring, not full text.

#### Python API — `venomtriage.invariants.parsers.parse_fasta(path) -> str`
- **Input:** path to a committed FASTA (`data/fixtures/fasta/{ACC}.fasta`).
- **Output:** concatenated one-letter sequence (header line dropped, whitespace stripped), e.g. for P45639 → `"MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR"` (36 chars, findings.md §2.4).
- **Raises:** `InvariantError` if the file has no sequence line after the header, or the header line does not start with `>`.
- **Idempotent/pure:** stdlib `pathlib` only; no network.

#### Python API — `venomtriage.invariants.parsers.parse_uniprot_tsv(path) -> list[dict[str, str]]`
- **Input:** path to a UniProt-style TSV; committed instance `data/fixtures/panel.tsv` (DEC-a header).
- **Output:** list of row dicts keyed by header columns (`accession`, `protein_name`, `organism`, `fasta_path`, `pdb_path`).
- **Raises:** `InvariantError` if any data row's field count ≠ header column count.
- **Impl note:** stdlib `csv.reader(delimiter="\t")`; header is row 0.

#### Python API — `venomtriage.invariants.composition.resolve_mature(precursor: str, signal_start: int) -> str`
- **Output:** `precursor[signal_start:]` (mature chain).
- **Expected for the four panel toxins** (AC-2), using committed sequences + `pdb_to_unp_offset` (findings.md §2.4/§2.6, Option A):
  | accession | precursor_len | signal_start | mature_len | mature starts with |
  |-----------|--------------|--------------|------------|--------------------|
  | P60615 | 95 | 21 | **74** | `IVCHTTATSPISAVTCPPG…` |
  | P01391 | 71 | 0 | **71** | `IRCFITPDITSKDCPNGHV…` |
  | P01398 | 87 | 21 | **66** | `RTCLISPSSTPQTCPNGQD…` |
  | P45639 | 36 | 0 | **36** | `MCMPCFTTDHQMARKCDDC…` |
- **Raises:** `InvariantError` if `signal_start` is negative or ≥ len(precursor) (empty/invalid mature chain).

#### Python API — `venomtriage.invariants.composition.composition(sequence: str) -> dict[str, int]`
- **Output:** residue → count over the 20 standard codes only; `sum(values()) == len(sequence)` by construction.
- **Raises:** `InvariantError` on any non-standard residue (AC-5).
- **Worked example (independent literal, for tests):** `composition("ACDEFGHIKLMNPQRSTVWY")` → 20 entries each `1`, sum `20` (the 20 standard codes, one each — findings.md §2.4 standard-residue observation).

#### Python API — `venomtriage.invariants.composition.check_composition(counts: dict[str,int], mature_length: int) -> None`
- **Behavior:** raises `InvariantError` if `sum(counts.values()) != mature_length` (AC-4). Pure validator so the sum rule can be tested independently of `composition` (which by construction always sums).

#### Data contract — composition table + schema (AC-6)
Composition is emitted as a table of rows; the schema declares required columns, types, and value ranges:
```python
COMPOSITION_SCHEMA = {
    "columns": ["residue", "count"],
    "types":   {"residue": str, "count": int},
    "ranges":  {"residue": STANDARD_20, "count": (0, None)},  # residue ∈ 20 codes; count ≥ 0
}
```
- `validate_composition_table(rows, schema=COMPOSITION_SCHEMA) -> None` raises `InvariantError` if: a required column is missing, a value has the wrong type, or a value falls outside its declared range (Constraint: "required columns, types, declared value ranges").
- Passes on well-formed composition output for all four fixtures (AC-6).

### Database Changes
- **None.** No table, no migration. Composition "table" is an in-memory row list, not a DB table. (Data contracts above are Python structures over flat files.)

### External Dependencies
| Package | Version | Purpose |
|---------|---------|---------|
| *(runtime)* | **none — stdlib only** | `pathlib`, `csv`, `collections.Counter` only. Constraint: "Stdlib only; no network calls" (findings.md §1). |
| pytest | dev/CI only (already installed in ci.yml) | `make test` for the new `tests/test_invariants_*.py`. |
| setuptools | build only, `setuptools.build_meta` (DEC-c, already set) | unchanged — no packaging edit needed to add `src/` modules. |
| Network | **never** (offline CI) | Under Option A no fetch is needed; under Option B a one-off UniProt `FT SIGNAL` fetch occurs at implementation time only, results committed to `manifest.json` (DEC-a/DEC-d). |

## Implementation Plan

**Blocked by:** #1 — Bootstrap (findings.md §1). **Gate status: SATISFIED** — issue-1 is implemented in this baseline (package importable, four FASTA + panel.tsv + manifest.json committed, `make ci` green; findings.md §2.1). The issue is ready to start; no external blocker remains.

Tracer-bullet slices — each is vertical (flows through its own layers) and verifiable alone. **File sets are pairwise disjoint except where a slice appends to a file owned by an earlier slice** (parsers.py: S1→S2; composition.py: S3→S4→S5); those shared-file edges are the `Depends On` links. After S1, **S2 and S3 are disjoint and may run in parallel** (`/implement-spec 2 --max-parallel 2` → wave {S2, S3}); S4→S5 are sequential on composition.py; S6 is the final integration + docs slice.

| # | Sub-task | Complexity (1–5) | Depends On | Files |
|---|----------|------------------|------------|-------|
| S1 | **`InvariantError` + FASTA parse (tracer).** Red: `python -m pytest tests/test_invariants_parsers.py` → import error (no `venomtriage.invariants`). Green: define `InvariantError` in `errors.py`; `parse_fasta(path)` drops `>` header, strips whitespace, joins lines, returns str; raises `InvariantError` on missing header / empty sequence. Test parses `P45639.fasta` → length 36, sequence == `MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR` (findings.md §2.4 literal). Verify: `python -m pytest tests/test_invariants_parsers.py -v` green. (AC-1; FR-1, FR-8; C-1, C-4, C-5) | 2 | — | `src/venomtriage/errors.py`, `src/venomtriage/invariants/__init__.py`, `src/venomtriage/invariants/parsers.py`, `tests/test_invariants_parsers.py` |
| S2 | **UniProt TSV parse.** Red: add `parse_uniprot_tsv` test → AttributeError. Green: `parse_uniprot_tsv(path)` via `csv.reader(delimiter="\t")`, header→row dicts, `InvariantError` on per-row field-count mismatch. Test parses committed `panel.tsv` → 4 rows, accession set == {P60615,P01391,P01398,P45639}, each row has the 5 DEC-a columns. Verify: `python -m pytest tests/test_invariants_parsers.py -v` green. (Goal "parse UniProt TSV"; FR-2; DEC-a) | 2 | S1 | `src/venomtriage/invariants/parsers.py`, `tests/test_invariants_parsers.py` |
| S3 | **`resolve_mature` (signal split).** Red: `tests/test_invariants_composition.py` import error. Green: `resolve_mature(precursor, signal_start)` → `precursor[signal_start:]`; `InvariantError` if `signal_start < 0` or `>= len(precursor)`. Test the four-toxin table (AC-2): P60615→74, P01391→71, P01398→66, P45639→36, each `== parse_fasta(acc)[pdb_to_unp_offset:]` and mature prefix per API table. Verify: `python -m pytest tests/test_invariants_composition.py -v` green. (AC-2; FR-3; C-2, C-3) | 2 | S1 | `src/venomtriage/invariants/composition.py`, `tests/test_invariants_composition.py` |
| S4 | **`composition` + sum + unknown-residue invariants.** Green: `composition(seq)` → `dict[str,int]` over STANDARD_20, `InvariantError` on any non-standard residue (AC-5); `check_composition(counts, mature_length)` raises `InvariantError` if `sum != mature_length` (AC-4). Worked example `composition("ACDEFGHIKLMNPQRSTVWY")` → 20×1, sum 20; negative controls: `composition("...X...")` raises; `check_composition({"A":73}, 74)` raises. Verify: `python -m pytest tests/test_invariants_composition.py -v` green. (AC-3, AC-4, AC-5; FR-4, FR-5, FR-6) | 3 | S3 | `src/venomtriage/invariants/composition.py`, `tests/test_invariants_composition.py` |
| S5 | **Composition table + schema validation.** Green: emit composition as rows `[{residue, count}, …]`; `COMPOSITION_SCHEMA` (columns/types/ranges per Data contract); `validate_composition_table(rows, schema)` raises `InvariantError` on missing column / wrong type / out-of-range (residue ∉ 20, count < 0). Test: well-formed table for P45639 passes; three malformed variants raise. Verify: `python -m pytest tests/test_invariants_composition.py -v` green. (AC-6; FR-7) | 3 | S4 | `src/venomtriage/invariants/composition.py`, `tests/test_invariants_composition.py` |
| S6 | **Panel-wide invariant + docs.** Green: `tests/test_invariants_panel.py` runs parse_fasta→resolve_mature→composition→check_composition→validate_composition_table for all four fixtures, asserting no `InvariantError` (AC-7). `README.md`: "Invariant layer" section (API + schema + `InvariantError` semantics). Verify: `make ci` green (test + `compileall` lint, offline). (AC-7; FR-9; DoD docs) | 2 | S1, S2, S3, S4, S5 | `tests/test_invariants_panel.py`, `README.md` |

**Suggested commands:** `/implement-spec 2 --max-parallel 2` → wave 1 {S1}; wave 2 {S2, S3} (disjoint); then S4 → S5 → S6. `/implement-loop 2` / `/letsgo 2` stay sequential.

### Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| R-1: Mature-boundary source (Option A `pdb_to_unp_offset`) diverges from the UniProt `FT SIGNAL` annotation for some accession | Medium | Equivalence test in S3 asserts `resolve_mature(parse_fasta(acc), offset)` matches the committed PDB SEQRES convention (C-3, already green in `test_fixtures.py`). If divergence found, switch to Option B (add `signal_peptide_end` to manifest, fetched + hashed per DEC-a) and log in `progress.md` `## Errors`; never silently reinterpret the offset. |
| R-2: Physchem scope gap — Title/Story say "physchem", ACs do not | Medium | Spec implements composition only; physchem deferred pending human confirmation (Requirements "Scope gap"; NEEDS VERIFICATION). Do not invent pI/MW formulas. If a physchem AC is required, revise the light spec first. |
| R-3: Composition-table column/type/range schema is defined by *this spec*, not the light spec | Medium | The schema is the explicit contract (Data contract §). Tests assert against it. If a downstream issue expects different columns, it revises this contract in a new spec — flagged so reviewers know the shape is a spec decision, not a given. |
| R-4: "Unknown residue" boundary — are `U`(selenocysteine)/`O`(pyrrolysine)/`B`/`Z`/`X` unknown? | Low | `STANDARD_20` is the whitelist (the 20 canonical codes); everything else, incl. U/O/B/Z/X/J, raises `InvariantError`. None appear in the committed fixtures (C-5), so AC-7 is unaffected; the decision is documented in S4 and the API contract. |
| R-5: `signal_start` off-by-one (UniProt SIGNAL is 1-indexed inclusive; slice start is 0-indexed) | Low | `resolve_mature` takes the **0-indexed slice start** = `pdb_to_unp_offset` (matches the existing `fasta_seq[offset:]` convention, C-3). S3 test asserts mature length == precursor_len − offset, catching any off-by-one. |
| R-6: Coverage bar missed if only happy-path tested | Low | S3/S4/S5 unit tests enumerate branches: negative/out-of-range `signal_start`, empty mature, unknown residue, bad sum, missing column, wrong type, out-of-range value → every `raise` exercised. DoD requires ≥80% on changed files. |
| R-7: Implementer sandbox blocks `pytest`/`pip` (bash allow-list) | Medium | All run-commands are red-first verification steps for the implementer (who has a normal shell); the spec author records static evidence only. If the implementer also cannot run tests, mark issue Blocked per Foundry contract — never fake green output. |

## Test Strategy

### Test Command
```bash
make ci                                              # full gate: python -m pytest tests/ -v  +  python -m compileall -q src tests
python -m pytest tests/test_invariants_parsers.py -v    # focused (S1, S2)
python -m pytest tests/test_invariants_composition.py -v # focused (S3, S4, S5)
python -m pytest tests/test_invariants_panel.py -v       # focused (S6)
python -m pytest tests/ --cov=src/venomtriage/invariants --cov=src/venomtriage/errors  # DoD coverage (dev-env pytest-cov; runtime stays stdlib-only)
```
All pytest commands run **offline** on committed fixtures only (Constraint, findings.md §1). `pytest-cov` is a dev-env tool; it is not a runtime dependency (DEC-c / issue-1 precedent).

### Seams
| Seam (public boundary under test) | Catches | Misses |
|-----------------------------------|---------|--------|
| **A — FASTA parser**: `parse_fasta(path) -> str` (public function over a committed file) | header/whitespace handling regressions, wrong sequence returned, empty/missing-header file not rejected | internal line-splitting loop details |
| **B — TSV parser**: `parse_uniprot_tsv(path) -> list[dict]` | wrong column mapping, missing rows, field-count mismatch not rejected | `csv` internals |
| **C — mature resolver**: `resolve_mature(precursor, signal_start) -> str` | wrong mature chain for the four toxins, off-by-one at the split, invalid `signal_start` not rejected | how `signal_start` was obtained |
| **D — composition + invariants**: `composition(seq)`, `check_composition(counts, mature_length)` | counts not summing to length silently passing, unknown residue accepted, wrong exception type | `Counter` internals |
| **E — table schema**: `validate_composition_table(rows, schema)` | missing column / wrong type / out-of-range value passing, malformed table not rejected | downstream consumers |
| **F — panel-wide pipeline**: the four fixtures end-to-end (parse→resolve→composition→validate) | any invariant regressing on real committed data | synthetic-only cases |
| **G — `make ci` gate**: Makefile targets as CI invokes them | gate breakage, lint bypass, collection issues | runner-specific failures |

Tests live at these seams only; the implementer works red-green and may **not** test internals or add tests at undeclared seams.

### Unit Tests
- [ ] `test_parse_fasta_returns_sequence` — `parse_fasta("data/fixtures/fasta/P45639.fasta")` == `"MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR"` and `len == 36` — seam: **A** (expected literal: findings.md §2.4 verbatim sequence)
- [ ] `test_parse_fasta_drops_header_and_joins_lines` — `parse_fasta(P60615)` has no `>`/`\n`/whitespace and `len == 95` — seam: **A** (findings.md §2.4 char count; FASTA format convention)
- [ ] `test_parse_fasta_missing_header_raises` — a temp FASTA with no `>` line → `pytest.raises(InvariantError)` — seam: **A** (behavior defined in API contract; negative control)
- [ ] `test_parse_uniprot_tsv_returns_four_rows` — `parse_uniprot_tsv("data/fixtures/panel.tsv")` → 4 dicts, accession set == {P60615,P01391,P01398,P45639}, each has the 5 DEC-a columns — seam: **B** (AC-4 accessions + DEC-a header, findings.md §2.5)
- [ ] `test_parse_uniprot_tsv_field_count_mismatch_raises` — a temp TSV row with too few fields → `InvariantError` — seam: **B** (API contract; negative control)
- [ ] `test_resolve_mature_four_toxins` — for each accession, `resolve_mature(parse_fasta(acc), offset)` has mature length **74 / 71 / 66 / 36** and the documented prefix (API table) — seam: **C** (expected lengths: findings.md §2.6 precursor_len − offset arithmetic; prefixes: §2.4 literals)
- [ ] `test_resolve_mature_invalid_signal_start_raises` — `resolve_mature("ABC", -1)` and `resolve_mature("ABC", 3)` → `InvariantError` — seam: **C** (API contract; boundary: negative / == len)
- [ ] `test_composition_sums_to_length` — `composition("ACDEFGHIKLMNPQRSTVWY")` → 20 entries each `1`, `sum == 20`; and for each mature fixture `sum(composition(mature).values()) == len(mature)` — seam: **D** (worked example is the 20 standard codes one-each, independent literal; fixture sums from mature lengths)
- [ ] `test_composition_unknown_residue_raises` — `composition("ACDXCFG")` → `InvariantError` (message names residue `X`) — seam: **D** (AC-5; `STANDARD_20` whitelist from API contract)
- [ ] `test_composition_selenocysteine_raises` — `composition("MCU")` → `InvariantError` (U is non-standard here) — seam: **D** (Risk R-4 decision: only the 20 canonical codes are known)
- [ ] `test_check_composition_bad_sum_raises` — `check_composition({"A": 73}, 74)` → `InvariantError`; `check_composition({"A": 74}, 74)` → no raise — seam: **D** (AC-4; expected values are hand-built literals, not recomputed from `composition`)
- [ ] `test_validate_composition_table_passes` — well-formed rows for P45639 composition → no raise — seam: **E** (AC-6; schema from Data contract)
- [ ] `test_validate_composition_table_missing_column_raises` — a row lacking `count` → `InvariantError` — seam: **E** (Constraint "required columns")
- [ ] `test_validate_composition_table_wrong_type_raises` — `{"residue": "A", "count": "3"}` (str count) → `InvariantError` — seam: **E** (Constraint "types")
- [ ] `test_validate_composition_table_out_of_range_raises` — `{"residue": "Z", "count": 1}` (residue ∉ 20) and `{"residue": "A", "count": -1}` → `InvariantError` — seam: **E** (Constraint "declared value ranges")

### Integration Tests
- [ ] `test_mature_matches_pdb_seqres_convention` — for each accession, `resolve_mature(parse_fasta(acc), manifest.pdb_to_unp_offset)` equals the SEQRES-derived mature chain already asserted in `test_fixtures.py::test_pdb_seqres_matches_fasta_at_offset` — seam: **C** (expected value: the committed PDB SEQRES, an independent source; guards R-1/R-5 off-by-one)
- [ ] `test_panel_fixtures_pass_composition_invariants` — for all four fixtures: parse→resolve_mature→composition→check_composition→validate_composition_table, **no** `InvariantError` — seam: **F** (AC-7)
- [ ] `test_make_ci_green` — `python -m pytest tests/` collects and passes the new suites offline; `compileall` byte-compiles the new `src/` modules — seam: **G** (Foundry verification: "`make ci` passes")

### E2E Scenarios
- [ ] `test_full_invariant_pipeline` — read `panel.tsv` (TSV) → for each row `parse_fasta(fasta_path)` → `resolve_mature(precursor, offset_from_manifest)` → `composition` → `check_composition` → `validate_composition_table`; assert all four succeed and each mature length equals the committed expectation (74/71/66/36) — seam: **F → A → C → D → E** (AC-1+AC-2+AC-3+AC-6+AC-7 end-to-end; expected lengths from findings.md §2.6, not recomputed)

### Edge Cases
- [ ] `test_resolve_mature_signal_start_zero` — `resolve_mature(seq, 0)` returns the full sequence (the two already-mature fixtures P01391/P45639) — seam: **C** (findings.md §2.6 offset==0 rows)
- [ ] `test_resolve_mature_signal_start_last_index` — `resolve_mature("ABC", 2)` == `"C"` (single-residue mature, boundary just under len) — seam: **C** (API contract boundary)
- [ ] `test_composition_empty_sequence` — `composition("")` → `{}` and `check_composition({}, 0)` passes, `check_composition({}, 1)` raises — seam: **D** (empty-chain boundary; sum rule)
- [ ] `test_composition_lowercase_rejected` — `composition("acdef")` → `InvariantError` (lowercase is not a standard one-letter code) — seam: **D** (STANDARD_20 is uppercase-only; catches case-sensitivity drift)
- [ ] `test_invariant_error_is_not_plain_valueerror` — `InvariantError` is a distinct type (assert `not isinstance(exc, ValueError)` unless deliberately subclassing) so downstream stages can distinguish invariant breaches — seam: **D** (FR-8; API contract)

**Independence note:** every expected value above comes from an independent source — the verbatim FASTA sequences and char counts (findings.md §2.4), the `pdb_to_unp_offset` table and its subtraction arithmetic (§2.6), the DEC-a panel header (§2.5), the committed PDB SEQRES (existing green test, C-3), the 20-standard-residue literal worked example, or hand-built malformed-table/bad-sum fixtures. **No expected value is computed by re-running the code under test.**

## Definition of Done

- [ ] **All acceptance criteria satisfied** — AC-1 (S1/A), AC-2 (S3/C), AC-3 (S4/D), AC-4 (S4/D), AC-5 (S4/D), AC-6 (S5/E), AC-7 (S6/F); evidence = green `make ci` on `ai/integration` with every AC mapped to a passing seam test above.
- [ ] **Unit test coverage ≥ 80% for changed files** — `pytest --cov=src/venomtriage/invariants --cov=src/venomtriage/errors`; target ≥80% statement + branch on `errors.py`, `invariants/parsers.py`, `invariants/composition.py`. Every `raise` path (missing header, field-count mismatch, invalid `signal_start`, unknown residue, bad sum, missing column, wrong type, out-of-range) is exercised by an explicit negative test (R-6), so 100% of invariant branches are reachable. `pytest-cov` is a dev-env tool; runtime stays stdlib-only (DEC-c precedent). Data files (`panel.tsv`, `manifest.json`) are not coverage-eligible — gated at seams B/F.
- [ ] **Integration tests passing in CI** — the `ci` workflow (`.github/workflows/ci.yml`, DEC-c) is the required gate on `main`/`ai/integration`; the first push must show the new suites green with no network and no install beyond the existing `pip install -e .` step.
- [ ] **API documentation updated** — README "Invariant layer" section (S6) documents `parse_fasta`, `parse_uniprot_tsv`, `resolve_mature`, `composition`, `check_composition`, `validate_composition_table`, `COMPOSITION_SCHEMA` columns/types/ranges, and `InvariantError` semantics; every documented signature matches the code as committed.
- [ ] **No performance regressions** — `make ci` wall time stays < 2 min (issue-1 baseline 0.343s; `issue-1-progress.md`). New work is pure in-memory logic over ≤95-char × 4 fixtures — negligible. Record the post-issue `make ci` duration in `progress.md`. > NEEDS VERIFICATION at first green run.
- [ ] **Code review approved** — `/review-code` (spec-fidelity + standards + code reviewers); the spec-fidelity reviewer checks each DoD box and each AC against this spec, not against convenience. Physchem deferral (R-2) must be explicitly accepted by the reviewer or the light spec revised.
- [ ] **Mature-boundary source confirmed** — the R-1 equivalence test (`resolve_mature(parse_fasta(acc), pdb_to_unp_offset)` == committed PDB SEQRES mature chain) passes for all four accessions, as ruled by DEC-e; if it fails for any, the DEC-e fallback (Option B: `signal_peptide_end` fetched from UniProt `FT SIGNAL`, hashed into `manifest.json` per DEC-a) is implemented and the deviation logged in `progress.md` — never a silent reinterpretation of the offset.
- [ ] **Cross-issue decisions confirmed (already recorded)** — the mature-boundary-source ruling is **already recorded** in `decisions.md` `## 2026-12-02 — Mature-chain boundary from committed annotation` (DEC-e); do **not** append a duplicate entry. This box verifies that DEC-e **covers this implementation**: the committed `resolve_mature` matches DEC-e's Option-A ruling (`signal_start == pdb_to_unp_offset`, mature = `precursor[offset:]`, gated by the PDB-SEQRES equivalence test, Option B as documented fallback), and DEC-e's Scope (`src/venomtriage/invariants/composition.py`, `data/fixtures/manifest.json` only if Option B triggers, later precursor→mature slices) is consistent with the files this issue touches. Engram `mem_save` (`scope: global`, `topic_key: decision/2/mature-boundary-source`) is best-effort and **unavailable in this sandbox** → file-only (AGENTS.md Rule 9); since the entry already exists, no `mem_save` is required. Confirm DEC-a/DEC-c were followed, not re-derived.

> Gate (AGENTS.md Rule 6): do not declare complete until every box above is checked with an `Evidence:` line in `issue-2-progress.md`.
