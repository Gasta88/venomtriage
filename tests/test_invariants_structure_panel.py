"""Seam P — structure-fixture panel tests (issue-4 S3/S4/S7).

Committed non-panel structure fixtures (DEC-j placement) driven end-to-end
through the chain reader/selector/mapper:

* ``2QC1.pdb`` — alpha-bungarotoxin bound to the mouse AChR alpha-subunit.
  Fetch-time finding (DEC-k, specs/issue-4-progress.md): its toxin chain A
  is UniProt **P60616** "Alpha-bungarotoxin isoform V31" — 74 residues
  differing from the panel's P60615 mature chain at exactly one position
  (mature position 31: P60615 'A', 2QC1 'V'). DEC-h strict equality is
  therefore *not* relaxed; AC-4 is proven with the correct mature chain
  (committed ``P60616.fasta``) and the P60615-vs-2QC1 rejection is itself
  a permanent strict-identity test.
* ``1YI7.pdb`` — permanent wrong-PDB negative (AC-3): *Clostridium
  acetobutylicum* beta-D-xylosidase (UniProt Q97DM1) with MSE residues.

Expected values are independent: recomputed SHA256 over the committed
bytes, test-local whitespace-split SEQRES reads (findings §2.16), test-local
DBREF column slices, and the committed FASTAs + manifest offsets.
"""

import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.composition import resolve_mature
from venomtriage.invariants.parsers import parse_fasta
from venomtriage.invariants.pdb_chains import (
    map_residues,
    parse_pdb,
    select_toxin_chain,
    verify_chain_identity,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PDB_DIR = FIXTURES / "pdb"
STRUCT_DIR = FIXTURES / "structures"
MANIFEST = FIXTURES / "manifest.json"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# findings.md §2.16 test-side table: unknown codes (MSE, UNK, …) become X so
# a test-local read can describe a fixture without the module under test.
THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
}

# DEC-k fetch-time evidence, logged in specs/issue-4-progress.md.
P60615_TO_P60616_DIVERGENCE = (31, "A", "V")
PANEL_MATURE_LEN = 74

# 2QC1 mature-boundary source: UniProt P60616 FT SIGNAL 1..21 / CHAIN 22..95
# (the same 0-indexed offset 21 as P60615, DEC-e convention).
P60616_OFFSET = 21

# P60616 mature chain, verbatim from the fetched UniProt FASTA (independent
# literal for the boundary gate below).
P60616_MATURE = (
    "IVCHTTATSPISAVTCPPGENLCYRKMWCDVFCSSRGKV"
    "VELGCAATCPSKKPYEEVTCCSTDKCNPHPKQRPG"
)


def _manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _structures():
    return _manifest()["structures"]


def _is_iso_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def _test_local_seqres(path):
    """{chain: one-letter sequence} from SEQRES via whitespace split —
    independent of the module under test; unknown codes map to X."""
    seq = {}
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("SEQRES"):
            fields = ln.split()
            seq.setdefault(fields[2], []).extend(
                THREE_TO_ONE.get(r, "X") for r in fields[4:]
            )
    return {chain: "".join(names) for chain, names in seq.items()}


def _test_local_dbrefs(path):
    """{chain: (database, accession)} from DBREF at the external-docs
    columns (chainID col 13, database cols 27-32, dbAccession cols 34-41)."""
    out = {}
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("DBREF"):
            out[ln[12]] = (ln[26:32].strip(), ln[33:41].strip())
    return out


def _panel_mature(acc):
    return resolve_mature(
        parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"),
        {e["accession"]: e["pdb"]["pdb_to_unp_offset"]
         for e in _manifest()["fixtures"]}[acc],
    )


def _p60616_mature():
    return resolve_mature(
        parse_fasta(STRUCT_DIR / "P60616.fasta"), P60616_OFFSET
    )


# ---- S3: structures-manifest provenance (seam P, DEC-a field shape) ----------

def test_structures_array_present_and_auditable():
    records = _structures()
    assert {r["path"] for r in records} == {
        "data/fixtures/structures/2QC1.pdb",
        "data/fixtures/structures/1YI7.pdb",
        "data/fixtures/structures/P60616.fasta",
    }


@pytest.mark.parametrize("name", ["2QC1.pdb", "1YI7.pdb", "P60616.fasta"])
def test_structures_manifest_provenance(name):
    # DEC-a provenance shape: file exists, sha256 recomputed over the exact
    # committed bytes, source_url names the entry, ISO retrieval date.
    rec = next(r for r in _structures() if Path(r["path"]).name == name)
    path = REPO_ROOT / rec["path"]
    assert path.is_file(), rec["path"]
    assert path.parent == STRUCT_DIR, (
        "DEC-j: structure fixtures live outside the data/fixtures/pdb glob"
    )
    assert hashlib.sha256(path.read_bytes()).hexdigest() == rec["sha256"], name
    assert SHA256_RE.match(rec["sha256"]), name
    assert rec["source_url"].startswith("https://"), name
    assert _is_iso_date(rec["retrieved"]), name
    assert rec["purpose"], name
    identity = rec.get("pdb_id") or rec.get("accession")
    assert identity and identity in rec["source_url"], name


def test_structures_records_carry_kind():
    # pdb records name a pdb_id, fasta records name an accession (DEC-j shape).
    for rec in _structures():
        assert rec["kind"] in ("pdb", "fasta"), rec
        if rec["kind"] == "pdb":
            assert Path(rec["path"]).suffix == ".pdb"
            assert rec["pdb_id"] and "accession" not in rec
        else:
            assert Path(rec["path"]).suffix == ".fasta"
            assert rec["accession"] and "pdb_id" not in rec


def test_structures_additive_to_manifest():
    # DEC-j/R-6 guard: the panel contract is untouched by the new array.
    m = _manifest()
    assert m["schema_version"] == "1"
    assert len(m["fixtures"]) == 4
    assert len(m["annotations"]) == 1


def test_structure_fixtures_are_real_pdb_files():
    # issue-1 precedent (test_pdb_files_nonempty_with_atom_records): a
    # legacy .pdb must be real bytes, not an error page.
    for rec in _structures():
        if rec["kind"] != "pdb":
            continue
        lines = (REPO_ROOT / rec["path"]).read_text(encoding="utf-8").splitlines()
        assert lines[0].startswith(("HEADER", "COMPND")), rec["path"]
        assert any(ln.startswith("ATOM") for ln in lines), rec["path"]


# ---- S3: verify-on-fetch data checks (independent of the module) -------------

def test_2qc1_toxin_chain_is_p60616_not_p60615():
    # DEC-k evidence, read test-local: chain A == P60616 mature exactly;
    # against the panel P60615 mature the divergence is the single A31V swap.
    seqres = _test_local_seqres(STRUCT_DIR / "2QC1.pdb")
    p60616 = _p60616_mature()
    p60615 = _panel_mature("P60615")
    assert seqres["A"] == p60616
    assert len(p60615) == len(p60616) == PANEL_MATURE_LEN
    diffs = [
        (i + 1, a, b)
        for i, (a, b) in enumerate(zip(p60615, p60616)) if a != b
    ]
    assert diffs == [P60615_TO_P60616_DIVERGENCE]
    # DBREF cross-check only (never an identity input, DEC-h).
    dbrefs = _test_local_dbrefs(STRUCT_DIR / "2QC1.pdb")
    assert dbrefs["A"] == ("UNP", "P60616")
    assert dbrefs["B"] == ("UNP", "P04756")


def test_p60616_mature_boundary_matches_uniprot_annotation():
    # DEC-e-style gate for the new accession: the committed precursor is 95
    # residues and precursor[21:] equals the verbatim mature literal.
    precursor = parse_fasta(STRUCT_DIR / "P60616.fasta")
    assert len(precursor) == 95
    assert _p60616_mature() == P60616_MATURE


def test_1yi7_is_a_clostridium_xylosidase_not_a_bungarotoxin():
    # AC-3 evidence, read test-local: four 542-residue chains (MSE -> X),
    # none equal to the P60615 mature chain; every DBREF names Q97DM1.
    seqres = _test_local_seqres(STRUCT_DIR / "1YI7.pdb")
    mature = _panel_mature("P60615")
    assert set(seqres) == {"A", "B", "C", "D"}
    assert all(len(s) == 542 for s in seqres.values())
    assert all(s != mature for s in seqres.values())
    assert "X" in seqres["A"], "expected MSE (selenomethionine) in 1YI7"
    assert all(
        v == ("UNP", "Q97DM1")
        for v in _test_local_dbrefs(STRUCT_DIR / "1YI7.pdb").values()
    )


# ---- S4: permanent negatives + complex selection (AC-3/AC-4, seam P) ---------

def test_1yi7_wrong_pdb_triggers_invariant_error():
    # AC-3 / FR-7 permanent regression: the *Clostridium* xylosidase must
    # never pass for the P60615 toxin — through selection *and* mapping. Its
    # real raise path is the unknown-residue guard (1YI7 SEQRES carries MSE);
    # the "no chain matches" guard is proven offline at seam N.
    mature = _panel_mature("P60615")
    wrong = STRUCT_DIR / "1YI7.pdb"
    with pytest.raises(InvariantError):
        select_toxin_chain(wrong, mature)
    with pytest.raises(InvariantError):
        map_residues(wrong, mature)


def test_1yi7_rejection_names_the_offending_record():
    # Determinism/auditability NFR: the raise message names the record.
    with pytest.raises(InvariantError, match="MSE"):
        select_toxin_chain(STRUCT_DIR / "1YI7.pdb", _panel_mature("P60615"))


def test_2qc1_selection_resolves_toxin_chain():
    # AC-4 / FR-8: inside the AChR complex the sequence match lands on the
    # toxin chain — the letter recorded at S3 fetch time is "A".
    assert select_toxin_chain(STRUCT_DIR / "2QC1.pdb", _p60616_mature()) == "A"


def test_2qc1_selection_never_picks_the_achr_subunit_chain():
    # The co-crystallized mouse AChR alpha-subunit (P04756, 212 residues)
    # is not the toxin: it can never be returned for the toxin sequence.
    seqres = _test_local_seqres(STRUCT_DIR / "2QC1.pdb")
    assert len(seqres["B"]) == 212
    assert seqres["B"] != _p60616_mature()
    assert select_toxin_chain(STRUCT_DIR / "2QC1.pdb", _p60616_mature()) != "B"


def test_2qc1_selection_is_sequence_driven_not_letter_driven():
    # Feeding the *subunit* sequence resolves to "B" — proof the selector
    # scans sequences instead of assuming "the toxin is chain A".
    seqres = _test_local_seqres(STRUCT_DIR / "2QC1.pdb")
    assert select_toxin_chain(STRUCT_DIR / "2QC1.pdb", seqres["B"]) == "B"


def test_2qc1_rejects_the_panel_p60615_mature_chain():
    # DEC-k permanent strict-identity test: 2QC1's toxin is the V31 isoform
    # (single A31V), so the panel mature chain is not established by
    # sequence match — despite the entry title "BOUND TO ALPHA-BUNGAROTOXIN".
    with pytest.raises(InvariantError, match="no chain"):
        select_toxin_chain(STRUCT_DIR / "2QC1.pdb", _panel_mature("P60615"))


def test_2qc1_dbref_crosscheck_matches_selection():
    # Cross-check only: the chain found by sequence match is the one DBREF
    # names for P60616 (annotation agrees with, and never produced, the
    # identity decision).
    chain = select_toxin_chain(STRUCT_DIR / "2QC1.pdb", _p60616_mature())
    assert _test_local_dbrefs(STRUCT_DIR / "2QC1.pdb")[chain] == ("UNP", "P60616")


# ---- S7: complex mapping + end-to-end pipeline + gate (seams P/Q) -----------

def _test_local_atom_residues(path, chain):
    """{resSeq: one-letter} for one chain (test-local ATOM scan, X for
    unknown names) — the independent source for the expected mapping."""
    residues = {}
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("ATOM") and ln[21] == chain and ln[16] in (" ", "A"):
            residues.setdefault(int(ln[22:26]), THREE_TO_ONE.get(ln[17:20], "X"))
    return residues


def test_2qc1_map_residues_subset_and_unresolved():
    # AC-5/AC-6 inside a real complex: every mapped position is in range and
    # carries the residue the mature chain says, numbering + unresolved
    # partition 1..74 exactly once, and no AChR-subunit residue leaks in.
    pdb = STRUCT_DIR / "2QC1.pdb"
    mature = _p60616_mature()
    result = map_residues(pdb, mature)
    residues = _test_local_atom_residues(pdb, "A")
    assert result.chain == "A"
    assert set(result.numbering) == set(residues)
    assert all(1 <= pos <= PANEL_MATURE_LEN for pos in result.numbering.values())
    for res_seq, pos in result.numbering.items():
        assert residues[res_seq] == mature[pos - 1], res_seq
    assert set(result.numbering.values()) | set(result.unresolved) == set(
        range(1, PANEL_MATURE_LEN + 1)
    )
    assert set(result.numbering.values()).isdisjoint(result.unresolved)
    # 2QC1 chain A is fully modelled (1..74): nothing is reported unresolved.
    assert result.unresolved == ()
    # The subunit chain contributes no residue to the toxin mapping. PDB
    # resSeq is per-chain, so chain B reuses numbers 1..74 — a key-set
    # disjointness check would be meaningless (they overlap by construction).
    # The real invariant is residue *identity*: wherever chain A (toxin) and
    # chain B (AChR subunit) disagree at a shared resSeq, the residue the
    # mapping resolved is A's, never B's — the subunit never leaks in.
    subunit = _test_local_atom_residues(pdb, "B")
    divergent = [r for r in result.numbering if subunit.get(r) != residues[r]]
    assert divergent, "expected chains A and B to diverge somewhere in 1..74"
    for res_seq in divergent:
        pos = result.numbering[res_seq]
        assert mature[pos - 1] == residues[res_seq]   # toxin residue mapped
        assert mature[pos - 1] != subunit[res_seq]    # subunit residue never used


def test_panel_fixtures_pass_structure_invariants():
    # Seam P regression posture (mirrors issue-2 AC-7): every committed panel
    # PDB drives select -> verify -> map with no raise. Identity is proven by
    # sequence match alone; the chain letter DBREF names is a cross-check,
    # never an input (DEC-h).
    for acc in ("P60615", "P01391", "P01398", "P45639"):
        pdb = PDB_DIR / f"{acc}.pdb"
        mature = _panel_mature(acc)
        chain = select_toxin_chain(pdb, mature)
        verify_chain_identity(parse_pdb(pdb)[chain], mature)  # None, or raises
        result = map_residues(pdb, mature)
        assert result.chain == chain, acc
        assert set(result.numbering.values()) | set(result.unresolved) == set(
            range(1, len(mature) + 1)
        ), acc


def test_full_structure_invariant_pipeline():
    # E2E (seams P -> L -> N -> O): panel.tsv rows drive the whole chain —
    # mature resolution, identity selection, residue mapping.
    rows = [
        line.split("\t")
        for line in (FIXTURES / "panel.tsv").read_text(encoding="utf-8").splitlines()[1:]
        if line.strip()
    ]
    assert len(rows) == 4
    for accession, _name, _organism, fasta_path, pdb_path in rows:
        mature = resolve_mature(
            parse_fasta(REPO_ROOT / fasta_path),
            {e["accession"]: e["pdb"]["pdb_to_unp_offset"]
             for e in _manifest()["fixtures"]}[accession],
        )
        pdb = REPO_ROOT / pdb_path
        chain = select_toxin_chain(pdb, mature)
        result = map_residues(pdb, mature)
        residues = _test_local_atom_residues(pdb, chain)
        # Partition: numbering + unresolved cover 1..len exactly once.
        positions = set(result.numbering.values()) | set(result.unresolved)
        assert positions == set(range(1, len(mature) + 1)), accession
        assert set(result.numbering.values()).isdisjoint(result.unresolved)
        # Identity: mature[pos-1] == the ATOM residue at the mapped resSeq.
        for res_seq, pos in result.numbering.items():
            assert mature[pos - 1] == residues[res_seq], (accession, res_seq)


def test_make_ci_green():
    # Seam Q: the gate CI runs (`make ci` = pytest tests/ + compileall).
    # compileall is executed directly; the pytest half is this very run, so
    # only collection of the two new suites is asserted here (no recursion).
    compile_all = subprocess.run(
        [sys.executable, "-m", "compileall", "-q", "src", "tests"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert compile_all.returncode == 0, compile_all.stderr
    collected = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q",
         "tests/test_invariants_pdb_chains.py",
         "tests/test_invariants_structure_panel.py"],
        cwd=REPO_ROOT, capture_output=True, text=True,
    )
    assert collected.returncode == 0, collected.stdout + collected.stderr
    assert "tests/test_invariants_pdb_chains.py" in collected.stdout
    assert "tests/test_invariants_structure_panel.py" in collected.stdout
