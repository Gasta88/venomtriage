# External Docs: issue-5
Generated: 2026-12-02

## Runtime dependencies — none
Source: spec §External Dependencies / FR-11

- No new packages. CLI + orchestrator (`cli.py`, `pipeline.py`) must use stdlib only:
  `argparse`, `sys`, `pathlib`, `json` plus `venomtriage.*` (FR-11).
- No dynamic/network libraries (`urllib`, `socket`, `requests`) in `cli.py`/`pipeline.py`;
  `fetch` is a print-only stub and `run` is offline by construction (FR-6/FR-7, R-4).
- Nothing to fetch or version-pin for runtime.

## pytest (unpinned; CI does `pip install pytest`; stable docs show 9.x)
Source: https://docs.pytest.org/en/stable/

- Python 3.10+ supported; repo requires >=3.11 (compatible).
- Existing config stays unchanged: `[tool.pytest.ini_options]` with `pythonpath = ["src"]`,
  `testpaths = ["tests"]` (pyproject.toml).
- `pythonpath` ini injects entries into `sys.path` for in-process tests, but does NOT reach
  subprocess children. Seam-R tests that spawn `python -m venomtriage.cli` must pass
  `env={**os.environ, "PYTHONPATH": "<repo>/src"}`.
- Use `python -m pytest ...` (adds cwd to sys.path); bare `pytest` does not.
- `tmp_path` fixture: unique per-test `pathlib.Path`, auto-created, auto-cleaned.
- Assertion output: plain `assert`; `pytest.raises(Exc, match="...")` applies `re.search`.
- Exit codes: `0` all passed; `5` no tests collected.
- No pytest plugins are declared.

---
## Not Fetched
| Package | Reason |
|---------|--------|
| (runtime deps) | none — stdlib-only per FR-11; nothing to fetch. |
| pytest-cov / other plugins | SKIPPED — not declared; spec uses stdlib trace idiom. |
