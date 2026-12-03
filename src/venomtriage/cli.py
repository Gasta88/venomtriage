"""CLI entry point (issue-5 FR-1/FR-3).

argparse surface: root parser with `--version` plus the `validate` /
`run` / `fetch` subcommands. `main(argv=None) -> int` returns exit
codes — the setuptools console-script wrapper and the
`python -m` guard apply `sys.exit`, matching the pinned smoke contracts
(findings.md §2.9 / C-5):

* `venomtriage --version` → stdout `venomtriage 0.1.0`, exit 0;
* `venomtriage` (no args) → **stdout** `Usage: venomtriage [--version]
  <command>`, exit 1 — argparse's stderr/rc-2 default is reserved for
  invalid flags/subcommands only (FR-3);
* invalid flag / unknown subcommand → argparse usage on stderr, exit 2.

Stdlib-only (FR-11); orchestration lives in `venomtriage.pipeline`
(D-5), the CLI owns parsing and exit codes.
"""

import argparse
import sys
from pathlib import Path

from venomtriage import __version__
from venomtriage.pipeline import validate_panel
from venomtriage.report import build_report, write_report


def _build_parser():
    parser = argparse.ArgumentParser(prog="venomtriage")
    parser.add_argument(
        "--version",
        action="version",
        version=f"venomtriage {__version__}",
    )
    subparsers = parser.add_subparsers(dest="command")

    validate = subparsers.add_parser(
        "validate",
        help="run composition, disulfide and PDB-chain invariants "
             "over every panel row",
    )
    validate.add_argument("--panel", required=True)

    run = subparsers.add_parser(
        "run",
        help="validate the panel, then write the deterministic report "
             "(report.md, report.json, tables/*.csv) under --out",
    )
    run.add_argument("--panel", required=True)
    run.add_argument("--out", required=True)
    # FR-6: `run` performs no network I/O by construction — the flag is
    # accepted and documented, not a switch that could turn I/O on.
    run.add_argument("--offline", action="store_true")

    fetch = subparsers.add_parser(
        "fetch",
        help="stub: real fetch deferred to Phase 2+",
    )
    fetch.add_argument("--panel", required=True)
    return parser


def _cmd_validate(panel):
    """Map `ValidationResult` to the documented stdout lines + exit code.

    Order is fixed (determinism NFR): ERROR lines (panel-row × family
    order, D-1), then NOTE lines (FR-8, exit-code-neutral), then the
    PASS/FAIL summary. On a PASS no cell was short-circuited, so
    `checked // 3` is exactly the row count.
    """
    result = validate_panel(Path(panel), Path.cwd())
    for error in result.errors:
        print(f"validate: ERROR — {error}")
    for note in result.notes:
        print(f"validate: NOTE — {note}")
    if result.errors:
        print(f"validate: FAIL — {len(result.errors)} error(s)")
        return 1
    print(
        f"validate: PASS — {result.checked // 3} accessions × 3 families "
        "(composition, disulfides, pdb-chains)"
    )
    return 0


def _cmd_run(panel, out):
    """Validate, then write the deterministic report (issue-7 FR-1/FR-6).

    The validate gate is unchanged from issue-5; on pass the report
    slice owns the `--out` contract (DEC-l rule 4 handoff):
    `build_report` → `write_report` creates ``DIR/`` + ``DIR/tables/``
    and writes the artifacts. A validate failure writes and creates
    nothing. `--offline` stays an accepted no-op — run is offline by
    construction.
    """
    rc = _cmd_validate(panel)
    if rc != 0:
        print("run: FAILED — validate errors; no report written")
        return rc
    data = build_report(panel, Path.cwd())
    write_report(data, Path(out))
    print(f"run: wrote report — {out}/report.md, {out}/report.json, "
          f"{out}/tables/*.csv")
    return 0


def _cmd_fetch(panel):
    """Print-only stub (FR-7/AC-3): no network, and the panel bytes are
    deliberately never read — the real-fetch slice owns all panel/cache
    semantics (decisions.md 2026-12-02, rule (5))."""
    print(f"fetch: stub — no network performed (real fetch deferred to "
          f"Phase 2+) — panel: {panel}")
    return 0


def main(argv=None):
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        # Preserved C-5 contract: legacy usage line on stdout, exit 1.
        print("Usage: venomtriage [--version] <command>")
        return 1
    if args.command == "validate":
        return _cmd_validate(args.panel)
    if args.command == "run":
        return _cmd_run(args.panel, args.out)
    if args.command == "fetch":
        return _cmd_fetch(args.panel)
    # Unreachable while every subcommand is dispatched above.
    raise AssertionError(f"unhandled subcommand: {args.command!r}")


if __name__ == "__main__":
    sys.exit(main())
