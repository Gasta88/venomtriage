# Findings: issue-1

> Raw data, captured before analysis. Section 1 is the complete verbatim content of
> `specs/1.md` (light spec materialized from GitHub issue #1). Section 2 is a raw
> repo-baseline snapshot captured by read-only inspection on 2026-12-01. No interpretation here.

---

## 1. Light spec — verbatim (`specs/1.md`, 44 lines)

# 1
<!-- Source: GitHub Issue #1 - https://github.com/Gasta88/venomtriage/issues/1 -->

## Title
Bootstrap: package, fixtures, provenance, CI

## Body
## User story
As a developer cloning venomtriage, I want a working package with CI, fixtures, and provenance, so that I can build the pipeline on a solid foundation.

## Goal
Bootstrap the project with a pip-installable package, required CI gate on main, four protein fixtures (FASTA + PDB), a manifest with source URLs and SHA256 hashes, and adapter stubs that raise ModuleNotFoundError when dependencies are missing.

## Constraints
- Python 3.11+; MIT licence; core must remain stdlib-only
- `make ci` is the required gate; CI runs offline on committed fixtures only
- Never commit academic-tool outputs; only fixtures + manifest

## Out of scope
- Network fetch command (deferred to Phase 2+)
- Any invariant logic or report generation

## Blocked by
None — can start immediately

## Acceptance criteria
- [ ] `pip install -e .` succeeds on a clean clone
- [ ] `venomtriage --version` exits 0 and prints "0.1.0"
- [ ] `make ci` passes (test + lint)
- [ ] `data/fixtures/panel.tsv` has four rows (P60615, P01391, P01398, P45639)
- [ ] 4 FASTA files and 4 PDB fixtures committed
- [ ] `manifest.json` contains source URL, retrieval date, SHA256 for each fixture
- [ ] `src/venomtriage/adapters/sasa.py` and `mhci.py` raise ModuleNotFoundError with install hint
- [ ] `make ci` passes

## Foundry fit
- Fit: yes
- Why: Stdlib-only Python, CI-executable, no secrets or infrastructure, low blast radius
- Needs before Ready: none
- Verification: `make ci` passes

## Context
venomtriage is a deterministic CLI for pre-synthesis developability triage of four public venom toxins (α-BTX, α-CTX, κ-BTX, chlorotoxin). Silent data corruption must be structurally impossible — every number must trace to a hashed input and pinned tool version. Core runs offline without any adapter; adapters (SASA, MHC-I) are optional and raise ModuleNotFoundError when uninstalled. Out of scope: MHC-II, B-cell epitopes, aggregation predictors, humanness, FoldX/MD, web service, DAG orchestrator.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e6c7a9 (as of 2026-11-29)

---

## 2. Raw repo-baseline snapshot (captured 2026-12-01, pre-analysis)

### 2.1 VCS / environment facts

- Workspace is a Code Foundry worktree: `.git` is a pointer file containing
  `gitdir: /Users/francescogastaldello/.code-foundry/repos/venomtriage/.git/worktrees/feat-1`
  (captured via `cat .git`; `cat .git/HEAD` failed: "Not a directory").
- Base branch: `ai/integration` (stated in the task brief; corroborated by `.github/workflows/ci.yml` lines 5–7 which list `ai/integration` as a trigger branch).
- `git` shell commands are denied by this sandbox's permission rules; branch state beyond the above is unverified here.
- Local Python: `/usr/bin/python3.11` and `/usr/bin/python3` exist (via `find /usr/bin /usr/local/bin -maxdepth 1 -name "python3*"`).
- Local setuptools: `/usr/lib/python3/dist-packages/setuptools-66.1.1.egg-info` (version 66.1.1).
  `find /usr/lib/python3/dist-packages/setuptools -maxdepth 3 -name "*.py" -path "*backend*"` returned **no files** — this setuptools has `build_meta.py` but **no `setuptools/backends/` subpackage**.
- Repo root contents (`ls -a`): `.git`, `.github`, `Makefile`, `README.md`, `pyproject.toml`, `specs`, `src`, `tests`.
- Absent at repo root: `decisions.md`, `LICENSE`, `.gitignore`, `conftest.py`, `data/` (verified via `ls -a`, `glob **/*`, and `find /home/agent/workspace/data` → no output).
- `rg -l "fixture|manifest|panel.tsv"` over the repo (excluding `.git`) → no matches.

### 2.2 File inventory (`glob **/*`)

```
tests/test_smoke.py
pyproject.toml
Makefile
specs/1.md
.git
src/venomtriage/cli.py
src/venomtriage/adapters/__init__.py
src/venomtriage/adapters/mhci.py
src/venomtriage/adapters/sasa.py
src/venomtriage/__init__.py
README.md
.github/workflows/ci.yml
```

### 2.3 File contents (verbatim)

#### `pyproject.toml` (12 lines)
```toml
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.backends._legacy:_Backend"

[project]
name = "venomtriage"
version = "0.1.0"
description = "Pre-synthesis sanity and developability triage for public venom peptide sequences"
requires-python = ">=3.11"

[project.scripts]
venomtriage = "venomtriage.cli:main"
```

#### `Makefile` (9 lines)
```make
.PHONY: ci test lint

ci: test lint

test:
	python -m pytest tests/ -v

lint:
	python -m py_compile src/venomtriage/__init__.py
```

#### `.github/workflows/ci.yml` (21 lines)
```yaml
name: ci

on:
  push:
    branches: [main, ai/integration]
  pull_request:
    branches: [main, ai/integration]

permissions:
  contents: read

jobs:
  ci:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install pytest
      - run: make ci
```

#### `src/venomtriage/__init__.py` (3 lines)
```python
"""venomtriage — Pre-synthesis developability triage for venom peptides."""

__version__ = "0.1.0"
```

#### `src/venomtriage/cli.py` (16 lines)
```python
"""CLI entry point."""

from venomtriage import __version__


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--version":
        print(f"venomtriage {__version__}")
        sys.exit(0)
    print("Usage: venomtriage [--version] <command>")
    sys.exit(1)


if __name__ == "__main__":
    main()
```

#### `src/venomtriage/adapters/__init__.py` (1 line)
```python
"""Stub modules for Phase 1."""
```

#### `src/venomtriage/adapters/sasa.py` (8 lines)
```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def compute_sasa(*args, **kwargs):
    raise ModuleNotFoundError(
        "FreeSASA/Biopython not installed. "
        "Install with: pip install venomtriage[structure]"
    )
```

#### `src/venomtriage/adapters/mhci.py` (8 lines)
```python
"""Stub — raises ModuleNotFoundError if dependencies not installed."""


def predict_mhci(*args, **kwargs):
    raise ModuleNotFoundError(
        "MHCflurry not installed. "
        "Install with: pip install venomtriage[mhci]"
    )
```

#### `tests/test_smoke.py` (18 lines)
```python
"""Smoke test — package loads, version exits 0."""

import subprocess
import sys


def test_version_exits_zero():
    result = subprocess.run(
        [sys.executable, "-m", "venomtriage.cli", "--version"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "0.1.0" in result.stdout


def test_import():
    from venomtriage import __version__
    assert __version__ == "0.1.0"
```

#### `README.md` (1 line)
```markdown
# venomtriage
```
