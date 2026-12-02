# venomtriage

Pre-synthesis sanity and developability triage for public venom peptide sequences.

Python ≥ 3.11 · MIT licence · core is **stdlib-only** (network backends live behind
optional adapters and are Phase 2+).

## Quickstart

```bash
pip install -e .          # editable install (src-layout, setuptools.build_meta)
venomtriage --version     # -> venomtriage 0.1.0
make ci                   # the single required gate: pytest + compileall lint
```

`make ci` runs offline against committed fixtures only — no network, no extra tools.
Tests import the package without installing it via pytest's
`pythonpath = ["src"]` (`pyproject.toml`).

## Layout

```
src/venomtriage/
  cli.py                  # console entry point (venomtriage = venomtriage.cli:main)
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
  adapters/
    sasa.py               # compute_sasa  -> raises ModuleNotFoundError (install hint)
    mhci.py               # predict_mhci  -> raises ModuleNotFoundError (install hint)
data/fixtures/
  panel.tsv               # analysis panel: one row per accession
  fasta/{ACC}.fasta       # canonical UniProt FASTA (ACC = UniProt accession)
  pdb/{ACC}.pdb           # RCSB legacy PDB, chosen via UniProt PDB cross-ref
  disulfides.tsv          # UniProt FT DISULFID annotation (issue-3 AC-6 source)
  manifest.json           # provenance for every fixture file
tests/
  test_smoke.py           # seams A/B: CLI process + import API
  test_fixtures.py        # seam D: committed data contract
  test_adapters.py        # seam C: adapter stub contract
  test_invariants_parsers.py     # seams A/B: FASTA + TSV parsing
  test_invariants_composition.py # seams C/D/E: mature split, composition, schema
  test_invariants_panel.py       # seam F: panel-wide pipeline
  test_invariants_disulfides.py  # seams H/I/L: bond model, engine, table schema
  test_invariants_pdb_records.py # seam J: SSBOND/DBREF extraction
  test_invariants_disulfide_panel.py # seams K/M: panel invariants + AC-6 + gate
```

## Panel (`data/fixtures/panel.tsv`)

TSV, UTF-8, LF. Header + exactly one row per accession:

| column         | meaning                                   |
|----------------|-------------------------------------------|
| `accession`    | UniProt accession                         |
| `protein_name` | from the fetched UniProt entry (never from memory) |
| `organism`     | from the fetched UniProt entry            |
| `fasta_path`   | repo-relative path to the FASTA fixture   |
| `pdb_path`     | repo-relative path to the PDB fixture     |

Current panel: P60615, P01391, P01398, P45639.

## Manifest (`data/fixtures/manifest.json`)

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

## Provenance policy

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

### Disulfide & cysteine framework (issue-3)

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
report.interchain_bonds  # AC-3 flags — never an error
report.unpaired_cys      # AC-4 flags — never repaired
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

The AC-6 authoritative annotation source is the committed UniProt
`FT DISULFID` fixture `data/fixtures/disulfides.tsv` (SHA256-pinned in
`manifest.json`, DEC-a): α-cobratoxin (P01391) annotates Cys3 ↔ Cys20
**interchain** in the homodimer (PDB 4AEA, marked "partial"), so it passes
with `confidence == "partial"`; the committed `SSBOND` records are the
offline equivalence gate (DEC-g).

## Adapters

`compute_sasa()` and `predict_mhci()` are stubs that raise
`ModuleNotFoundError` with an install hint (`pip install …`). Real backends
(FreeSASA/Biopython, MHCflurry) arrive in Phase 2+; the hinted extras
`[structure]`/`[mhci]` are forward-looking and not yet defined.

## Licence

MIT — see [LICENSE](LICENSE).
