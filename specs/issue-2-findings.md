# Findings: issue-2

> Raw data, captured before analysis. Section 1 is the complete verbatim content of
> `specs/2.md` (light spec materialized from GitHub issue #2). Section 2 is a raw
> repo-baseline snapshot captured by read-only inspection on 2026-12-02, scoped to what
> issue-2 touches (fixtures, existing package layout, conventions, governing decisions).
> No interpretation here.

---

## 1. Light spec — verbatim (`specs/2.md`, 47 lines)

# 2

<!-- Source: GitHub Issue #2 — https://github.com/Gasta88/venomtriage/issues/2 -->

## Title

Invariants: composition & physchem

## Body

## User story
As a protein engineer, I want composition and physchem invariants validated before downstream analysis, so that incorrect sequences are caught immediately.

## Goal
Parse FASTA and UniProt TSV inputs, resolve precursor to mature chain (signal peptide split), compute amino-acid composition, validate counts sum to mature length with no unknown residues, and raise specific `InvariantError` on any violation.

## Constraints
- Stdlib only; no network calls
- Mature resolution uses UniProt annotations, not pipeline output
- Table schemas enforced: required columns, types, declared value ranges

## Out of scope
- Disulfide validation (separate slice)
- PDB/structure validation (separate slice)
- Report generation (separate slice)

## Blocked by
- #1 — Bootstrap: package, fixtures, provenance, CI

## Acceptance criteria
- [ ] `parse_fasta()` returns sequence from committed fixtures
- [ ] `resolve_mature(precursor, signal_start)` returns correct mature chain for all four toxins
- [ ] `composition(sequence)` returns amino-acid counts that sum to mature length
- [ ] `InvariantError` raised if counts don't sum to mature length
- [ ] `InvariantError` raised if unknown residues present
- [ ] Table schema validation passes on composition output
- [ ] All four panel fixtures pass composition invariants

## Foundry fit
- Fit: yes
- Why: Pure logic, deterministic, mutation-testable, no external dependencies
- Verification: `make ci` passes

## Context
The invariant layer is the differentiator — every intermediate table is validated before the next stage runs. Composition invariants ensure amino-acid counts sum to mature length with no unknown residues. This slice covers the sequence-level checks that don't depend on structure data. Out of scope: disulfides, PDB, report generation.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e6c7a9 (as of 2026-11-29)

---

## 2. Raw repo-baseline snapshot (captured 2026-12-02, pre-analysis)

### 2.1 VCS / environment facts

- Workspace root: `/home/agent/workspace`. `.git` is a 90-byte pointer file (Code Foundry
  worktree), not a directory — `cat .git/HEAD` is not possible. Base branch `ai/integration`
  (per task brief; corroborated by `.github/workflows/ci.yml` lines 5–7 trigger list).
- Bash sandbox allow-list (from a denied-call message): `ls *`, `cat *`, `find *`, `rg *`,
  `grep *`; all other shell commands (incl. `git`, `python`, `pytest`, `pip`) are **denied**.
  Read-only inspection tools (`glob`, `read`, `grep`) are used for everything else.
- Issue-1 is **already implemented** in this baseline: `pyproject.toml` carries the DEC-c
  fixes (`build-backend = "setuptools.build_meta"`, `license = {text = "MIT"}`,
  `[tool.pytest.ini_options] pythonpath=["src"] testpaths=["tests"]`); `Makefile` lint is
  `compileall -q src tests` (DEC-b); ci.yml has the `pip install -e .` + `venomtriage --version`
  steps (DEC-c); `data/fixtures/` is populated (panel.tsv, 4 FASTA, 4 PDB, manifest.json);
  `tests/test_fixtures.py` + `tests/test_adapters.py` + `tests/test_smoke.py` exist.

### 2.2 File inventory relevant to issue-2 (`glob src/**/*`, `tests/**/*`, `data/**/*`)

```
src/venomtriage/__init__.py
src/venomtriage/cli.py
src/venomtriage/adapters/__init__.py
src/venomtriage/adapters/mhci.py
src/venomtriage/adapters/sasa.py
tests/test_adapters.py
tests/test_fixtures.py
tests/test_smoke.py
data/fixtures/panel.tsv
data/fixtures/manifest.json
data/fixtures/fasta/P60615.fasta
data/fixtures/fasta/P01391.fasta
data/fixtures/fasta/P01398.fasta
data/fixtures/fasta/P45639.fasta
data/fixtures/pdb/P60615.pdb
data/fixtures/pdb/P01391.pdb
data/fixtures/pdb/P01398.pdb
data/fixtures/pdb/P45639.pdb
pyproject.toml
Makefile
.github/workflows/ci.yml
decisions.md
specs/1.md  specs/2.md
specs/issue-1-{findings,progress,spec,extdocs}.md
```

### 2.3 Search results (raw)

- `grep -n "InvariantError|composition|resolve_mature|parse_fasta|invariant|mature|signal"`
  over `src/**/*.py` → **No files found** (0 matches). No invariant layer exists yet.
- `grep` over `tests/**` for `mature|offset|pdb_to_unp` → `tests/test_fixtures.py`
  `test_pdb_seqres_matches_fasta_at_offset` computes `fasta_seq[offset:]` against
  `entry["pdb"]["pdb_to_unp_offset"]` (lines 196–226). This is the existing committed
  treatment of the mature-chain boundary.

### 2.4 Committed FASTA sequences (verbatim, `data/fixtures/fasta/*.fasta`)

#### P60615.fasta (Alpha-bungarotoxin) — 2 sequence lines
```
>sp|P60615|3L21A_BUNMU Alpha-bungarotoxin OS=Bungarus multicinctus OX=8616 PE=1 SV=1
MKTLLLTLVVVTIVCLDLGYTIVCHTTATSPISAVTCPPGENLCYRKMWCDAFCSSRGKV
VELGCAATCPSKKPYEEVTCCSTDKCNPHPKQRPG
```
Raw measurement: header line + 60 + 35 = sequence length 95 characters.

#### P01391.fasta (Alpha-cobratoxin) — 2 sequence lines
```
>sp|P01391|3L21_NAJKA Alpha-cobratoxin OS=Naja kaouthia OX=8649 PE=1 SV=1
IRCFITPDITSKDCPNGHVCYTKTWCDAFCSIRGKRVDLGCAATCPTVKTGVDIQCCSTD
NCNPFPTRKRP
```
Raw measurement: 60 + 11 = sequence length 71 characters.

#### P01398.fasta (Kappa-bungarotoxin) — 2 sequence lines
```
>sp|P01398|3LKB_BUNMU Kappa-bungarotoxin OS=Bungarus multicinctus OX=8616 PE=1 SV=2
MKTLLLTLVVVTIVCLDLGYTRTCLISPSSTPQTCPNGQDICFLKAQCDKFCSIRGPVIE
QGCVATCPQFRSNYRSLLCCTTDNCNH
```
Raw measurement: 60 + 27 = sequence length 87 characters.

#### P45639.fasta (Chlorotoxin) — 1 sequence line
```
>sp|P45639|CTXL_LEIQU Chlorotoxin OS=Leiurus quinquestriatus quinquestriatus OX=6885 PE=1 SV=1
MCMPCFTTDHQMARKCDDCCGGKGRGKCYGPQCLCR
```
Raw measurement: 36 characters.

> Observation (measurement, not interpretation): all four sequences use only the 20 standard
> one-letter amino-acid codes; no `X`, `U`, `B`, `Z`, digits, or whitespace appear inside the
> sequence lines.

### 2.5 Committed `data/fixtures/panel.tsv` (verbatim, 5 lines incl. header)

```
accession	protein_name	organism	fasta_path	pdb_path
P60615	Alpha-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P60615.fasta	data/fixtures/pdb/P60615.pdb
P01391	Alpha-cobratoxin	Naja kaouthia	data/fixtures/fasta/P01391.fasta	data/fixtures/pdb/P01391.pdb
P01398	Kappa-bungarotoxin	Bungarus multicinctus	data/fixtures/fasta/P01398.fasta	data/fixtures/pdb/P01398.pdb
P45639	Chlorotoxin	Leiurus quinquestriatus quinquestriatus	data/fixtures/fasta/P45639.fasta	data/fixtures/pdb/P45639.pdb
```
Header columns (tab-separated): `accession`, `protein_name`, `organism`, `fasta_path`, `pdb_path` (DEC-a).

### 2.6 Committed `data/fixtures/manifest.json` — mature-boundary-relevant fields (verbatim)

Per-accession `pdb.pdb_to_unp_offset` (the only committed field that encodes a sequence offset):

| accession | pdb_id | pdb_to_unp_offset |
|-----------|--------|-------------------|
| P60615    | 1ABT   | 21                |
| P01391    | 1CTX   | 0                 |
| P01398    | 1KBA   | 21                |
| P45639    | 1CHL   | 0                 |

Manifest also carries, per accession, `fasta.{path, source_url, retrieved, sha256}` and
`pdb.{path, pdb_id, pdb_to_unp_offset, source_url, retrieved, sha256}`, plus top-level
`schema_version: "1"`, `generated: "2026-12-01"`. (Full file: 74 lines.)

Arithmetic on committed bytes (measurement, not biology):
`sequence_length − pdb_to_unp_offset` =
P60615 95−21=**74**; P01391 71−0=**71**; P01398 87−21=**66**; P45639 36−0=**36**.

### 2.7 Existing conventions — verbatim excerpts

#### `src/venomtriage/__init__.py` (3 lines)
```python
"""venomtriage — Pre-synthesis developability triage for venom peptides."""

__version__ = "0.1.0"
```

#### `src/venomtriage/adapters/sasa.py` (8 lines) — stub style precedent
```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def compute_sasa(*args, **kwargs):
    raise ModuleNotFoundError(
        "FreeSASA/Biopython not installed. "
        "Install with: pip install venomtriage[structure]"
    )
```

#### `tests/test_fixtures.py` — path + offset conventions (lines 18–21, 196–226)
```python
REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PANEL = FIXTURES / "panel.tsv"
MANIFEST = FIXTURES / "manifest.json"
...
def test_pdb_seqres_matches_fasta_at_offset(acc):
    ...
    fasta_seq = "".join(
        ln.strip() for ln in fasta_text.splitlines() if ln and not ln.startswith(">")
    )
    ...
    entry = next(e for e in _manifest()["fixtures"] if e["accession"] == acc)
    offset = entry["pdb"]["pdb_to_unp_offset"]
    assert seqres_seq == fasta_seq[offset:], (
        f"SEQRES for {acc} chain {chain} != FASTA[{offset}:]"
    )
```
FASTA-parsing idiom already in the repo: drop the `>` header line, strip each line, concatenate.

#### `tests/test_adapters.py` — `pytest.raises(match=...)` idiom (lines 15–22)
```python
def test_sasa_stub_raises_modulenotfound():
    with pytest.raises(ModuleNotFoundError, match="pip install"):
        compute_sasa("data/fixtures/pdb/P60615.pdb")
```

#### `Makefile` (9 lines) — gate
```make
.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m compileall -q src tests
```

#### `pyproject.toml` (20 lines) — pytest config (DEC-c)
```toml
[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]
```

### 2.8 Governing decisions — verbatim `decisions.md` headers (all dated 2026-12-01, `Issue: 1`)

- `## 2026-12-01 — Fixture layout, panel.tsv schema, and manifest location` — Scope:
  `data/fixtures/**`, `tests/test_fixtures.py`, **all later issues that consume the panel or add fixtures**.
- `## 2026-12-01 — CI lint gate stays stdlib-only (compileall), no ruff/flake8` — Scope: `Makefile`, `.github/workflows/ci.yml`.
- `## 2026-12-01 — Packaging: canonical setuptools.build_meta backend, pytest pythonpath=["src"], editable install in CI` — Scope: `pyproject.toml`, `.github/workflows/ci.yml`, **every later test-adding issue**.
- `## 2026-12-01 — PDB fixture selection strictly via UniProt cross-refs` — Scope: `data/fixtures/**` retrieval procedure, future fetch-command issue.

(Full text of each entry is in root `decisions.md`; quoted here only by title + Scope so the
constraint surface for issue-2 is visible without re-deriving.)

### 2.9 Raw observation on light-spec internal consistency

- Light-spec **Title** = "Invariants: composition & physchem". **Goal** and **Acceptance
  criteria** enumerate only composition-level operations (parse, resolve_mature, composition,
  sum-to-length, unknown-residue, table schema, four fixtures). The string "physchem" appears
  in the Title and User story only; no physchem acceptance criterion is listed. Recorded as a
  raw observation; not resolved here.
