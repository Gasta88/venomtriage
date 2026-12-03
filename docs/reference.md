# venomtriage reference

Detailed contracts for the CLI, report artifacts, fixtures, and the
invariant layer. For a quick start see the [README](../README.md); for
scope and non-claims see [limits.md](limits.md). Architectural rulings
live in [decisions.md](../decisions.md).

## CLI contract

Console entry point `venomtriage` (= `venomtriage.cli:main`). Every command
runs **offline**: `validate`/`run` only read committed files under the repo
root, `fetch` is a print-only stub, and neither `cli.py` nor `pipeline.py`
imports a network module (`urllib`/`socket`/`http`/`requests`) — pinned by
`tests/test_cli_fetch.py::test_fetch_modules_import_no_network`. Output is
deterministic: identical checkout ⇒ identical stdout and exit code
(panel-row order × fixed family order; no timestamps, no randomness).

| command | flags | behavior |
|---------|-------|----------|
| `venomtriage validate --panel PATH` | `--panel` (required) | Runs all three invariant families — composition, disulfides, pdb-chains — over every panel row; **collects all** failures, never fail-fast — sole exception: a row whose **composition** cell fails short-circuits that row's disulfides/pdb-chains cells (they consume the rejected mature chain, so their errors would be derivative noise); other rows still run every cell. |
| `venomtriage run --offline --panel PATH --out DIR` | `--panel`, `--out` (required), `--offline` (accepted; `run` is offline by construction) | Executes the validate pipeline; on pass, writes the deterministic report under `DIR` (created if absent): `report.md`, `report.json`, `tables/composition.csv`, `tables/disulfides.csv`, `tables/chains.csv`, `tables/adapters.csv`, plus `tables/sasa.csv` only when the `[structure]` extra is importable (see [§SASA](#sasa)). On any validate error it exits 1 and writes/creates **nothing**. |
| `venomtriage fetch --panel PATH` | `--panel` (required) | Stub: prints a message, performs no network I/O, and never reads the panel bytes (real fetch deferred to Phase 2+). |
| `venomtriage --version` | — | Prints `venomtriage 0.1.0`, exit 0. |

### Exit codes

| rc | when |
|----|------|
| 0 | every check passed (`validate`/`run`) · `--version` · `fetch` (stub always succeeds) |
| 1 | any invariant error, empty panel, or missing panel file (`validate`/`run`) · no subcommand (legacy `Usage:` line on **stdout**) |
| 2 | argparse usage error: missing/invalid flag or unknown subcommand (usage on **stderr**) |

### Output line formats

```
validate: PASS — 4 accessions × 3 families (composition, disulfides, pdb-chains)
validate: ERROR — {accession}: {family}: {InvariantError message}
validate: NOTE — {accession}: pdb-chains: {n} unresolved mature positions: {…}
validate: FAIL — {n} error(s)
validate: ERROR — panel not found: {path}
run: wrote report — {out}/report.md, {out}/report.json, {out}/tables/*.csv
run: FAILED — validate errors; no report written
fetch: stub — no network performed (real fetch deferred to Phase 2+) — panel: {path}
Usage: venomtriage [--version] <command>
```

`map_residues` gaps are **NOTE lines, never failures** (DEC-i): they do not
affect the exit code. An empty panel (header but zero data rows) is an
error, never a silent pass. The Python API behind the CLI is
`venomtriage.pipeline.validate_panel(panel_path, repo_root) ->
ValidationResult(checked, errors, notes)` — the gate the report slice
consumes before writing (see `decisions.md`, 2026-12-02 CLI orchestration
entry; the `--out` write contract transferred to `venomtriage.report`
per that entry's rule (4)).

## Report

`venomtriage run --offline --panel PATH --out DIR` writes six
deterministic artifacts, creating `DIR/` and `DIR/tables/` if absent.
When the optional `[structure]` extra is importable it also writes
`tables/sasa.csv` (seven artifacts); see [§SASA](#sasa).

| artifact | content |
|----------|---------|
| `report.md` | header (tool version + limits pointer) → Provenance → Summary → Totals → Reconciliation → Adapters → SASA → Tables index |
| `report.json` | full payload: `tool`, `limits`, `inputs`, `rows`, `totals`, `reconciliation`, `adapters`, `sasa` (`sort_keys=True`, `indent=2`, trailing `\n`) |
| `tables/composition.csv` | `accession,residue,count` — panel-row order × residue-ascending |
| `tables/disulfides.csv` | `accession,chain,start,end,kind` (DISULFIDE_SCHEMA columns) — panel-row order × (start, end, kind) |
| `tables/chains.csv` | `accession,chain,seqres_length,resolved,unresolved,unresolved_positions` — positions `;`-joined, empty cell when none |
| `tables/adapters.csv` | `adapter,status,detail` — adapter-name ascending |
| `tables/sasa.csv` | `accession,position,residue,sasa` — **present only** (`[structure]` importable); panel-row order × ascending mature `position`, `sasa` as fixed `.4f` text. Absent when `sasa.status` is `missing` (no header-only file). |

**Provenance header.** Every artifact carries the tool version and the
SHA256 of every input file the run reads — `panel.tsv` plus each row's
`fasta_path`/`pdb_path` — computed at report time over the exact bytes
read (the manifest's literals are an independent test oracle, not the
source), listed path-ascending.

**Determinism rules.** No timestamps or dates anywhere in artifacts; no
`--out` path in any artifact content; input files named by their path
*as given*; JSON key-sorted; CSVs written with `lineterminator="\n"`
(LF-only); iteration order = panel-row order × fixed section order.
Two identical invocations into different directories produce
byte-identical files — `make determinism` runs the CLI twice and
`diff -r`s the outputs as part of `make ci`.

**Reconciliation (invariant #7).** The builder states per-accession and
grand totals (mature length, composition counts, bond counts,
resolved/unresolved positions) and re-derives every stated total from
the same row data the tables serialize. Any mismatch raises
`InvariantError` **before** anything is written — a report that cannot
reconcile is structurally impossible to ship.

**Adapters are labeled, not implied.** `tables/adapters.csv` enumerates
the `venomtriage.adapters` submodules (via stdlib `pkgutil`, never a
hard-coded list) with an explicit `status` and the stub's install-hint
text. `missing` means no result was computed, and absence is never
inferred from a blank cell. The only adapter-derived values a report
renders are the SASA values in [§SASA](#sasa), and only when `sasa` is
`present`; every value there carries its backend version and input
SHA256. See [limits.md](limits.md).

### SASA

Issue-25 renders the optional SASA adapter (issue-24 `compute_sasa`,
unchanged) with provenance. Collection runs only when `collect_adapters()`
reports `sasa` `present`; otherwise the section is the `missing` shape.

- **`report.json` `sasa`** — `{status, hint, backend, inputs, rows,
  per_accession}`. Present: `status: "present"`, `hint: ""`, `backend:
  {name: "biopython", version: <Bio.__version__>, algorithm:
  "ShrakeRupley", probe_radius: 1.4, n_points: 100}`, `inputs`: one
  `{accession, path, sha256}` per panel PDB (path-ascending; SHA256 over
  the exact committed bytes), `rows`: `{accession, position, residue,
  sasa}` in panel-row order × ascending mature `position`, and
  `per_accession`: `{accession, chain, unresolved}` in panel-row order.
  Missing: `status: "missing"`, `hint` = the install hint, `backend:
  null`, and `inputs`/`rows`/`per_accession` all `[]`.
- **`report.md` `## SASA`** — `- status:` line first. Present: `- backend:`,
  one `- input: <path> <sha256>` per PDB, then a table of
  `accession | chain | residues | unresolved`. Missing: `- status: missing`
  and `- reason:` with the install hint.
- **`tables/sasa.csv`** — written only when `status` is `present`, after
  `validate_sasa_table(SASA_SCHEMA)` passes. Header `accession,position,
  residue,sasa`; LF-only; `sasa` as `f"{x:.4f}"`.
- **Schema gate.** `SASA_SCHEMA` declares `accession` str, `position` int
  ≥ 1, `residue` in the 20 standard one-letter codes, and `sasa` float ≥ 0
  and finite.
  A breach raises `InvariantError` before anything is written.
- **Isolation.** SASA never enters `totals`, `reconciliation`, or the
  four core CSV schemas. The C-9 literals (247 / 38 / 19) are unchanged
  with or without the extra. Unresolved positions are reported in
  `per_accession`, never as `sasa.csv` rows.
- **Determinism.** Same committed bytes + same Biopython build ⇒
  byte-identical outputs. The installed `Bio.__version__` is recorded, so
  a Biopython change is visible in provenance rather than silent.

## Data fixtures

### Panel (`data/fixtures/panel.tsv`)

TSV, UTF-8, LF. Header + exactly one row per accession:

| column         | meaning                                   |
|----------------|-------------------------------------------|
| `accession`    | UniProt accession                         |
| `protein_name` | from the fetched UniProt entry (never from memory) |
| `organism`     | from the fetched UniProt entry            |
| `fasta_path`   | repo-relative path to the FASTA fixture   |
| `pdb_path`     | repo-relative path to the PDB fixture     |

Current panel: P60615, P01391, P01398, P45639.

### Manifest (`data/fixtures/manifest.json`)

Provenance record for **every** fixture file:

```json
{
  "schema_version": "1",
  "generated": "YYYY-MM-DD",
  "fixtures": [
    {
      "accession": "P60615",
      "fasta": {
        "path": "data/fixtures/fasta/P60615.fasta",
        "source_url": "https://rest.uniprot.org/uniprotkb/P60615.fasta",
        "retrieved": "YYYY-MM-DD",
        "sha256": "<64-hex of committed file bytes>"
      },
      "pdb": {
        "path": "data/fixtures/pdb/P60615.pdb",
        "pdb_id": "1ABT",
        "source_url": "https://files.rcsb.org/download/1ABT.pdb",
        "retrieved": "YYYY-MM-DD",
        "sha256": "<64-hex of committed file bytes>"
      }
    }
  ]
}
```

### Provenance policy

Silent data corruption must be structurally impossible: every number traces
to a hashed input.

- Every fixture file **must** have a manifest entry with its source URL,
  retrieval date, and SHA256 over the exact committed bytes.
  `tests/test_fixtures.py` recomputes all hashes on every `make ci` — any
  drift fails the gate.
- PDB entries are selected strictly from the UniProt entry's own PDB
  cross-references (first-listed experimental entry), never hand-picked.
- CI runs offline on committed fixtures only; retrieval happens once, at
  implementation time, and the results are committed.
- Never commit academic-tool outputs — only fixtures + manifest.
- `.gitattributes` pins `eol=lf` for `.fasta/.pdb/.tsv/.json` so checkout
  cannot change hashed bytes.

## Invariant layer (`venomtriage.invariants`)

Sequence-level data invariants, validated before any downstream stage runs.
Stdlib-only, offline, deterministic — every number traces to a hashed input.

```python
from venomtriage.invariants import (
    parse_fasta, parse_uniprot_tsv, resolve_mature,
    composition, check_composition, validate_composition_table,
)

precursor = parse_fasta("data/fixtures/fasta/P60615.fasta")   # -> str (95 aa)
mature = resolve_mature(precursor, signal_start=21)           # -> precursor[21:] (74 aa)
counts = composition(mature)                                  # -> {"I": 2, "V": 5, ...}
check_composition(counts, len(mature))                        # None, or raises
rows = [{"residue": r, "count": c} for r, c in sorted(counts.items())]
validate_composition_table(rows)                              # None, or raises
```

| function | signature | behavior |
|----------|-----------|----------|
| `parse_fasta` | `(path) -> str` | Drops the `>` header, strips whitespace, joins sequence lines. Raises `InvariantError` on missing header or empty sequence. |
| `parse_uniprot_tsv` | `(path) -> list[dict[str, str]]` | UniProt-style TSV; header row supplies dict keys (`accession`, `protein_name`, `organism`, `fasta_path`, `pdb_path`). Raises `InvariantError` on per-row field-count mismatch. |
| `resolve_mature` | `(precursor: str, signal_start: int) -> str` | Mature chain `precursor[signal_start:]`. `signal_start` is a 0-indexed split from a committed UniProt annotation — `manifest.json` `pdb_to_unp_offset` (DEC-e), never pipeline output. Raises `InvariantError` if `signal_start < 0` or `>= len(precursor)`. |
| `composition` | `(sequence: str) -> dict[str, int]` | Residue → count over the 20 standard one-letter codes; `sum(values()) == len(sequence)` by construction. Raises `InvariantError` on any non-standard residue (`X`, `U`, `B`, `Z`, `J`, lowercase, digits, whitespace). |
| `check_composition` | `(counts: dict[str, int], mature_length: int) -> None` | Sum-to-length guard: raises `InvariantError` if `sum(counts.values()) != mature_length`. |
| `validate_composition_table` | `(rows: list[dict], schema=COMPOSITION_SCHEMA) -> None` | Schema guard: raises `InvariantError` on missing required column, wrong type, or out-of-range value. |

Composition table schema:

```python
COMPOSITION_SCHEMA = {
    "columns": ["residue", "count"],
    "types":   {"residue": str, "count": int},
    "ranges":  {"residue": STANDARD_20, "count": (0, None)},  # residue ∈ 20 codes; count ≥ 0
}
```

All violations raise `venomtriage.errors.InvariantError` (a `VenomtriageError`,
deliberately **not** a `ValueError`/`AssertionError`) so downstream stages can
distinguish invariant breaches from ordinary errors. Messages name the
breached rule, e.g. `composition sum 73 != mature length 74` or
`unknown residue 'X' at index 12`.

### Disulfide & cysteine framework

Validates annotated disulfides against the mature cysteine framework before
any structure analysis runs. Stdlib-only, offline, deterministic.

```python
from venomtriage.invariants import (
    AnnotationConfidence, CysSite, Disulfide,
    cysteine_framework, intrachain, interchain, validate_disulfides,
    DISULFIDE_SCHEMA, validate_disulfide_table,
    pdb_chain_for_accession, parse_pdb_ssbonds,
)
from venomtriage.invariants.disulfides import MATURE_CHAIN

# `MATURE_CHAIN` is the "" sentinel chain id meaning "the mature chain
# under validation"; CysSite(chain, position) is 1-based within its chain.
# Accepted annotation shapes (normalized internally): Disulfide, (i, j)
# int pair, ((chain, i), (chain, j)).
report = validate_disulfides(mature, [intrachain(3, 20), interchain(14, "B", 7)])
report.confidence        # AnnotationConfidence: annotated | partial | absent
report.cys_positions     # 1-based, ascending  (= cysteine_framework(mature))
report.intrachain_bonds  # both endpoints in the mature chain
report.interchain_bonds  # flags — never an error
report.unpaired_cys      # flags — never repaired
report.other_chain_bonds # bonds wholly outside the mature chain (excluded)
```

`AnnotationConfidence` is a `StrEnum` with exactly the three light-spec
literals — members compare equal to their values
(`AnnotationConfidence.PARTIAL == "partial"`):

| value | assigned when |
|-------|---------------|
| `annotated` | every mature Cys is paired by exactly one intrachain bond |
| `partial` | an interchain bond is present and/or a mature Cys is unpaired (only with `allow_partial=True`) |
| `absent` | the annotation contains **no** bond covering the mature chain — a data-completeness flag, never an error |

`validate_disulfides(mature, annotated_disulfides, *, allow_partial=False) ->
DisulfideReport` — normative raise-vs-flag decision table (DEC-f: strict
Cys/2 by default, partial is an explicit opt-in, interchain is always a flag):

| condition | result |
|-----------|--------|
| mature-chain endpoint is not `C` | **raise** `InvariantError` |
| mature-chain endpoint ≤ 0 or > `len(mature)` | **raise** `InvariantError` |
| a mature Cys appears in two bonds | **raise** `InvariantError` (not a matching) |
| self-bond (`i == j`) | **raise** `InvariantError` |
| `2·intrachain + interchain_mature_endpoints > cys_count` (over-count) | **raise** `InvariantError`, even with `allow_partial=True` |
| no bond covers the chain (empty annotation) | flag: `confidence = absent`, `unpaired_cys = all Cys`, no raise |
| interchain bond present | flag: recorded in `interchain_bonds`, forces `confidence = partial` |
| under-count, `allow_partial=False` | **raise** `InvariantError` |
| under-count, `allow_partial=True` | flag: `unpaired_cys` enumerated, `confidence = partial` — never auto-paired, dropped or renumbered |
| every Cys paired by exactly one intrachain bond | flag: `confidence = annotated` |

`cysteine_framework(mature) -> tuple[int, ...]` returns the 1-based positions
of every `C` — the framework every rule is measured against. The mature chain
comes from `resolve_mature(parse_fasta(acc), manifest.pdb_to_unp_offset)`
(DEC-e — consumed, not re-derived).

Annotation extraction from the committed PDB fixtures reads **connectivity
records only — no `ATOM`/`HETATM` coordinates, distances, occupancies,
geometry or model iteration are ever parsed** (PDB *structure* validation is
out of scope; it happens downstream, after these invariants pass):

| function | signature | behavior |
|----------|-----------|----------|
| `pdb_chain_for_accession` | `(path, accession) -> str` | Chain of the **first** `DBREF` naming the accession under UniProt's `UNP` database (DEC-d first-listed rule — 1KBA's two rows resolve to `A`; 1ABT chain `B` is the different accession P02710 and is never selected for P60615). Raises `InvariantError` when no `DBREF` names it. |
| `parse_pdb_ssbonds` | `(path, chain=None) -> list[Disulfide]` | `SSBOND` records via whitespace-split; fields 2/5 must be `CYS` (else `InvariantError` — format breach). With `chain`: every bond with ≥ 1 endpoint in that chain, its selected-chain endpoint mapped to `MATURE_CHAIN` (PDB numbering == mature 1-based numbering — asserted at seam K), partners keeping their PDB letter so cross-chain bonds classify **interchain** downstream. Without `chain`: raw labels (inspection mode). Duplicates dropped, first occurrence preserved. |

Disulfide table schema (the rows describing annotated bonds):

```python
DISULFIDE_SCHEMA = {
    "columns": ["accession", "chain", "start", "end", "kind"],
    "types":   {"accession": str, "chain": str, "start": int, "end": int, "kind": str},
    "ranges":  {"accession": None, "chain": None,          # None = no declared bound
                "start": (1, None), "end": (1, None),       # 1-based positions
                "kind": frozenset({"intrachain", "interchain"})},
}
```

`validate_disulfide_table(rows, schema=DISULFIDE_SCHEMA) -> None` raises
`InvariantError` on a missing column, a wrong type, or an out-of-range value
— the same three-way check as `validate_composition_table`.

The authoritative annotation source is the committed UniProt
`FT DISULFID` fixture `data/fixtures/disulfides.tsv` (SHA256-pinned in
`manifest.json`, DEC-a): α-cobratoxin (P01391) annotates Cys3 ↔ Cys20
**interchain** in the homodimer (PDB 4AEA, marked "partial"), so it passes
with `confidence == "partial"`; the committed `SSBOND` records are the
offline equivalence gate (DEC-g).

### PDB chain identity & residue mapping

Establishes that a PDB chain **is** the mature chain by sequence match — never
assumed from a chain letter, a PDB ID, or a `DBREF` annotation — and bridges
resolved `ATOM` residues to 1-based mature positions, reporting the gaps.
Stdlib-only fixed-column parsing of `SEQRES`/`ATOM`/`DBREF`; no network, no
Biopython, no coordinate/geometry interpretation in this module. Structure
metrics such as SASA are provided only by optional adapters (see
[§Adapters](#adapters)).

```python
from venomtriage.invariants.parsers import parse_fasta
from venomtriage.invariants.composition import resolve_mature
from venomtriage.invariants.pdb_chains import (
    THREE_TO_ONE, ResidueMap,
    parse_pdb, verify_chain_identity, select_toxin_chain, map_residues,
)

mature = resolve_mature(parse_fasta("data/fixtures/fasta/P60615.fasta"), 21)

chains = parse_pdb("data/fixtures/pdb/P60615.pdb")   # -> {"A": "...74aa", "B": "..."}
verify_chain_identity(chains["A"], mature)           # None, or raises InvariantError
chain = select_toxin_chain("data/fixtures/pdb/P60615.pdb", mature)   # -> "A"
rmap = map_residues("data/fixtures/pdb/P60615.pdb", mature)          # -> ResidueMap
rmap.chain       # the chain letter established by sequence match
rmap.numbering   # {pdb_resSeq: mature_pos} 1-based -> 1-based, ordered by resSeq
rmap.unresolved  # mature positions with no resolved residue, ascending (reported, not repaired)
```

| function | signature | behavior |
|----------|-----------|----------|
| `parse_pdb` | `(path) -> dict[str, str]` | Fixed-column `SEQRES` read → `{chainID: sequence}` for every chain with ≥ 1 `SEQRES` line, in file order; uppercase one-letter codes concatenated across that chain's lines. A file with no `SEQRES` yields `{}` (mechanical parse — identity enforcement lives in the two functions below). Raises `InvariantError` on a non-numeric serNum/count, a count that disagrees with the names present, an unknown residue name, or non-monotonic serNum within one chain. |
| `verify_chain_identity` | `(pdb_chain_seq, mature_seq) -> None` | **DEC-h strict equality**: returns `None` iff the two strings are byte-identical (no normalization, no containment, no similarity threshold). A mismatch raises `InvariantError` naming both lengths and the first divergence index; an empty PDB chain or an empty mature chain each raise. |
| `select_toxin_chain` | `(path, mature_seq) -> str` | Scans every parsed chain for the one equal to `mature_seq` (`verify_chain_identity` reused, so one rule governs). Exactly one match → its chainID; zero → `InvariantError` ("no chain … identity not established"); two+ → `InvariantError` ("ambiguous"), except DEC-d's first-listed rule when one accession's `DBREF` names **all** colliding chains (a symmetric multimer, e.g. 1KBA A/B for P01398 — a finding, never a silent pick). Chain letters/PDB IDs/`DBREF` are never identity inputs. |
| `map_residues` | `(path, mature_seq) -> ResidueMap` | Identity first (`select_toxin_chain`), then the **DEC-i** bridge `mature_pos = resSeq − seqres_first + 1` (`seqres_first` = the matched chain's first `SEQRES` serNum, read from the file — convention-agnostic). Every mapped residue is verified against the mature chain, so a wrong shift contradicts residue identities and raises rather than passing silently. Raises `InvariantError` on an out-of-range position, an identity contradiction, a non-`(' ', 'A')` altLoc is skipped, a non-blank insertion code, a cross-model resName conflict, or an unknown residue name. Identical multi-model repeats dedupe; `HETATM`/coordinates are never parsed. A chain with `SEQRES` but no `ATOM` yields `numbering == {}` and **every position unresolved — reported, not raised** (DEC-f flags-never-repair). |

`ResidueMap` is a `NamedTuple` with fields `chain: str`, `numbering: dict`,
`unresolved: tuple`. `THREE_TO_ONE` is the 20-entry canonical three-letter →
one-letter table (same as `tests/test_fixtures.py`); anything else (`MSE`,
`UNK`, …) is unknown and breaches the invariant.

Fixed-column field map (1-based PDB columns, wwPDB File Format v3.3, verified
against the committed fixture bytes):

| Record | Field | Columns | Slice (0-based) |
|--------|-------|---------|-----------------|
| `SEQRES` | serNum | 8–10 | `line[7:10]` |
| `SEQRES` | chainID | 12 | `line[11]` |
| `SEQRES` | numberOfResidues | 14–17 | `line[13:17]` |
| `SEQRES` | residue names | 20–78 | `line[19:78]`, thirteen 3-char names 4 apart |
| `ATOM` | altLoc | 17 | `line[16]` |
| `ATOM` | resName | 18–20 | `line[17:20]` |
| `ATOM` | chainID | 22 | `line[21]` |
| `ATOM` | resSeq | 23–26 | `line[22:26]` |
| `ATOM` | iCode | 27 | `line[26]` |
| `DBREF` | chainID | 13 | `line[12]` |
| `DBREF` | database | 27–32 | `line[26:32]` |
| `DBREF` | dbAccession | 34–41 | `line[33:41]` |

Two rulings shape the semantics (root `decisions.md`): **DEC-h** — chain
identity is strict `SEQRES == mature` equality established by scan, never by
letter/ID; **DEC-i** — the numbering bridge is `SEQRES`-anchored and confirmed
per residue, never assumed from `DBREF`/`pdb_to_unp_offset` arithmetic.

Permanent regression fixtures live outside the panel glob at
`data/fixtures/structures/` (DEC-j) and are recorded in the manifest
`structures` array: **1YI7** (*Clostridium acetobutylicum* β-D-xylosidase,
UniProt Q97DM1, carries `MSE`) is the wrong-PDB negative that must never pass
for the α-bungarotoxin mature chain; **2QC1** is the AChR complex whose
toxin chain `A` is in fact the **P60616** isoform (single `A31V` vs P60615), so
selection resolves to `A` against `P60616.fasta` and the P60615 pairing raises
— proving identity is never assumed from an entry title (DEC-k).

### Mutation suite

`tests/test_mutation_suite.py` corrupts one committed fixture per
invariant — nine mutations, each asserting the specific `InvariantError`
its guard raises. Every test copies fixture bytes into pytest's `tmp_path`
and mutates **only the copy**; committed fixtures are never modified (DEC-a,
proved by `tests/test_fixtures.py` staying green). A negative control runs
the same helper path on the unmutated pair, so the suite fails on corruption,
not on a broken harness.

| mutation | single corruption | guard | expected error (substring) |
|----------|-------------------|-------|----------------------------|
| chain arithmetic | P60615 FASTA −1 residue | `verify_chain_identity` | `chain identity mismatch: pdb len 74 vs mature len 73` |
| composition | P45639 position 1 → `X` | `composition` | `unknown residue 'X' at index 0` |
| disulfide | P45639 mature Cys19 → `S` | `validate_disulfides` | `disulfide position 19 is 'S', not Cys` |
| structure identity | wrong PDB (`1YI7.pdb`) | `select_toxin_chain` | `SEQRES record names unknown residue 'MSE'` |
| coordinate mapping | appended ATOM resSeq 37 | `map_residues` | `lies outside the mature chain: position 37 is not in 1..36` |
| table schema | `count` key dropped, row 0 | `validate_composition_table` | `composition table row 0 missing required column 'count'` |
| totals reconcile | one count +1 | `check_composition` | `composition sum 37 != mature length 36` |
| SASA table range | SASA row position 0 | `validate_sasa_table` | `SASA table row 0 column 'position' value 0 outside range (1, None)` |
| SASA table finite | SASA row `sasa` → NaN | `validate_sasa_table` | `SASA table row 0 column 'sasa' value nan is not finite` |

The nine expected substrings are pairwise distinct (register test in the
same file), satisfying "each mutation must trigger a specific, distinct
error message".

## Adapters

`compute_sasa()` is implemented behind the optional `[structure]` extra
(`biopython>=1.81`, Biopython's native Shrake–Rupley `Bio.PDB.SASA`). Without
the extra it raises `ModuleNotFoundError` naming `pip install venomtriage[structure]`.
`predict_mhci()` remains a stub that raises `ModuleNotFoundError`, and the
`[mhci]` extra is still undefined (MHCflurry arrives in a later phase).
`backend_provenance()` returns the `{name, version, algorithm, probe_radius,
n_points}` record shown in [§SASA](#sasa) (issue-25), reading `Bio.__version__`
at call time and raising the same install hint when the extra is absent.
`SASA_SCHEMA` and `validate_sasa_table` gate the SASA rows before any write.
SASA values are rendered in reports only when `[structure]` is installed.

## Full source layout

```
src/venomtriage/
  cli.py                  # console entry point (venomtriage = venomtriage.cli:main)
                          # argparse: validate / run / fetch / --version
  pipeline.py             # validate_panel: panel-wide orchestration -> ValidationResult
  report.py               # build_report/write_report: deterministic artifacts
  errors.py               # VenomtriageError / InvariantError
  invariants/
    parsers.py            # parse_fasta, parse_uniprot_tsv
    composition.py        # resolve_mature, composition, check_composition,
                          # COMPOSITION_SCHEMA, validate_composition_table
    disulfides.py         # AnnotationConfidence, CysSite/Disulfide,
                          # cysteine_framework, validate_disulfides,
                          # DISULFIDE_SCHEMA, validate_disulfide_table
    pdb_records.py        # pdb_chain_for_accession, parse_pdb_ssbonds
                          # (SSBOND/DBREF connectivity records only)
    pdb_chains.py         # parse_pdb, verify_chain_identity, select_toxin_chain,
                          # map_residues (SEQRES/ATOM/DBREF fixed-column reader)
  adapters/
    sasa.py               # compute_sasa  -> implemented behind [structure]; lazy Bio import;
                          # backend_provenance, SASA_SCHEMA, validate_sasa_table (issue-25)
    mhci.py               # predict_mhci  -> raises ModuleNotFoundError (install hint)
data/fixtures/
  panel.tsv               # analysis panel: one row per accession
  fasta/{ACC}.fasta       # canonical UniProt FASTA (ACC = UniProt accession)
  pdb/{ACC}.pdb           # RCSB legacy PDB, chosen via UniProt PDB cross-ref
  disulfides.tsv          # UniProt FT DISULFID annotation
  manifest.json           # provenance for every fixture file
  structures/             # permanent regression structures (1YI7, 2QC1, P60616)
tests/
  test_smoke.py           # CLI process + import API
  test_fixtures.py        # committed data contract + SHA256 recomputation
  test_adapters.py        # adapter contract: SASA behind [structure] (missing + installed paths), SASA schema/provenance, mhci stub
  test_invariants_parsers.py
  test_invariants_composition.py
  test_invariants_panel.py
  test_invariants_disulfides.py
  test_invariants_pdb_records.py
  test_invariants_disulfide_panel.py
  test_invariants_pdb_chains.py
  test_invariants_structure_panel.py
  test_pipeline.py        # validate_panel contract
  test_cli_validate.py    # `venomtriage validate`
  test_cli_run.py         # `venomtriage run`
  test_cli_fetch.py       # `venomtriage fetch` + no-network regression pin
  test_mutation_suite.py  # fixture-mutation suite
  test_report.py          # report Python API (missing-mode SASA contract, six artifacts)
  test_report_cli.py      # CLI run artifacts + byte-identical rerun
  test_report_sasa.py     # installed-path SASA report seams (skips without [structure])
docs/
  limits.md               # what the tool is NOT
  reference.md            # this file
```
