# venomtriage

Pre-synthesis sanity and developability triage for public venom peptide
sequences. It checks committed UniProt FASTA and RCSB PDB fixtures for
three kinds of data invariant — amino-acid composition, disulfide
frameworks, and PDB chain identity — then writes a deterministic report
with full input provenance.

**It is not a predictor, not a validated model, and makes no clinical
claims.** See [docs/limits.md](docs/limits.md).

Python ≥ 3.11 · MIT licence · the core is **stdlib-only** (network
backends live behind optional adapters and are Phase 2+).

## Install

```bash
pip install -e .
venomtriage --version
# venomtriage 0.1.0
```

The package uses a `src/` layout; tests run straight from the checkout
because pytest is configured with `pythonpath = ["src"]`.

## Quickstart

Everything runs offline against committed fixtures — no network, no extra
tools.

```bash
# Run the three invariant families over the demo panel.
venomtriage validate --panel data/fixtures/panel.tsv
# validate: PASS — 4 accessions × 3 families (composition, disulfides, pdb-chains)

# Validate, then write the report.
venomtriage run --offline --panel data/fixtures/panel.tsv --out out/
# validate: PASS — 4 accessions × 3 families (composition, disulfides, pdb-chains)
# run: wrote report — out/report.md, out/report.json, out/tables/*.csv
```

The run produces:

```text
out/
├── report.md          # human-readable summary + provenance
├── report.json        # full machine-readable payload
└── tables/
    ├── composition.csv
    ├── disulfides.csv
    ├── chains.csv
    ├── adapters.csv
    └── sasa.csv        # only when the [structure] extra is installed
```

Six artifacts are always written. With `pip install venomtriage[structure]`
the run also writes `tables/sasa.csv` and a `## SASA` section in `report.md`
and a `sasa` object in `report.json`, carrying the Biopython version,
the Shrake–Rupley parameters, and each PDB input's SHA256. Without the extra,
`sasa` is reported as `missing` with the install hint.

If any check fails, `run` exits 1 and writes nothing. Validation notes
(for example, unresolved PDB positions) are printed as `NOTE` lines and
never fail the run.

## Commands

| command | what it does |
|---------|--------------|
| `venomtriage validate --panel PATH` | Run composition, disulfide, and PDB-chain checks over every panel row. Collects all errors in one pass. |
| `venomtriage run --offline --panel PATH --out DIR` | Validate, then write the report artifacts under `DIR`: six artifacts, plus `tables/sasa.csv` when `[structure]` is installed. `--offline` is accepted; `run` never touches the network. |
| `venomtriage fetch --panel PATH` | Stub. Prints a message and does no network I/O (real fetch lands in Phase 2+). |
| `venomtriage --version` | Print the version. |

Exit codes: `0` all checks passed · `1` invariant errors, empty/missing
panel, or no subcommand · `2` argparse usage error.

## Test

`make ci` is the single required gate: it runs pytest, a `compileall`
lint, and a determinism check that runs the CLI twice into different
directories and diffs the output.

```bash
make test          # pytest
make lint          # python -m compileall -q src tests
make determinism   # two runs must be byte-identical
make ci            # all of the above
```

## Project layout

```text
src/venomtriage/     # CLI, pipeline, report builder, invariants, adapter stubs
tests/               # unit, integration, CLI, and fixture-mutation tests
data/fixtures/       # committed FASTA/PDB/TSV fixtures + SHA256 manifest
docs/                # limits + detailed reference
decisions.md         # architectural rulings (read before changing design)
AGENTS.md            # notes for AI coding agents
```

## Fixtures and provenance

Every fixture under `data/fixtures/` has a manifest entry in
`data/fixtures/manifest.json` with its source URL, retrieval date, and
SHA256 over the exact committed bytes. `tests/test_fixtures.py` recomputes
those hashes on every `make ci`, so any drift fails the build. Committed
fixtures are read-only; mutation tests corrupt temporary copies only.

## Learn more

- [docs/reference.md](docs/reference.md) — CLI contract, report format,
  panel/manifest schemas, and the full invariant-layer API.
- [docs/limits.md](docs/limits.md) — what the tool is not.
- [decisions.md](decisions.md) — dated architectural rulings.
- [AGENTS.md](AGENTS.md) — how AI agents should develop in this repo.

## Licence

MIT — see [LICENSE](LICENSE).
