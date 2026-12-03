"""Deterministic report collection, rendering, and writing (issue-7 FR-1…FR-5).

Owns the `--out` write contract handed over by DEC-l rule (4): `run`
gates on `validate_panel`, then this module collects the panel's numbers
through the existing public invariant APIs (FR-10 — consumed, never
re-derived), renders the artifacts, and writes them. `pipeline.py` and
`invariants/**` are untouched (D-2).

Determinism rules (D-4, normative for AC-4):

* no timestamps or dates anywhere in artifacts — provenance is
  SHA256-over-exact-bytes (DEC-a) plus the tool version;
* no ``--out`` path in any artifact content; input files are named by
  their path **as given** (panel argument / panel-row columns), so an
  identical invocation produces identical text;
* JSON serialized ``sort_keys=True, indent=2`` with a trailing newline;
  CSV written with ``lineterminator="\\n"`` (the stdlib default ``\\r\\n``
  is the byte-equality trap pinned closed in C-11);
* iteration order = panel-row order × fixed section order, with the
  D-4 secondary sorts (inputs by path, composition by residue,
  disulfides by (start, end, kind), adapters by name).

Stdlib-only (FR-9): ``csv``, ``hashlib``, ``importlib``, ``json``,
``pathlib``, ``pkgutil`` + ``venomtriage.*``. No network module is
imported here — the report reads committed bytes only.
"""

import csv
import hashlib
import importlib
import json
import pkgutil
from pathlib import Path

import venomtriage.adapters
from venomtriage import __version__
from venomtriage.adapters.sasa import (
    backend_provenance,
    compute_sasa,
    validate_sasa_table,
)
from venomtriage.errors import InvariantError
from venomtriage.invariants import (
    composition,
    parse_fasta,
    parse_pdb_ssbonds,
    parse_uniprot_tsv,
    pdb_chain_for_accession,
    resolve_mature,
    validate_composition_table,
    validate_disulfide_table,
    validate_disulfides,
)
from venomtriage.invariants.disulfides import MATURE_CHAIN
from venomtriage.invariants.pdb_chains import (
    map_residues,
    parse_pdb,
    select_toxin_chain,
    verify_chain_identity,
)

# FR-8: every artifact carries the limits pointer (same literal in
# report.json, report.md, and the docs file itself).
_LIMITS_LINE = (
    "docs/limits.md — not a predictor; not a validated model; "
    "no clinical claims"
)

# DEC-a committed layout — the manifest supplies the mature-boundary
# offsets (DEC-e) consumed here exactly as pipeline.py consumes them.
_MANIFEST_RELATIVE = Path("data") / "fixtures" / "manifest.json"


def sha256_file(path):
    """Return the hex SHA256 digest over the file's exact bytes.

    DEC-a hashing rule ("SHA256 over the exact committed bytes"), the
    same convention tests/test_fixtures.py uses as its manifest oracle —
    hashes are computed at report time, never copied from the manifest.
    """
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _public_callables(module):
    """Callables *defined* in ``module`` (imported names excluded), by name."""
    for name in sorted(vars(module)):
        if name.startswith("_"):
            continue
        value = getattr(module, name)
        if callable(value) and getattr(value, "__module__", None) == module.__name__:
            yield name, value


def _probe_module(module):
    """D-3 zero-arg probe: any ``ModuleNotFoundError`` ⇒ ("missing", message);
    any other outcome ⇒ ("present", ""). R-3: only the stub contract is
    relied on (the committed stubs accept ``*args, **kwargs`` and raise
    unconditionally); other exceptions classify present, never crash."""
    missing_detail = None
    for _, function in _public_callables(module):
        try:
            function()
        except ModuleNotFoundError as exc:
            if missing_detail is None:
                missing_detail = str(exc)
        except Exception:  # noqa: BLE001 — D-3: any other outcome ⇒ present
            pass
    if missing_detail is not None:
        return "missing", missing_detail
    return "present", ""


def collect_adapters():
    """Enumerate the adapter submodules and label their availability (FR-4).

    Enumeration is via stdlib ``pkgutil`` over the package's ``__path__``
    — never a hard-coded name list — so a future adapter appears
    automatically (D-3). Rows are adapter-name ascending.
    """
    rows = []
    for info in sorted(
        pkgutil.iter_modules(venomtriage.adapters.__path__), key=lambda m: m.name
    ):
        module = importlib.import_module(
            f"venomtriage.adapters.{info.name}"
        )
        status, detail = _probe_module(module)
        rows.append({"adapter": info.name, "status": status, "detail": detail})
    return rows


def _manifest_offsets(repo_root):
    """{accession: pdb_to_unp_offset} from the committed manifest (DEC-e)."""
    manifest = json.loads(
        (repo_root / _MANIFEST_RELATIVE).read_text(encoding="utf-8")
    )
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _provenance_inputs(panel_path, panel_rows, repo_root):
    """FR-2: SHA256 over every input file the run reads — the panel plus
    each row's ``fasta_path``/``pdb_path`` — keyed by the path **as
    given** (D-4), sorted by path."""
    entries = {str(panel_path): sha256_file(panel_path)}
    for row in panel_rows:
        for column in ("fasta_path", "pdb_path"):
            given = row[column]
            entries[given] = sha256_file(repo_root / given)
    return [
        {"path": path, "sha256": entries[path]} for path in sorted(entries)
    ]


def _collect_disulfides(accession, pdb_path, mature):
    """DEC-f/DEC-g: strict ``validate_disulfides`` (``allow_partial=False``
    — panel data verified ``annotated``, findings §2.16) over the committed
    SSBOND records of the DBREF-selected chain (DEC-g). Bond rows carry the
    DISULFIDE_SCHEMA columns, sorted (start, end, kind) (D-4); report
    fields are passed through as-is (DEC-f)."""
    chain = pdb_chain_for_accession(pdb_path, accession)
    report = validate_disulfides(mature, parse_pdb_ssbonds(pdb_path, chain))
    bonds = []
    for bond, kind in (
        [(b, "intrachain") for b in report.intrachain_bonds]
        + [(b, "interchain") for b in report.interchain_bonds]
    ):
        if kind == "interchain":
            mature_site = (
                bond.left if bond.left.chain == MATURE_CHAIN else bond.right
            )
            partner = (
                bond.right if bond.left.chain == MATURE_CHAIN else bond.left
            )
            start, end = mature_site.position, partner.position
        else:
            start, end = bond.left.position, bond.right.position
        bonds.append({"chain": chain, "start": start, "end": end, "kind": kind})
    bonds.sort(key=lambda bond: (bond["start"], bond["end"], bond["kind"]))
    validate_disulfide_table(
        [{"accession": accession, **bond} for bond in bonds]
    )
    return (
        report,
        bonds,
    )


def _mature_chain(row, repo_root, offsets):
    """Mature chain via parse_fasta → resolve_mature(manifest offset, DEC-e)."""
    accession = row["accession"]
    precursor = parse_fasta(repo_root / row["fasta_path"])
    if accession not in offsets:
        raise InvariantError(
            f"manifest has no pdb_to_unp_offset for accession {accession}"
        )
    return resolve_mature(precursor, offsets[accession])


def _collect_row(row, repo_root, offsets):
    """Per-accession report data via the public APIs (FR-10): parse_fasta →
    resolve_mature(manifest offset, DEC-e) → composition (schema-validated);
    SSBOND bonds → strict validate_disulfides (DEC-f/g); select_toxin_chain →
    verify_chain_identity → map_residues (DEC-h/i — numbering bridge only,
    never raw PDB resSeq; unresolved counts are NOTE-class data reported
    as-is, never a failure, DEC-l rule 2)."""
    accession = row["accession"]
    mature = _mature_chain(row, repo_root, offsets)
    counts = composition(mature)
    composition_rows = [
        {"residue": residue, "count": count}
        for residue, count in sorted(counts.items())
    ]
    validate_composition_table(composition_rows)

    pdb_path = repo_root / row["pdb_path"]
    disulfide_report, disulfide_rows = _collect_disulfides(
        accession, pdb_path, mature
    )

    chains = parse_pdb(pdb_path)
    chain = select_toxin_chain(pdb_path, mature)
    verify_chain_identity(chains[chain], mature)
    residue_map = map_residues(pdb_path, mature)

    return {
        "accession": accession,
        "protein_name": row["protein_name"],
        "organism": row["organism"],
        "mature_length": len(mature),
        "composition": composition_rows,
        "cys_count": disulfide_report.cys_count,
        "intrachain_bonds": len(disulfide_report.intrachain_bonds),
        "interchain_bonds": len(disulfide_report.interchain_bonds),
        "unpaired_cys": len(disulfide_report.unpaired_cys),
        "annotation_confidence": disulfide_report.confidence.value,
        "disulfides": disulfide_rows,
        "chain": chain,
        "seqres_length": len(chains[chain]),
        "resolved_positions": len(residue_map.numbering),
        "unresolved_positions": len(residue_map.unresolved),
        "unresolved": list(residue_map.unresolved),
    }


def _reconciliation(rows, totals):
    """FR-3 / D-5: every stated total re-derived from the same row data the
    tables serialize — per-accession checks (panel-row order) then grand
    checks (fixed order). Returns the block; the caller raises on breach."""
    checks = []

    def add(name, lhs, rhs):
        checks.append({"check": name, "lhs": lhs, "rhs": rhs, "equal": lhs == rhs})

    for row in rows:
        acc = row["accession"]
        add(
            f"{acc} composition sum == mature length",
            sum(item["count"] for item in row["composition"]),
            row["mature_length"],
        )
        add(
            f"{acc} resolved + unresolved == mature length",
            row["resolved_positions"] + row["unresolved_positions"],
            row["mature_length"],
        )
        add(
            f"{acc} 2·intrachain + interchain + unpaired == cys count",
            2 * row["intrachain_bonds"] + row["interchain_bonds"] + row["unpaired_cys"],
            row["cys_count"],
        )
    add(
        "totals.mature_length_sum == sum(rows[mature_length])",
        totals["mature_length_sum"],
        sum(row["mature_length"] for row in rows),
    )
    add(
        "totals.composition_counts_sum == sum(tables/composition.csv[count])",
        totals["composition_counts_sum"],
        sum(
            item["count"] for row in rows for item in row["composition"]
        ),
    )
    add(
        "totals.cys_count_sum == sum(rows[cys_count])",
        totals["cys_count_sum"],
        sum(row["cys_count"] for row in rows),
    )
    add(
        "totals.intrachain_bonds == sum(tables/disulfides.csv[kind=intrachain])",
        totals["intrachain_bonds"],
        sum(
            1
            for row in rows
            for bond in row["disulfides"]
            if bond["kind"] == "intrachain"
        ),
    )
    add(
        "totals.interchain_bonds == sum(tables/disulfides.csv[kind=interchain])",
        totals["interchain_bonds"],
        sum(
            1
            for row in rows
            for bond in row["disulfides"]
            if bond["kind"] == "interchain"
        ),
    )
    add(
        "totals.unresolved_positions == sum(rows[unresolved_positions])",
        totals["unresolved_positions"],
        sum(row["unresolved_positions"] for row in rows),
    )
    return checks


def _collect_sasa(panel_rows, repo_root, offsets, adapters):
    """issue-25 FR-1/FR-2/FR-4/FR-6: the optional SASA section.

    Collected only when ``collect_adapters()`` reports ``sasa`` present. Then
    each panel row's mature chain is scored by the unchanged ``compute_sasa``
    (chain identity/numbering via DEC-h/i), rows are panel-row order × ascending
    position, and the table is validated against ``SASA_SCHEMA`` before the
    caller can write anything. When the extra is absent the section is the
    exact ``missing`` shape with the pinned install hint and no rows.
    """
    status_row = next(
        (entry for entry in adapters if entry["adapter"] == "sasa"), None
    )
    if status_row is None or status_row["status"] != "present":
        return {
            "status": "missing",
            "hint": status_row["detail"] if status_row else "",
            "backend": None,
            "inputs": [],
            "rows": [],
            "per_accession": [],
        }

    inputs, rows, per_accession = [], [], []
    for row in panel_rows:
        accession = row["accession"]
        mature = _mature_chain(row, repo_root, offsets)
        pdb_path = repo_root / row["pdb_path"]
        result = compute_sasa(pdb_path, mature)
        inputs.append(
            {
                "accession": accession,
                "path": row["pdb_path"],
                "sha256": sha256_file(pdb_path),
            }
        )
        per_accession.append(
            {
                "accession": accession,
                "chain": result.chain,
                "unresolved": list(result.unresolved),
            }
        )
        rows.extend(
            {
                "accession": accession,
                "position": residue.position,
                "residue": residue.residue,
                "sasa": residue.sasa,
            }
            for residue in result.residues
        )
    validate_sasa_table(rows)
    inputs.sort(key=lambda entry: (entry["path"], entry["accession"]))
    return {
        "status": "present",
        "hint": "",
        "backend": backend_provenance(probe_radius=1.4, n_points=100),
        "inputs": inputs,
        "rows": rows,
        "per_accession": per_accession,
    }


def build_report(panel_path, repo_root):
    """Collect the report payload (pure, offline, deterministic).

    Returns the dict serialized by :func:`write_report`: provenance
    ``inputs``, per-accession ``rows`` (panel-row order), ``totals``,
    ``reconciliation`` checks, and the adapter ``adapters`` labels.
    Raises :class:`venomtriage.errors.InvariantError` on any data breach,
    so a broken report is structurally unable to reach disk (D-5;
    "a report that cannot reconcile is never written", FR-3).
    """
    panel_path = Path(panel_path)
    repo_root = Path(repo_root)
    panel_rows = parse_uniprot_tsv(panel_path)
    if not panel_rows:
        raise InvariantError("panel has no data rows — refusing empty report")
    offsets = _manifest_offsets(repo_root)
    rows = [_collect_row(row, repo_root, offsets) for row in panel_rows]
    adapters = collect_adapters()
    sasa = _collect_sasa(panel_rows, repo_root, offsets, adapters)
    totals = {
        "accessions": len(rows),
        "mature_length_sum": sum(row["mature_length"] for row in rows),
        "composition_counts_sum": sum(
            item["count"] for row in rows for item in row["composition"]
        ),
        "cys_count_sum": sum(row["cys_count"] for row in rows),
        "intrachain_bonds": sum(row["intrachain_bonds"] for row in rows),
        "interchain_bonds": sum(row["interchain_bonds"] for row in rows),
        "unresolved_positions": sum(
            row["unresolved_positions"] for row in rows
        ),
    }
    reconciliation = _reconciliation(rows, totals)
    failed = [check["check"] for check in reconciliation if not check["equal"]]
    if failed:
        # D-5: the gate fires inside the builder — a report that cannot
        # reconcile never reaches write_report, hence never reaches disk.
        raise InvariantError(
            f"report reconciliation failed — refusing to build: "
            f"{'; '.join(failed)}"
        )
    return {
        "tool": {"name": "venomtriage", "version": __version__},
        "limits": _LIMITS_LINE,
        "inputs": _provenance_inputs(panel_path, panel_rows, repo_root),
        "rows": rows,
        "totals": totals,
        "reconciliation": reconciliation,
        "adapters": adapters,
        "sasa": sasa,
    }


def _write_csv(path, header, rows):
    """CSV with LF terminators (C-11) — the byte-equality-critical flag."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _md_table(header, rows):
    """Fixed-shape Markdown table (header, separator, rows) — D-4 order."""
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def _render_markdown(data):
    """report.md per the spec skeleton: header → provenance → summary →
    totals → reconciliation → adapters → tables index (fixed section
    order, FR-5). No timestamps, no out-dir path (D-4)."""
    lines = [
        "# venomtriage report",
        "",
        f"- tool: {data['tool']['name']} {data['tool']['version']}",
        f"- limits: {data['limits']}",
        "",
        "## Provenance (input SHA256)",
        "",
    ]
    lines += _md_table(
        ["path", "sha256"],
        [[entry["path"], entry["sha256"]] for entry in data["inputs"]],
    )
    lines += ["", "## Summary", ""]
    lines += _md_table(
        [
            "accession", "protein_name", "organism", "mature_length",
            "composition_sum", "cys", "confidence", "intrachain",
            "interchain", "unpaired", "resolved", "unresolved",
        ],
        [
            [
                row["accession"],
                row["protein_name"],
                row["organism"],
                row["mature_length"],
                sum(item["count"] for item in row["composition"]),
                row["cys_count"],
                row["annotation_confidence"],
                row["intrachain_bonds"],
                row["interchain_bonds"],
                row["unpaired_cys"],
                row["resolved_positions"],
                row["unresolved_positions"],
            ]
            for row in data["rows"]
        ],
    )
    lines += ["", "## Totals", ""]
    lines += [
        f"- {key}: {data['totals'][key]}"
        for key in (
            "accessions", "mature_length_sum", "composition_counts_sum",
            "cys_count_sum", "intrachain_bonds", "interchain_bonds",
            "unresolved_positions",
        )
    ]
    lines += ["", "## Reconciliation", ""]
    lines += _md_table(
        ["check", "lhs", "rhs", "equal"],
        [
            [check["check"], check["lhs"], check["rhs"],
             str(check["equal"]).lower()]
            for check in data.get("reconciliation", [])
        ],
    )
    lines += ["", "## Adapters", ""]
    lines += _md_table(
        ["adapter", "status", "detail"],
        [
            [entry["adapter"], entry["status"], entry["detail"]]
            for entry in data["adapters"]
        ],
    )
    sasa_present = data["sasa"]["status"] == "present"
    lines += [""]
    if sasa_present:
        lines += [
            "SASA values are adapter-derived and labeled with the backend "
            "version and input SHA256 (see the SASA section).",
        ]
    else:
        lines += [
            "No adapter-derived values are reported; `missing` means no result "
            "was computed.",
        ]
    lines += ["", "## SASA", ""]
    lines += _sasa_markdown(data["sasa"])
    tables_index = (
        "- tables/composition.csv · tables/disulfides.csv · "
        "tables/chains.csv · tables/adapters.csv"
    )
    if sasa_present:
        tables_index += " · tables/sasa.csv"
    lines += ["", "## Tables", "", tables_index, ""]
    return "\n".join(lines)


def _sasa_markdown(sasa):
    """The ``## SASA`` body (issue-25 FR-2): status, then either the install
    reason (missing) or backend + per-input SHA256 + per-accession summary."""
    if sasa["status"] != "present":
        return ["- status: missing", f"- reason: {sasa['hint']}"]
    backend = sasa["backend"]
    lines = [
        "- status: present",
        (
            f"- backend: {backend['name']} {backend['version']} · "
            f"{backend['algorithm']} (probe_radius={backend['probe_radius']}, "
            f"n_points={backend['n_points']})"
        ),
    ]
    lines += [f"- input: {entry['path']} {entry['sha256']}" for entry in sasa["inputs"]]
    lines += [""]
    lines += _md_table(
        ["accession", "chain", "residues", "unresolved"],
        [
            [
                entry["accession"],
                entry["chain"],
                sum(1 for row in sasa["rows"] if row["accession"] == entry["accession"]),
                ";".join(str(position) for position in entry["unresolved"]),
            ]
            for entry in sasa["per_accession"]
        ],
    )
    return lines


def write_report(data, out_dir):
    """Serialize the report payload under ``out_dir`` (FR-1).

    Creates ``out_dir`` (and its ``tables/`` subdir) and writes the six
    artifacts (report.md, report.json, four tables), plus
    ``tables/sasa.csv`` only when the SASA section is ``present``; returns
    the written paths. Refuses a payload whose reconciliation checks do not all pass
    (FR-3: "a report that cannot reconcile is never written") — no
    directory or file is created in that case.
    """
    failed = [
        check["check"]
        for check in data.get("reconciliation", [])
        if not check["equal"]
    ]
    if failed:
        raise InvariantError(
            f"report reconciliation failed — refusing to write: "
            f"{'; '.join(failed)}"
        )
    sasa = data.get("sasa", {"status": "missing"})
    if sasa["status"] == "present":
        validate_sasa_table(sasa["rows"])  # FR-4: before any artifact exists
    out_dir = Path(out_dir)
    tables_dir = out_dir / "tables"
    tables_dir.mkdir(parents=True, exist_ok=True)
    written = []

    json_path = out_dir / "report.json"
    json_path.write_text(
        json.dumps(data, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    written.append(json_path)

    md_path = out_dir / "report.md"
    md_path.write_text(
        _render_markdown(data), encoding="utf-8", newline="\n"
    )
    written.append(md_path)

    composition_path = tables_dir / "composition.csv"
    _write_csv(
        composition_path,
        ["accession", "residue", "count"],
        [
            [row["accession"], item["residue"], item["count"]]
            for row in data["rows"]
            for item in row["composition"]
        ],
    )
    written.append(composition_path)

    disulfides_path = tables_dir / "disulfides.csv"
    _write_csv(
        disulfides_path,
        ["accession", "chain", "start", "end", "kind"],
        [
            [
                row["accession"], bond["chain"], bond["start"],
                bond["end"], bond["kind"],
            ]
            for row in data["rows"]
            for bond in row["disulfides"]
        ],
    )
    written.append(disulfides_path)

    chains_path = tables_dir / "chains.csv"
    _write_csv(
        chains_path,
        [
            "accession", "chain", "seqres_length", "resolved",
            "unresolved", "unresolved_positions",
        ],
        [
            [
                row["accession"], row["chain"], row["seqres_length"],
                row["resolved_positions"], row["unresolved_positions"],
                ";".join(str(position) for position in row["unresolved"]),
            ]
            for row in data["rows"]
        ],
    )
    written.append(chains_path)

    adapters_path = tables_dir / "adapters.csv"
    _write_csv(
        adapters_path,
        ["adapter", "status", "detail"],
        [
            [entry["adapter"], entry["status"], entry["detail"]]
            for entry in data["adapters"]
        ],
    )
    written.append(adapters_path)

    if sasa["status"] == "present":
        # FR-1/FR-7: fixed .4f text, LF-only, panel-row × ascending position.
        sasa_path = tables_dir / "sasa.csv"
        _write_csv(
            sasa_path,
            ["accession", "position", "residue", "sasa"],
            [
                [row["accession"], row["position"], row["residue"], f"{row['sasa']:.4f}"]
                for row in sasa["rows"]
            ],
        )
        written.append(sasa_path)

    return written
