"""Seam W — `venomtriage.report` Python API (issue-7 S1/S3/S4).

In-process contract for report collection and writing. Expected values
come from independent sources only: the manifest SHA256 literals
recorded at retrieval time (findings.md §2.6 — the C-4 oracle), the
issue-5 C-6 panel literals (findings.md §2.16 — C-9), and stdlib
`hashlib` recomputation over the same bytes. Nothing here inspects
`report.py` internals: everything routes through the four public
functions (`sha256_file`, `collect_adapters`, `build_report`,
`write_report`).
"""

import csv
import hashlib
import importlib
import json
import re
from pathlib import Path

import pytest

from venomtriage.invariants import (
    parse_fasta,
    parse_uniprot_tsv,
    resolve_mature,
)
from venomtriage.invariants.pdb_chains import map_residues, parse_pdb, select_toxin_chain
from venomtriage.report import (
    build_report,
    collect_adapters,
    sha256_file,
    write_report,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PANEL = REPO_ROOT / "data" / "fixtures" / "panel.tsv"
MANIFEST = REPO_ROOT / "data" / "fixtures" / "manifest.json"

# Panel-row order (findings.md §2.5) — iteration order is part of the
# contract (FR-5), so the accession sequence is asserted literally.
PANEL_ORDER = ["P60615", "P01391", "P01398", "P45639"]

# C-9 independent literals (findings.md §2.16, issue-5 spec C-6):
# mature lengths 74/71/66/36 → sum 247.
MATURE_LENGTHS = {"P60615": 74, "P01391": 71, "P01398": 66, "P45639": 36}


def _manifest_hash_map():
    """{repo-relative path: sha256 literal} for the 8 fixture files —
    the independent provenance oracle (C-4; same literals
    tests/test_fixtures.py re-verifies against disk)."""
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    hashes = {}
    for entry in manifest["fixtures"]:
        hashes[entry["fasta"]["path"]] = entry["fasta"]["sha256"]
        hashes[entry["pdb"]["path"]] = entry["pdb"]["sha256"]
    return hashes


@pytest.fixture(scope="module")
def data():
    """One `build_report` pass over the committed panel (pure function)."""
    return build_report(PANEL, REPO_ROOT)


# ---- sha256_file (FR-2, DEC-a hashing rule; C-4 oracle) ---------------------

def test_sha256_file_matches_manifest_literals():
    for rel_path, literal in _manifest_hash_map().items():
        assert sha256_file(REPO_ROOT / rel_path) == literal, rel_path


def test_sha256_file_matches_stdlib_over_raw_bytes():
    # panel.tsv has no manifest entry (C-4) — stdlib hashlib on the same
    # bytes is the independent oracle.
    assert sha256_file(PANEL) == hashlib.sha256(PANEL.read_bytes()).hexdigest()


# ---- build_report provenance (FR-2, D-4) -------------------------------------

def test_inputs_are_the_nine_read_files_with_oracle_hashes(data):
    oracle = _manifest_hash_map()
    by_path = {entry["path"]: entry["sha256"] for entry in data["inputs"]}
    assert set(by_path) == set(oracle) | {str(PANEL)}
    for rel_path, literal in oracle.items():
        assert by_path[rel_path] == literal, rel_path
    assert by_path[str(PANEL)] == hashlib.sha256(PANEL.read_bytes()).hexdigest()


def test_inputs_sorted_by_path(data):
    paths = [entry["path"] for entry in data["inputs"]]
    assert paths == sorted(paths)


# ---- build_report rows + totals (FR-3 statement, C-9 literals) ---------------

def test_rows_follow_panel_order(data):
    assert [row["accession"] for row in data["rows"]] == PANEL_ORDER


def test_per_row_mature_lengths_match_c9_literals(data):
    for row in data["rows"]:
        assert row["mature_length"] == MATURE_LENGTHS[row["accession"]]


def test_totals_match_c9_literals(data):
    totals = data["totals"]
    assert totals["accessions"] == 4
    assert totals["mature_length_sum"] == 247
    assert totals["composition_counts_sum"] == 247


def test_totals_equal_sums_of_row_data(data):
    rows = data["rows"]
    totals = data["totals"]
    assert totals["mature_length_sum"] == sum(r["mature_length"] for r in rows)
    assert totals["composition_counts_sum"] == sum(
        item["count"] for r in rows for item in r["composition"]
    )


def test_per_row_composition_sum_equals_mature_length(data):
    for row in data["rows"]:
        assert (
            sum(item["count"] for item in row["composition"])
            == row["mature_length"]
        ), row["accession"]


def test_composition_rows_shape_measured(data):
    # API-contract NEEDS VERIFICATION item (c), measured red-first in S1
    # and recorded during implementation: composition() emits no
    # zero-count rows (P60615 has all 20 standard codes; the others
    # fewer), rows are residue-ascending, counts are positive.
    counts_by_acc = {row["accession"]: row["composition"] for row in data["rows"]}
    assert {acc: len(items) for acc, items in counts_by_acc.items()} == {
        "P60615": 20,
        "P01391": 18,
        "P01398": 18,
        "P45639": 14,
    }
    for items in counts_by_acc.values():
        residues = [item["residue"] for item in items]
        assert residues == sorted(residues)
        assert all(item["count"] >= 1 for item in items)


def test_provenance_and_limits_fields(data):
    assert data["tool"] == {"name": "venomtriage", "version": "0.1.0"}
    assert data["limits"] == (
        "docs/limits.md — not a predictor; not a validated model; "
        "no clinical claims"
    )


# ---- collect_adapters (D-3; full hint-string pins land in S3) ----------------

def test_collect_adapters_rows_shape():
    rows = collect_adapters()
    assert rows, "adapter enumeration must not be empty"
    for row in rows:
        assert set(row) == {"adapter", "status", "detail"}
        assert row["status"] in ("missing", "present")
    assert [row["adapter"] for row in rows] == sorted(row["adapter"] for row in rows)


# ---- write_report (FR-1 first pair, FR-5 byte rules, C-11) -------------------

def test_write_report_emits_six_artifacts(missing_data, tmp_path):
    # issue-25 AC-6: the six-artifact set is the MISSING-extra contract;
    # forced missing via the `missing_data` fixture (env-independent).
    out = tmp_path / "out"
    written = write_report(missing_data, out)
    assert sorted(p.relative_to(out).as_posix() for p in written) == [
        "report.json",
        "report.md",
        "tables/adapters.csv",
        "tables/chains.csv",
        "tables/composition.csv",
        "tables/disulfides.csv",
    ]
    for path in written:
        assert path.is_file()


def test_written_bytes_are_lf_only(data, tmp_path):
    # C-11: csv module's default \r\n terminator would break byte-equality —
    # closed red-first here (S1) per the spec's NEEDS VERIFICATION marker.
    written = write_report(data, tmp_path / "out")
    for path in written:
        assert b"\r" not in path.read_bytes(), path


def test_report_json_is_sort_keys_canonical(data, tmp_path):
    write_report(data, tmp_path / "out")
    raw = (tmp_path / "out" / "report.json").read_bytes().decode("utf-8")
    parsed = json.loads(raw)
    assert raw == json.dumps(parsed, sort_keys=True, indent=2) + "\n"


def test_composition_csv_matches_rows(data, tmp_path):
    write_report(data, tmp_path / "out")
    lines = (tmp_path / "out" / "tables" / "composition.csv").read_text(
        encoding="utf-8"
    ).splitlines()
    assert lines[0] == "accession,residue,count"
    assert len(lines) == 1 + sum(
        len(row["composition"]) for row in data["rows"]
    )
    # panel-row order × residue-ascending (D-4)
    first_acc, first_res = lines[1].split(",")[:2]
    assert first_acc == PANEL_ORDER[0]
    assert first_res == "A"


def test_two_builds_produce_equal_dicts(data):
    # D-4 purity: same inputs ⇒ same dict (determinism at the W seam).
    assert build_report(PANEL, REPO_ROOT) == data


# ---- S3: per-accession panel-row helpers (independent derivations) -----------

_PANEL_ROWS = {r["accession"]: r for r in parse_uniprot_tsv(PANEL)}
_OFFSETS = {
    e["accession"]: e["pdb"]["pdb_to_unp_offset"]
    for e in json.loads(MANIFEST.read_text(encoding="utf-8"))["fixtures"]
}


def _mature(accession):
    """Mature chain via the public APIs + manifest offset (DEC-e) — the
    same derivation the report documents, used as the test's independent
    source for the *derived* fields (unresolved, chain)."""
    return resolve_mature(
        parse_fasta(REPO_ROOT / _PANEL_ROWS[accession]["fasta_path"]),
        _OFFSETS[accession],
    )


def _pdb(accession):
    return REPO_ROOT / _PANEL_ROWS[accession]["pdb_path"]


def _raw_ssbond_pairs(accession):
    """Independent oracle: mature positions of SSBOND records touching the
    DBREF chain, read straight off the committed PDB text (never through
    report.py). Panel bonds are all intrachain within one chain."""
    chain = next(
        ln.split()[2]
        for ln in _pdb(accession).read_text(encoding="utf-8").splitlines()
        if ln.startswith("DBREF") and ln.split()[5:7] == ["UNP", accession]
    )
    pairs = []
    for line in _pdb(accession).read_text(encoding="utf-8").splitlines():
        if not line.startswith("SSBOND"):
            continue
        parts = line.split()
        if parts[3] == chain or parts[6] == chain:
            pairs.append((int(parts[4]), int(parts[7])))
    return sorted(pairs)


# ---- S3: disulfide fields (C-9 literals, findings.md §2.16) -------------------

CYS_COUNTS = {"P60615": 10, "P01391": 10, "P01398": 10, "P45639": 8}
INTRACHAIN = {"P60615": 5, "P01391": 5, "P01398": 5, "P45639": 4}


def test_row_disulfide_fields_match_c9_literals(data):
    for row in data["rows"]:
        acc = row["accession"]
        assert row["cys_count"] == CYS_COUNTS[acc], acc
        assert row["intrachain_bonds"] == INTRACHAIN[acc], acc
        assert row["interchain_bonds"] == 0, acc
        assert row["unpaired_cys"] == 0, acc
        assert row["annotation_confidence"] == "annotated", acc


def test_disulfide_totals_and_dec_f_arithmetic(data):
    totals = data["totals"]
    assert totals["cys_count_sum"] == 38
    assert totals["intrachain_bonds"] == 19
    assert totals["interchain_bonds"] == 0
    # DEC-f closure: 2·19 + 0 == 38
    assert (
        2 * totals["intrachain_bonds"] + totals["interchain_bonds"]
        == totals["cys_count_sum"]
    )


def test_disulfide_rows_match_raw_ssbond_oracle(data):
    for row in data["rows"]:
        expected = [(s, e, "intrachain") for s, e in _raw_ssbond_pairs(row["accession"])]
        got = [
            (d["start"], d["end"], d["kind"]) for d in row["disulfides"]
        ]
        assert got == expected, row["accession"]
        # D-4 secondary sort: (start, end, kind)
        assert got == sorted(got)


# ---- S3: chain fields (DEC-h/DEC-i; unresolved DERIVED, never literal 0) ------

def test_chain_field_comes_from_select_toxin_chain(data):
    for row in data["rows"]:
        assert row["chain"] == select_toxin_chain(_pdb(row["accession"]), _mature(row["accession"]))
        assert row["seqres_length"] == len(parse_pdb(_pdb(row["accession"]))[row["chain"]])


def test_unresolved_counts_are_pass_through_derived(data):
    # DEC-l rule 2 / revision conflict 1: the expectation is computed from
    # map_residues(...).unresolved in the test — never asserted as 0.
    for row in data["rows"]:
        unresolved = map_residues(_pdb(row["accession"]), _mature(row["accession"])).unresolved
        assert row["unresolved_positions"] == len(unresolved), row["accession"]
        assert row["unresolved"] == list(unresolved), row["accession"]
        assert row["resolved_positions"] == row["mature_length"] - len(unresolved)


def test_resolved_positions_never_raw_resseq(data):
    # DEC-i: positions are bridged mature-1-based; for fully modeled chains
    # the resolved count equals the mature length (C-9 observation 0/74…0/36
    # reported as data, not pinned as a zero literal elsewhere).
    for row in data["rows"]:
        assert row["resolved_positions"] <= row["mature_length"]


# ---- S3: adapter labeling (FR-4, D-3; exact hints from findings §2.4) ---------

MHCI_HINT = "MHCflurry not installed. Install with: pip install venomtriage[mhci]"
SASA_HINT = (
    "FreeSASA/Biopython not installed. Install with: "
    "pip install venomtriage[structure]"
)


def test_collect_adapters_missing_with_exact_hint_strings(monkeypatch):
    # issue-25 AC-6: forced missing so the pin holds whether or not the
    # [structure] extra is installed (env-independent, like the other
    # missing-mode pins in this file).
    _force_no_extra(monkeypatch)
    rows = collect_adapters()
    assert rows == [
        {"adapter": "mhci", "status": "missing", "detail": MHCI_HINT},
        {"adapter": "sasa", "status": "missing", "detail": SASA_HINT},
    ]


def test_report_adapters_key_matches_probe(data):
    assert data["adapters"] == collect_adapters()


# ---- S3: table artifacts --------------------------------------------------------

def _read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_disulfides_csv(data, tmp_path):
    write_report(data, tmp_path / "out")
    rows = _read_csv(tmp_path / "out" / "tables" / "disulfides.csv")
    assert rows[0] == ["accession", "chain", "start", "end", "kind"]
    assert len(rows) == 1 + 19  # C-9: 5+5+5+4 intrachain bonds
    assert [r[0] for r in rows[1:]].count("P60615") == 5
    assert all(r[4] == "intrachain" for r in rows[1:])


def test_chains_csv(data, tmp_path):
    write_report(data, tmp_path / "out")
    rows = _read_csv(tmp_path / "out" / "tables" / "chains.csv")
    assert rows[0] == [
        "accession", "chain", "seqres_length", "resolved", "unresolved",
        "unresolved_positions",
    ]
    assert [r[0] for r in rows[1:]] == PANEL_ORDER
    for csv_row, json_row in zip(rows[1:], data["rows"]):
        assert csv_row[1] == json_row["chain"]
        assert csv_row[2] == str(json_row["seqres_length"])
        assert csv_row[3] == str(json_row["resolved_positions"])
        assert csv_row[4] == str(json_row["unresolved_positions"])
        # Edge case (seam X): ';' joined, empty cell when none.
        assert csv_row[5] == ";".join(str(p) for p in json_row["unresolved"])


def test_adapters_csv(missing_data, tmp_path):
    write_report(missing_data, tmp_path / "out")
    rows = _read_csv(tmp_path / "out" / "tables" / "adapters.csv")
    assert rows[0] == ["adapter", "status", "detail"]
    assert [r[0] for r in rows[1:]] == ["mhci", "sasa"]
    assert rows[1][1] == "missing" and rows[1][2] == MHCI_HINT
    assert rows[2][1] == "missing" and rows[2][2] == SASA_HINT


# ---- S3: report.md full render --------------------------------------------------

MD_SECTIONS = [
    "# venomtriage report",
    "## Provenance (input SHA256)",
    "## Summary",
    "## Totals",
    "## Reconciliation",
    "## Adapters",
    "## SASA",
    "## Tables",
]


@pytest.fixture(scope="module")
def report_md(data, tmp_path_factory):
    out = tmp_path_factory.mktemp("mdout") / "out"
    write_report(data, out)
    return (out / "report.md").read_text(encoding="utf-8")


def test_report_md_section_order(report_md):
    positions = [report_md.index(h) for h in MD_SECTIONS]
    assert positions == sorted(positions)


def test_report_md_header_provenance_lines(report_md, data):
    assert "- tool: venomtriage 0.1.0" in report_md
    assert f"- limits: {data['limits']}" in report_md
    for entry in data["inputs"]:
        assert f"| {entry['path']} | {entry['sha256']} |" in report_md


def test_report_md_summary_rows(report_md):
    assert (
        "| accession | protein_name | organism | mature_length | "
        "composition_sum | cys | confidence | intrachain | interchain | "
        "unpaired | resolved | unresolved |"
    ) in report_md
    # C-9 literals for the pinned columns; resolved/unresolved cells are
    # DERIVED (DEC-l rule 2 — no zero-pin).
    for acc, name, organism, length, cys, intra in (
        ("P60615", "Alpha-bungarotoxin", "Bungarus multicinctus", 74, 10, 5),
        ("P45639", "Chlorotoxin", "Leiurus quinquestriatus quinquestriatus", 36, 8, 4),
    ):
        unresolved = len(map_residues(_pdb(acc), _mature(acc)).unresolved)
        assert (
            f"| {acc} | {name} | {organism} | {length} | {length} | {cys} | "
            f"annotated | {intra} | 0 | 0 | {length - unresolved} | {unresolved} |"
        ) in report_md


def test_report_md_totals_block(report_md):
    for line in (
        "- accessions: 4",
        "- mature_length_sum: 247",
        "- composition_counts_sum: 247",
        "- cys_count_sum: 38",
        "- intrachain_bonds: 19",
        "- interchain_bonds: 0",
    ):
        assert line in report_md
    # DEC-l rule 2: the unresolved total is asserted as a DERIVED value.
    derived = sum(
        len(map_residues(_pdb(acc), _mature(acc)).unresolved) for acc in PANEL_ORDER
    )
    assert f"- unresolved_positions: {derived}" in report_md


def test_report_md_adapters_block_lists_both_adapters(missing_report_md):
    assert "| adapter | status | detail |" in missing_report_md
    assert MHCI_HINT in missing_report_md and SASA_HINT in missing_report_md


def test_report_md_adapters_disclaimer_is_status_conditional(monkeypatch, tmp_path):
    # issue-25 FR-9: the blanket "no adapter-derived value" pin is replaced.
    # Missing mode keeps the truthful "no result was computed" sentence and
    # never claims SASA values are present (env-independent: forced missing).
    _force_no_extra(monkeypatch)
    write_report(build_report(PANEL, REPO_ROOT), tmp_path / "out")
    text = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert (
        "No adapter-derived values are reported; `missing` means no result "
        "was computed."
    ) in text
    assert "SASA values are adapter-derived" not in text


def test_report_md_tables_index(report_md):
    assert (
        "- tables/composition.csv · tables/disulfides.csv · "
        "tables/chains.csv · tables/adapters.csv"
    ) in report_md


# ---- S4: reconciliation block (FR-3, D-5) --------------------------------------

def test_reconciliation_block_all_equal(data):
    checks = data["reconciliation"]
    assert checks, "reconciliation block must not be empty"
    for check in checks:
        assert set(check) == {"check", "lhs", "rhs", "equal"}
        assert check["equal"] is True, check


def test_reconciliation_covers_per_accession_and_grand_checks(data):
    names = [check["check"] for check in data["reconciliation"]]
    for row in data["rows"]:
        assert f"{row['accession']} composition sum == mature length" in names
        assert f"{row['accession']} resolved + unresolved == mature length" in names
        assert f"{row['accession']} 2·intrachain + interchain + unpaired == cys count" in names
    for grand in (
        "totals.mature_length_sum == sum(rows[mature_length])",
        "totals.composition_counts_sum == sum(tables/composition.csv[count])",
        "totals.cys_count_sum == sum(rows[cys_count])",
        "totals.intrachain_bonds == sum(tables/disulfides.csv[kind=intrachain])",
        "totals.interchain_bonds == sum(tables/disulfides.csv[kind=interchain])",
        "totals.unresolved_positions == sum(rows[unresolved_positions])",
    ):
        assert grand in names


def test_reconciliation_values_match_table_data(data):
    by_name = {c["check"]: c for c in data["reconciliation"]}
    grand = by_name["totals.composition_counts_sum == sum(tables/composition.csv[count])"]
    csv_count_sum = sum(
        item["count"] for row in data["rows"] for item in row["composition"]
    )
    assert grand["lhs"] == data["totals"]["composition_counts_sum"]
    assert grand["rhs"] == csv_count_sum
    p60615 = by_name["P60615 composition sum == mature length"]
    assert (p60615["lhs"], p60615["rhs"], p60615["equal"]) == (74, 74, True)


def test_report_md_reconciliation_rows(data, tmp_path):
    write_report(data, tmp_path / "out")
    text = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert "| check | lhs | rhs | equal |" in text
    assert "| P60615 composition sum == mature length | 74 | 74 | true |" in text


# ---- S4: InvariantError gate — a non-reconciling report never reaches disk -----

def _corrupted_panel(tmp_path):
    """Test-local bytes only (committed fixtures untouched): P45639 FASTA
    with one non-standard residue — the collection pass must breach an
    invariant and build_report must refuse to produce a payload."""
    source = REPO_ROOT / "data" / "fixtures" / "fasta" / "P45639.fasta"
    lines = source.read_text(encoding="utf-8").splitlines()
    seq_index = next(i for i, ln in enumerate(lines) if not ln.startswith(">"))
    broken = lines[seq_index][:2] + "X" + lines[seq_index][3:]
    fasta = tmp_path / "P45639.fasta"
    fasta.write_text(
        "\n".join(lines[:seq_index] + [broken] + lines[seq_index + 1:]) + "\n",
        encoding="utf-8",
    )
    panel = tmp_path / "panel.tsv"
    panel.write_text(
        "accession\tprotein_name\torganism\tfasta_path\tpdb_path\n"
        f"P45639\tChlorotoxin\tLeiurus\t{fasta}\t"
        "data/fixtures/pdb/P45639.pdb\n",
        encoding="utf-8",
    )
    return panel


def test_corrupted_panel_raises_invariant_before_any_write(tmp_path):
    # D-5: build_report raises and — because writing only ever follows a
    # successful build — no artifact exists.
    from venomtriage.errors import InvariantError

    out = tmp_path / "out"
    panel = _corrupted_panel(tmp_path)
    with pytest.raises(InvariantError):
        build_report(panel, REPO_ROOT)
    assert not out.exists()


def test_write_report_refuses_unreconciled_payload(data, tmp_path):
    # The write-side half of the gate (FR-3: "a report that cannot
    # reconcile is never written"): a payload whose checks do not all
    # pass is refused, and no directory or file is created.
    from venomtriage.errors import InvariantError

    broken = json.loads(json.dumps(data))  # deep copy of the payload
    broken["reconciliation"][0]["equal"] = False
    out = tmp_path / "out"
    with pytest.raises(InvariantError):
        write_report(broken, out)
    assert not out.exists()


# ---- S4: determinism audit (D-4, FR-5) -----------------------------------------

DATE_LIKE_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}|\b\d{2}:\d{2}:\d{2}\b|\b\d{4}/\d{2}/\d{2}\b"
)


def test_two_writes_are_byte_identical(data, tmp_path):
    out_a = tmp_path / "a"
    out_b = tmp_path / "b"
    paths_a = write_report(data, out_a)
    paths_b = write_report(data, out_b)
    assert sorted(p.name for p in paths_a) == sorted(p.name for p in paths_b)
    for path_a, path_b in zip(
        sorted(paths_a, key=lambda p: str(p.relative_to(out_a))),
        sorted(paths_b, key=lambda p: str(p.relative_to(out_b))),
    ):
        assert path_a.read_bytes() == path_b.read_bytes(), path_a.name


def test_artifacts_free_of_dates_and_out_paths(data, tmp_path):
    out = tmp_path / "out"
    written = write_report(data, out)
    for path in written:
        text = path.read_text(encoding="utf-8")
        assert not DATE_LIKE_RE.search(text), path
        assert str(out) not in text, path
        assert b"\r" not in path.read_bytes(), path


# ---- issue-25 S2: SASA section + conditional table (FR-2, FR-5, FR-6) -------
# Missing-mode tests force the optional extra off (env-independent), so they
# hold whether or not Biopython is installed in the environment.

def _force_no_extra(monkeypatch):
    """Make the lazy Biopython import fail (the [structure] extra is absent)."""
    real_import = importlib.import_module

    def fake_import(name, package=None):
        if name == "Bio" or name.startswith("Bio."):
            raise ModuleNotFoundError("No module named 'Bio'", name=name)
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", fake_import)


@pytest.fixture
def missing_data(monkeypatch):
    _force_no_extra(monkeypatch)
    return build_report(PANEL, REPO_ROOT)


@pytest.fixture
def missing_report_md(missing_data, tmp_path):
    write_report(missing_data, tmp_path / "out")
    return (tmp_path / "out" / "report.md").read_text(encoding="utf-8")


def test_missing_sasa_section_is_exact(missing_data):
    # FR-6: status missing + the pinned install hint; no rows, no inputs.
    assert missing_data["sasa"] == {
        "status": "missing",
        "hint": SASA_HINT,
        "backend": None,
        "inputs": [],
        "rows": [],
        "per_accession": [],
    }


def test_missing_mode_writes_exactly_six_artifacts(missing_data, tmp_path):
    out = tmp_path / "out"
    written = write_report(missing_data, out)
    assert sorted(p.relative_to(out).as_posix() for p in written) == [
        "report.json",
        "report.md",
        "tables/adapters.csv",
        "tables/chains.csv",
        "tables/composition.csv",
        "tables/disulfides.csv",
    ]
    assert not (out / "tables" / "sasa.csv").exists()


def test_missing_mode_report_md_sasa_section(missing_data, tmp_path):
    write_report(missing_data, tmp_path / "out")
    text = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert "## SASA\n\n- status: missing\n- reason: " + SASA_HINT + "\n" in text
    assert text.index("## Adapters") < text.index("## SASA") < text.index("## Tables")
    assert "tables/sasa.csv" not in text


def test_missing_mode_report_json_carries_sasa_section(missing_data, tmp_path):
    write_report(missing_data, tmp_path / "out")
    parsed = json.loads((tmp_path / "out" / "report.json").read_text(encoding="utf-8"))
    assert parsed["sasa"]["status"] == "missing"
    assert parsed["sasa"]["hint"] == SASA_HINT


def test_sasa_never_enters_reconciliation_or_totals(missing_data):
    # FR-5: no SASA check is added and the C-9 literals are unchanged.
    names = [check["check"] for check in missing_data["reconciliation"]]
    assert not any("sasa" in name.lower() for name in names)
    assert missing_data["totals"]["mature_length_sum"] == 247
    assert missing_data["totals"]["cys_count_sum"] == 38
    assert missing_data["totals"]["intrachain_bonds"] == 19


def test_numpy_missing_under_biopython_classifies_sasa_missing(monkeypatch, tmp_path):
    # Test Strategy edge case: Biopython importable but NumPy absent ⇒ the
    # probe and the report classify sasa missing; six artifacts still written.
    real_import = importlib.import_module

    def fake_import(name, package=None):
        if name == "Bio" or name.startswith("Bio."):
            raise ModuleNotFoundError("No module named 'numpy'", name="numpy")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", fake_import)
    data = build_report(PANEL, REPO_ROOT)
    assert data["sasa"]["status"] == "missing"
    assert data["sasa"]["hint"] == SASA_HINT
    out = tmp_path / "out"
    written = write_report(data, out)
    assert len(written) == 6
    assert not (out / "tables" / "sasa.csv").exists()
