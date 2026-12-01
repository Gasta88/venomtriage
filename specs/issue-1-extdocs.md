# External Docs: issue-1
Generated: 2026-12-01

## setuptools (docs built against v84.2.1)
Source: https://setuptools.pypa.io/en/latest/userguide/quickstart.html (license: .../userguide/license_migration.html)

- Canonical build-system block:
  `[build-system] requires = ["setuptools"]` + `build-backend = "setuptools.build_meta"`.
  This is the normalization target for C-1 (the existing `setuptools.backends._legacy:_Backend` string is non-canonical).
- Editable install: `pip install --editable .` (PEP 660). No `setup.py` required on pip >= 21.1; `-e .` exercises the package boundary (AC-1).
- Package discovery: since setuptools 61, src-layout is auto-detected. Explicit form:
  `[tool.setuptools.packages.find] where = ["src"]`.
- Console scripts: `[project.scripts] venomtriage = "venomtriage.cli:main"` creates the `venomtriage` executable on install (AC-2).
- Do NOT list `wheel` in `[build-system].requires`; the backend no longer needs it.
- License (v77+): `project.license` accepts an SPDX expression string. The TOML-table forms
  `license = {text = "MIT"}` / `{file = "LICENSE"}` are DEPRECATED (emit `SetuptoolsDeprecationWarning`) and slated for removal.
  - Recommended modern form: `license = "MIT"` + `license-files = ["LICENSE"]` (requires setuptools >= 77).
  - `License :: OSI Approved :: MIT License` classifiers are also deprecated in favor of the SPDX `license` field.
  - SPEC NOTE: S1 specifies `license = {text = "MIT"}` + classifier; that still works but warns. If the build pin is raised to >= 77, prefer the SPDX form; otherwise keep `>=68` and accept the warning. (A decision is already recorded as DEC-c; do not re-derive.)
- Editable/build runs create `build/`, `dist/`, `*.egg-info` — keep them out of git.

## pytest (9.x; API docs example shows 9.0.2)
Source: https://docs.pytest.org/en/stable/reference/reference.html (config: .../reference/customize.html)

- Version probe: `import pytest; pytest.__version__` → e.g. `"9.0.2"`.
- pyproject config: `[tool.pytest.ini_options]` (INI-style, supported since pytest 6.0). pytest 9.0 adds native `[tool.pytest]`
  (TOML types, higher precedence); `[tool.pytest.ini_options]` remains valid and is the safer choice for pytest < 9.
- Relevant ini options for C-2: `testpaths = ["tests"]` and `pythonpath = ["src"]`
  (`pythonpath` injects extra `sys.path` entries — the offline, install-free import fix). Also `addopts`, `minversion`.
- Exception contract tests: `with pytest.raises(ModuleNotFoundError, match="pip install"): ...`
  `match` applies `re.search` to `str(exc)`; use `re.escape` for literal special chars.
- `pytest.importorskip` defaults to `exc_type=ModuleNotFoundError` (9.1).
- Exit codes: `0` = all passed; `5` = no tests collected (a gate can falsely "pass" if collection breaks — assert test count).
- Config file discovery: `pytest.toml` > `pytest.ini` > `pyproject.toml` > `tox.ini` > `setup.cfg`; first match wins, no merging.

## UniProt REST API — UNRESOLVED (official help site is JS-only; rest.uniprot.org root returned 403 from sandbox)
Source attempted: https://www.uniprot.org/help/api and https://www.uniprot.org/help/api_queries (both JS fallback)
Fallback used: https://github.com/ebi-uniprot/uniprot-rest-api (official EBI repo README)

- Fallback README confirms UniProt exposes REST APIs for UniProtKB, UniParc, UniRef, ID mapping, proteomes,
  support data, async downloads, UniSave; the model/parser layer supports JSON, XML, FASTA, and TSV.
- FASTA serialization requires sufficient entry data: audit/sequence version, organism scientific name + taxon ID, and sequence.
- SPEC endpoints (`https://rest.uniprot.org/uniprotkb/{ACC}.fasta` and the entry JSON) could NOT be verified against
  live documentation in this session. Confirm at implementation/retrieval time (Risk R-1/R-3); never fabricate fixtures or hashes.
- Treat as UNRESOLVED: no live endpoint-level docs captured.

## RCSB PDB — File Download Services
Source: https://www.rcsb.org/docs/programmatic-access/file-download-services

- Base download URL: `https://files.rcsb.org/download/{ID}.{ext}` (short style); mirror host `https://files.wwpdb.org`.
- PDB entry formats: PDBx/mmCIF (`{ID}.cif`, `.cif.gz`), XML (`.xml`, `.xml.gz`), BinaryCIF, and legacy PDB
  (`{ID}.pdb`, `.pdb.gz`) for entries that have a legacy representation.
- Legacy PDB examples: `https://files.rcsb.org/download/4hhb.pdb` (uncompressed) /
  `.../download/4hhb.pdb.gz` (compressed); `view` variant `https://files.rcsb.org/view/4hhb.pdb`;
  header-only `https://files.rcsb.org/header/4hhb.pdb`.
- `/download` sets `Content-Type: application/octet-stream`; `/view` sets `text/plain` — use `/download` for fixtures.
- Breaking-change warning: legacy PDB format is to be discontinued when PDB moves to extended PDB IDs; some large
  structures have NO legacy `.pdb` file. (Spec expects `.pdb` fixtures — verify each chosen PDB ID has one.)
- There is no server-side mmCIF→PDB conversion endpoint; fetch `.cif` or `.pdb` directly.
- Unrelated but relevant endpoints: per-entry FASTA `/fasta/entry/{ID}/download`;
  holdings JSON `https://data.rcsb.org/rest/v1/holdings/current/entry_ids`.

---
## Not Fetched
| Package | Reason |
|---------|--------|
| UniProt REST (endpoint-level docs) | UNRESOLVED — official help pages are JavaScript-gated; `rest.uniprot.org` root 403 in sandbox. Fallback GitHub README summarised above; endpoint paths must be verified at retrieval time. |
| (runtime deps) | none — core is stdlib-only per spec constraint; nothing to fetch. |
