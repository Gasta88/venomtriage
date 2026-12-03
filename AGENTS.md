# AGENTS.md

Instructions for AI coding agents working in this repository.

## What this project is

`venomtriage` validates committed venom-peptide fixtures (UniProt FASTA,
RCSB PDB, panel/manifest TSV/JSON) and writes a deterministic report.
It is a data-invariant checker, **not** a predictor or validated model.

- Python ≥ 3.11, `src/` layout, packaging via `setuptools.build_meta`.
- Core is **stdlib-only**. Network backends belong behind optional
  adapters (`src/venomtriage/adapters/`) and are out of scope for now.
- Every command runs **offline**. `validate`/`run` read committed files
  only; `fetch` is a print-only stub.

## Golden rules

1. **Never modify committed fixtures.** They are SHA256-pinned in
   `data/fixtures/manifest.json` and re-hashed by
   `tests/test_fixtures.py` on every `make ci`. Tests that need to corrupt
   data copy bytes into pytest's `tmp_path` and mutate the copy only.
2. **Keep the core stdlib-only.** No new runtime dependencies. In
   particular, `cli.py` and `pipeline.py` must not import network modules
   (`urllib`/`socket`/`http`/`requests`); a regression test pins this.
3. **Output must be deterministic.** No timestamps, no `--out` path inside
   artifact content, JSON keys sorted, CSVs LF-only, stable iteration
   order. `make determinism` diffs two runs byte-for-byte.
4. **Fail loudly via `InvariantError`.** Invariant breaches raise
   `venomtriage.errors.InvariantError` (a `VenomtriageError`), never a
   bare `ValueError`/`AssertionError`. Validation collects all errors in
   one pass instead of failing fast.
5. **Write nothing on failure.** `run` must not create the output dir or
   any artifact when validation fails.
6. **Read `decisions.md` before making design calls.** It holds the dated
   cross-issue rulings (DEC-a … DEC-l). If you change a ruling, add a new
   dated entry rather than editing history silently.

## Setup and verification

An editable install is optional for tests (pytest sets
`pythonpath = ["src"]`), but useful for the console script:

```bash
pip install -e .
venomtriage --version
```

The required gate before you finish any change:

```bash
make ci          # pytest + compileall + determinism diff
```

Individual targets: `make test`, `make lint`, `make determinism`.
`make ci` is the same command CI runs (`.github/workflows/ci.yml`) on
`main` and `ai/integration`.

## Code map

| path | responsibility |
|------|----------------|
| `src/venomtriage/cli.py` | argparse surface, exit codes, stdout contracts |
| `src/venomtriage/pipeline.py` | `validate_panel` — panel-wide orchestration |
| `src/venomtriage/report.py` | deterministic report build/write, reconciliation gate |
| `src/venomtriage/errors.py` | `VenomtriageError`, `InvariantError` |
| `src/venomtriage/invariants/parsers.py` | FASTA + UniProt TSV parsing |
| `src/venomtriage/invariants/composition.py` | mature-chain split, composition, schema |
| `src/venomtriage/invariants/disulfides.py` | cysteine framework, disulfide validation |
| `src/venomtriage/invariants/pdb_records.py` | SSBOND/DBREF connectivity extraction |
| `src/venomtriage/invariants/pdb_chains.py` | SEQRES/ATOM/DBREF chain identity + residue mapping |
| `src/venomtriage/adapters/` | install-hint stubs (`sasa`, `mhci`) |

Detailed contracts (schemas, fixed-column map, decision tables) are in
`docs/reference.md`. User-facing scope/non-claims are in `docs/limits.md`.

## Testing conventions

- Tests are grouped by seam (CLI process, import API, fixtures, adapters,
  invariants, pipeline, report). Keep new tests in the matching file.
- `tests/test_mutation_suite.py` is the negative-path suite: each case
  makes one targeted corruption and asserts a specific error substring.
  Add a case when you add a guard; keep the substrings pairwise distinct.
- Never weaken or delete a test to make a change pass. If a contract
  genuinely changes, record the decision in `decisions.md` and update the
  test and docs together.
- Fixtures are the oracle. Prefer committed literals over re-deriving
  expected values from the code under test.

## Working with specs

`specs/` is **local-only working state** from the spec-driven workflow
(light specs, generated specs, findings, progress, external docs). It is
git-ignored and not part of the repository history. Durable decisions
live in `decisions.md`; durable API contracts live in `docs/reference.md`.
Do not add `specs/` files to git.

## Git conventions

- Commit messages follow the existing `type(scope): summary` style
  (e.g. `fix(report): …`, `docs(progress): …`, `chore(ci): …`).
- Do not commit unless explicitly asked.
- Do not force-push, amend published commits, or rewrite history unless
  explicitly asked.
- CI runs on `main` and `ai/integration`; keep both green.
- Never commit secrets, generated outputs, or scratch directories
  (`.ci-out-*`, build artifacts — already in `.gitignore`).
