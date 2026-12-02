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
  adapters/
    sasa.py               # compute_sasa  -> raises ModuleNotFoundError (install hint)
    mhci.py               # predict_mhci  -> raises ModuleNotFoundError (install hint)
data/fixtures/
  panel.tsv               # analysis panel: one row per accession
  fasta/{ACC}.fasta       # canonical UniProt FASTA (ACC = UniProt accession)
  pdb/{ACC}.pdb           # RCSB legacy PDB, chosen via UniProt PDB cross-ref
  manifest.json           # provenance for every fixture file
tests/
  test_smoke.py           # seams A/B: CLI process + import API
  test_fixtures.py        # seam D: committed data contract
  test_adapters.py        # seam C: adapter stub contract
  test_invariants_parsers.py     # seams A/B: FASTA + TSV parsing
  test_invariants_composition.py # seams C/D/E: mature split, composition, schema
  test_invariants_panel.py       # seam F: panel-wide pipeline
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
counts = composition(mature)                                  # -> {"I": 7, "V": 12, ...}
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

## Adapters

`compute_sasa()` and `predict_mhci()` are stubs that raise
`ModuleNotFoundError` with an install hint (`pip install …`). Real backends
(FreeSASA/Biopython, MHCflurry) arrive in Phase 2+; the hinted extras
`[structure]`/`[mhci]` are forward-looking and not yet defined.

## Licence

MIT — see [LICENSE](LICENSE).
