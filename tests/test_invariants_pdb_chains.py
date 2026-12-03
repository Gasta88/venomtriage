"""Seams L/M/N — chain reader, identity verifier, chain selector (issue-4 S1/S2).

Fixed-column parsing contract: chain sequences come from slicing the
documented PDB columns, never whitespace-split. Expected values are
independent: verbatim committed record bytes (specs/issue-4-findings.md
§2.7), the committed FASTAs + manifest offsets (DEC-e), and hand-built
record literals spelled out here. Nothing is recomputed by the module
under test.

Column map (1-based PDB columns; SEQRES): serNum 8-10, chainID 12,
numberOfResidues 14-17, residue names 20-78 (thirteen 3-char names 4
apart). Verified against the committed fixture bytes at implementation
time — see specs/issue-4-progress.md (external-docs corrections to the
spec table: numRes is line[13:17], not line[13:16]).
"""

import json
from pathlib import Path

import pytest

from venomtriage.errors import InvariantError
from venomtriage.invariants.composition import resolve_mature
from venomtriage.invariants.parsers import parse_fasta
from venomtriage.invariants.pdb_chains import (
    THREE_TO_ONE,
    map_residues,
    parse_pdb,
    select_toxin_chain,
    verify_chain_identity,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "data" / "fixtures"
PDB_DIR = FIXTURES / "pdb"
MANIFEST = FIXTURES / "manifest.json"

PANEL_ACCESSIONS = ("P60615", "P01391", "P01398", "P45639")

# findings.md §2.7 verbatim: 1ABT chain B SEQRES names
# "LYS HIS TRP VAL TYR TYR THR CYS CYS PRO ASP THR" -> literal below.
P60615_CHAIN_B = "KHWVYYTCCPDT"


# ---- test-local record builders (documented columns, literal placement) ------

def _blank():
    return [" "] * 80


def _place(line, lo, hi, value, justify="<"):
    """Write ``value`` into the 0-based half-open slice [lo, hi)."""
    line[lo:hi] = list(f"{value:{justify}{hi - lo}}")
    return line


def _seqres(seq_num, chain, names, num_res=None):
    """Build a SEQRES record: serNum cols 8-10, chainID col 12,
    numberOfResidues cols 14-17, names from col 20, 4 apart."""
    count = len(names) if num_res is None else num_res
    line = _blank()
    _place(line, 0, 6, "SEQRES")
    _place(line, 7, 10, seq_num, ">")
    _place(line, 11, 12, chain)
    _place(line, 13, 17, count, ">")
    for i, name in enumerate(names):
        _place(line, 19 + 4 * i, 22 + 4 * i, name)
    return "".join(line).rstrip()


def _atom(serial, res_name, chain, res_seq, alt_loc=" ", i_code=" "):
    """Build an ATOM record: altLoc col 17, resName 18-20, chainID 22,
    resSeq 23-26, iCode 27 (coordinates are placeholder blanks — never
    parsed)."""
    line = _blank()
    _place(line, 0, 6, "ATOM  ")
    _place(line, 6, 11, serial, ">")
    _place(line, 12, 16, "CA")
    _place(line, 16, 17, alt_loc)
    _place(line, 17, 20, res_name, ">")
    _place(line, 21, 22, chain)
    _place(line, 22, 26, res_seq, ">")
    _place(line, 26, 27, i_code)
    _place(line, 30, 38, "1.000")
    _place(line, 38, 46, "2.000")
    _place(line, 46, 54, "3.000")
    _place(line, 54, 60, "1.00")
    return "".join(line)[:66]


def _dbref(pdb_id, chain, accession, database="UNP"):
    """Build a DBREF record at the external-docs columns: idCode cols 8-11,
    chainID col 13, database cols 27-32, dbAccession cols 34-41."""
    line = _blank()
    _place(line, 0, 6, "DBREF ")
    _place(line, 7, 11, pdb_id)
    _place(line, 12, 13, chain)
    _place(line, 26, 32, database)
    _place(line, 33, 41, accession)
    return "".join(line).rstrip()


def _write(tmp_path, *lines):
    path = tmp_path / "case.pdb"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _dbref_chain_for(acc, pdb_path):
    """Test-local DBREF reader (cols per external docs: chainID col 13,
    dbAccession cols 34-41) — an independent source for the chain letter."""
    for ln in Path(pdb_path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("DBREF") and ln[33:41].strip() == acc:
            return ln[12]
    raise AssertionError(f"no DBREF names {acc} in {pdb_path}")


def _offsets():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


# ---- seam L: parse_pdb -------------------------------------------------------

def test_parse_pdb_handbuilt_fixed_columns(tmp_path):
    # Chain A: 13 names on line 1 + 5 names on line 2, seqNum 1-2, declared
    # count 18; chain B: 4 names. Expected sequence is the hand-spelled
    # one-letter literal of exactly those names.
    names_a1 = ["ILE", "VAL", "CYS", "HIS", "THR", "THR", "ALA", "THR",
                "SER", "PRO", "ILE", "SER", "ALA"]
    names_a2 = ["VAL", "THR", "CYS", "PRO", "PRO"]
    names_b = ["LYS", "HIS", "TRP", "VAL"]
    pdb = _write(
        tmp_path,
        _seqres(1, "A", names_a1, num_res=18),
        _seqres(2, "A", names_a2, num_res=18),
        _seqres(1, "B", names_b),
    )
    assert parse_pdb(pdb) == {
        "A": "IVCHTTATSPISAVTCPP",
        "B": "KHWV",
    }


def test_parse_pdb_panel_sequences_match_committed_fasta():
    # DEC-e equivalence, independent sources: committed FASTA + manifest
    # offset vs. fixed-column SEQRES of the DBREF-named chain.
    offsets = _offsets()
    for acc in PANEL_ACCESSIONS:
        pdb = PDB_DIR / f"{acc}.pdb"
        mature = resolve_mature(
            parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"), offsets[acc]
        )
        chain = _dbref_chain_for(acc, pdb)
        assert parse_pdb(pdb)[chain] == mature, acc


def test_parse_pdb_1abt_returns_both_chains():
    chains = parse_pdb(PDB_DIR / "P60615.pdb")
    assert set(chains) == {"A", "B"}
    assert chains["B"] == P60615_CHAIN_B


def test_parse_pdb_no_seqres_returns_empty_dict(tmp_path):
    # API contract: mechanical parse — no SEQRES -> {} (identity enforcement
    # belongs to verify_chain_identity/select_toxin_chain, which then raise).
    pdb = _write(
        tmp_path,
        "HEADER    TOXIN                                   01-JAN-00   TEST",
        "ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00"
        "           N",
        "HETATM  999  O   HOH A 101       1.000   1.000   1.000  1.00  0.00"
        "           O",
        "END",
    )
    assert parse_pdb(pdb) == {}


def test_parse_pdb_bad_seqnum_raises(tmp_path):
    line = list(_seqres(1, "A", ["ALA", "GLY"], num_res=2))
    line[7:10] = list(" X ")
    with pytest.raises(InvariantError, match="seqNum"):
        parse_pdb(_write(tmp_path, "".join(line).rstrip()))


def test_parse_pdb_count_mismatch_raises(tmp_path):
    # Declared numberOfResidues (18) disagrees with the names actually
    # present (13) for the chain.
    names = ["ILE", "VAL", "CYS", "HIS", "THR", "THR", "ALA", "THR",
             "SER", "PRO", "ILE", "SER", "ALA"]
    with pytest.raises(InvariantError, match="count"):
        parse_pdb(_write(tmp_path, _seqres(1, "A", names, num_res=18)))


def test_parse_pdb_conflicting_counts_raise(tmp_path):
    # Same documented count-disagreement class: two lines of one chain
    # declare different numberOfResidues.
    with pytest.raises(InvariantError, match="count"):
        parse_pdb(
            _write(
                tmp_path,
                _seqres(1, "A", ["ALA", "GLY"], num_res=2),
                _seqres(2, "A", ["SER"], num_res=3),
            )
        )


def test_parse_pdb_unknown_resname_raises(tmp_path):
    # THREE_TO_ONE whitelist: MSE (selenomethionine) is unknown.
    with pytest.raises(InvariantError, match="MSE"):
        parse_pdb(_write(tmp_path, _seqres(1, "A", ["ALA", "MSE", "GLY"])))


def test_parse_pdb_nonmonotonic_seqnum_raises(tmp_path):
    with pytest.raises(InvariantError, match="seqNum"):
        parse_pdb(
            _write(
                tmp_path,
                _seqres(2, "A", ["ALA", "GLY"], num_res=3),
                _seqres(1, "A", ["SER"], num_res=3),
            )
        )


def test_parse_pdb_seqres_max_width_line(tmp_path):
    # Format boundary: exactly 13 names fill cols 20-78; all 13 captured,
    # trailing blanks ignored.
    names = ["ALA", "ARG", "ASN", "ASP", "CYS", "GLN", "GLU", "GLY", "HIS",
             "ILE", "LEU", "LYS", "MET"]
    pdb = _write(tmp_path, _seqres(1, "A", names) + "        ")
    assert parse_pdb(pdb) == {"A": "ARNDCQEGHILKM"}


def test_three_to_one_table_covers_twenty_canonical():
    # Same 20-entry table as tests/test_fixtures.py (findings §2.16);
    # anything else (MSE/UNK/...) is unknown by construction.
    assert len(THREE_TO_ONE) == 20
    assert sorted(THREE_TO_ONE.values()) == sorted("ACDEFGHIKLMNPQRSTVWY")


# ---- seam M: verify_chain_identity (strict equality, DEC-h) ------------------

def _mature(acc):
    """Independent mature-chain source: committed FASTA + manifest offset."""
    return resolve_mature(
        parse_fasta(FIXTURES / "fasta" / f"{acc}.fasta"), _offsets()[acc]
    )


def test_verify_chain_identity_equal_returns_none():
    # 36-char chlorotoxin mature literal, read from the committed FASTA.
    mature = _mature("P45639")
    assert len(mature) == 36
    assert verify_chain_identity(mature, mature) is None


def test_verify_chain_identity_single_substitution_raises():
    # Hand-built literals: divergence at 0-based index 4 (D -> X).
    with pytest.raises(InvariantError, match="index 4"):
        verify_chain_identity("ABCDEF", "ABCDXF")


def test_verify_chain_identity_length_mismatch_raises():
    # DEC-h: a partial chain is not identity — both directions.
    mature = _mature("P45639")
    with pytest.raises(InvariantError, match="pdb len 37 vs mature len 36"):
        verify_chain_identity(mature + "A", mature)
    with pytest.raises(InvariantError, match="pdb len 36 vs mature len 37"):
        verify_chain_identity(mature, mature + "A")


def test_verify_chain_identity_wrong_toxin_raises():
    # Two independent committed FASTAs: chlorotoxin is not α-bungarotoxin.
    with pytest.raises(InvariantError, match="identity mismatch"):
        verify_chain_identity(_mature("P45639"), _mature("P60615"))


def test_verify_chain_identity_empty_pdb_seq_raises():
    with pytest.raises(InvariantError, match="empty PDB chain sequence"):
        verify_chain_identity("", _mature("P45639"))


def test_verify_chain_identity_empty_mature_raises():
    with pytest.raises(InvariantError, match="empty mature sequence"):
        verify_chain_identity("ABC", "")


def test_verify_chain_identity_lowercase_raises():
    # No normalization: inputs arrive uppercase from parse_pdb/resolve_mature.
    mature = _mature("P45639")
    with pytest.raises(InvariantError, match="index 0"):
        verify_chain_identity(mature.lower(), mature)


def test_verify_chain_identity_bool_length_only_difference():
    # Off-by-one guard at the identity level: length diagnostic named.
    mature = _mature("P45639")
    with pytest.raises(InvariantError, match="pdb len 35 vs mature len 36"):
        verify_chain_identity(mature[:-1], mature)


# ---- seam N: select_toxin_chain ---------------------------------------------

def test_select_toxin_chain_panel_fixtures_pick_A():
    # Chain letters come from DBREF read test-local (never from the module);
    # the selector must reach "A" by sequence match alone. Finding (DEC-d):
    # 1KBA/P01398 has *two* chains whose SEQRES equal the mature chain and
    # whose DBREF rows both name P01398, so it resolves to the first-listed
    # chain "A" rather than raising an ambiguity.
    for acc in PANEL_ACCESSIONS:
        assert select_toxin_chain(PDB_DIR / f"{acc}.pdb", _mature(acc)) == "A", acc


def test_select_toxin_chain_cross_toxin_raises():
    # Offline 1YI7-class proxy: two committed fixtures, wrong pairing.
    with pytest.raises(InvariantError, match="no chain"):
        select_toxin_chain(PDB_DIR / "P45639.pdb", _mature("P60615"))


def test_select_toxin_chain_never_picks_partner_chain():
    # FR-8 mechanism proven offline on 1ABT: the toxin resolves to A, and the
    # co-crystallized P02710 partner resolves to B when *its* sequence is the
    # input — selection follows sequence, never a "toxin letter" assumption.
    pdb = PDB_DIR / "P60615.pdb"
    assert select_toxin_chain(pdb, _mature("P60615")) == "A"
    assert select_toxin_chain(pdb, P60615_CHAIN_B) == "B"


def test_select_toxin_chain_ambiguous_raises(tmp_path):
    # Two chains with identical SEQRES and no DBREF naming one accession
    # for both: the match is ambiguous, so identity is not established.
    names = ["ALA", "GLY", "SER", "CYS"]
    pdb = _write(
        tmp_path,
        _seqres(1, "A", names),
        _seqres(1, "Z", names),
    )
    with pytest.raises(InvariantError, match="ambiguous"):
        select_toxin_chain(pdb, "AGSC")


def test_select_toxin_chain_same_accession_multimer_picks_first(tmp_path):
    # DEC-d carve-out (spec §select_toxin_chain): a symmetric multimer whose
    # colliding chains' DBREF records name the *same* accession resolves to
    # the first-listed chain — logged as a finding, never silently.
    names = ["ALA", "GLY", "SER", "CYS"]
    pdb = _write(
        tmp_path,
        _seqres(1, "A", names),
        _seqres(1, "Z", names),
        _dbref("T001", "A", "P00001"),
        _dbref("T001", "Z", "P00001"),
    )
    assert select_toxin_chain(pdb, "AGSC") == "A"


def test_select_toxin_chain_empty_mature_raises(tmp_path):
    # Caller error, same message as seam M: nothing can match an empty chain.
    with pytest.raises(InvariantError, match="empty mature sequence"):
        select_toxin_chain(PDB_DIR / "P60615.pdb", "")


def test_select_toxin_chain_empty_parse_raises(tmp_path):
    # API contract composition: no SEQRES -> InvariantError, not KeyError.
    pdb = _write(tmp_path, "HEADER    TOXIN", "END")
    with pytest.raises(InvariantError, match="no chain"):
        select_toxin_chain(pdb, "ACDEFG")


# ---- seam O: map_residues happy path ----------------------------------------

def _test_local_atom_resseqs(path, chain):
    """{resSeq: resName} for one chain from a test-local ATOM scan — the
    independent source for the expected numbering (repo convention §2.16)."""
    residues = {}
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if ln.startswith("ATOM") and ln[21] == chain and ln[16] in (" ", "A"):
            residues.setdefault(int(ln[22:26]), ln[17:20])
    return residues


def test_map_residues_panel_identity_numbering():
    # seqres_first is 1 in all four committed fixtures (findings §2.7), so
    # the DEC-i bridge is the identity map; keys come from the test-local
    # ATOM scan of the committed bytes, never from map_residues.
    for acc in PANEL_ACCESSIONS:
        pdb = PDB_DIR / f"{acc}.pdb"
        mature = _mature(acc)
        result = map_residues(pdb, mature)
        residues = _test_local_atom_resseqs(pdb, "A")
        assert result.chain == "A", acc
        assert result.numbering == {r: r for r in residues}, acc
        assert set(result.numbering) | set(result.unresolved) == set(
            range(1, len(mature) + 1)
        ), acc
        assert set(result.numbering.values()).isdisjoint(result.unresolved), acc


def test_map_residues_panel_residue_identities_match_mature():
    # AC-6 subset clause proven positively on committed bytes: every mapped
    # position carries the residue the mature chain says it does.
    for acc in PANEL_ACCESSIONS:
        pdb = PDB_DIR / f"{acc}.pdb"
        mature = _mature(acc)
        residues = _test_local_atom_resseqs(pdb, "A")
        result = map_residues(pdb, mature)
        for res_seq, pos in result.numbering.items():
            assert THREE_TO_ONE[residues[res_seq]] == mature[pos - 1], (
                acc, res_seq, pos
            )


def test_map_residues_offset_numbering_handbuilt(tmp_path):
    # DEC-i convention-agnostic bridge: SEQRES anchored at 22 (UNP-style
    # numbering in a complex) maps resSeq 22-24 to mature 1-3.
    pdb = _write(
        tmp_path,
        _seqres(22, "A", ["ALA", "GLY", "SER"], num_res=3),
        _atom(1, "ALA", "A", 22),
        _atom(2, "GLY", "A", 23),
        _atom(3, "SER", "A", 24),
    )
    result = map_residues(pdb, "AGS")
    assert result.chain == "A"
    assert result.numbering == {22: 1, 23: 2, 24: 3}
    assert result.unresolved == ()


def test_map_residues_maps_the_selected_chain_not_the_first_letter(tmp_path):
    # Identity first, always: the mature input matches chain Z, so the
    # mapping covers Z's residues and A's decoy residues are never touched.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["TRP", "TRP", "TRP"], num_res=3),
        _seqres(1, "Z", ["ALA", "GLY", "SER"], num_res=3),
        _atom(1, "TRP", "A", 1),
        _atom(2, "ALA", "Z", 1),
        _atom(3, "GLY", "Z", 2),
        _atom(4, "SER", "Z", 3),
    )
    result = map_residues(pdb, "AGS")
    assert result.chain == "Z"
    assert result.numbering == {1: 1, 2: 2, 3: 3}
    assert result.unresolved == ()


def test_residue_map_is_a_named_tuple_with_documented_fields():
    # API surface (README invariant layer): chain / numbering / unresolved.
    result = map_residues(PDB_DIR / "P45639.pdb", _mature("P45639"))
    assert result._fields == ("chain", "numbering", "unresolved")
    assert isinstance(result.chain, str)
    assert isinstance(result.numbering, dict)
    assert isinstance(result.unresolved, tuple)


# ---- seam O: map_residues guards (AC-6 / FR-10 / API contract) --------------

def _ala_gly_ser_file(tmp_path, atom_lines, seqres_first=1, mature="AGS"):
    """SEQRES for chain A (mature) + the supplied ATOM lines."""
    names = ["ALA", "GLY", "SER"]
    return _write(
        tmp_path,
        _seqres(seqres_first, "A", names, num_res=3),
        *atom_lines,
    )


def test_map_residues_contradiction_raises(tmp_path):
    # AC-6: resolved residue identity contradicts the mature chain at the
    # mapped position (SEQRES/mature say ALA at 1, ATOM says GLY there).
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "GLY", "A", 1), _atom(2, "GLY", "A", 2), _atom(3, "SER", "A", 3)],
    )
    with pytest.raises(InvariantError, match="contradicts mature position 1"):
        map_residues(pdb, "AGS")


def test_map_residues_out_of_range_raises(tmp_path):
    # AC-6 subset clause: resSeq beyond the SEQRES span maps past the mature
    # chain end.
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "ALA", "A", 1), _atom(2, "GLY", "A", 9)],
    )
    with pytest.raises(InvariantError, match="outside the mature chain"):
        map_residues(pdb, "AGS")


def test_map_residues_negative_offset_out_of_range_raises(tmp_path):
    # The other side of the range guard: resSeq below seqres_first.
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "ALA", "A", 0), _atom(2, "GLY", "A", 1), _atom(3, "SER", "A", 2)],
    )
    with pytest.raises(InvariantError, match="outside the mature chain"):
        map_residues(pdb, "AGS")


def test_map_residues_seqres_atom_numbering_conflict_raises(tmp_path):
    # Real-data proof that the bridge is *verified*, never assumed: 1ABT
    # chain B's SEQRES starts at serNum 1 while its ATOM records are numbered
    # 75-80 (findings §2.7), so the DEC-i bridge lands far outside the 12-
    # residue mature chain and must raise instead of mis-mapping.
    with pytest.raises(InvariantError, match="outside the mature chain"):
        map_residues(PDB_DIR / "P60615.pdb", P60615_CHAIN_B)


def test_map_residues_unresolved_gaps(tmp_path):
    # Interior gaps are reported, not renumbered (DEC-f).
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER", "CYS", "THR", "VAL"], num_res=6),
        _atom(1, "ALA", "A", 1),
        _atom(2, "GLY", "A", 2),
        _atom(3, "THR", "A", 5),
        _atom(4, "VAL", "A", 6),
    )
    result = map_residues(pdb, "AGSCTV")
    assert result.numbering == {1: 1, 2: 2, 5: 5, 6: 6}
    assert result.unresolved == (3, 4)


def test_map_residues_terminal_gap(tmp_path):
    # Tail reporting: mature 6, ATOM 1-4 -> positions 5 and 6 unresolved.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER", "CYS", "THR", "VAL"], num_res=6),
        *[_atom(i + 1, n, "A", i + 1)
          for i, n in enumerate(["ALA", "GLY", "SER", "CYS"])],
    )
    assert map_residues(pdb, "AGSCTV").unresolved == (5, 6)


def test_map_residues_first_residue_unresolved(tmp_path):
    # Head boundary: ATOM 2-6 -> position 1 unresolved.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER", "CYS", "THR", "VAL"], num_res=6),
        *[_atom(i + 1, n, "A", i + 2)
          for i, n in enumerate(["GLY", "SER", "CYS", "THR", "VAL"])],
    )
    assert map_residues(pdb, "AGSCTV").unresolved == (1,)


def test_map_residues_zero_atom_reports_all_unresolved(tmp_path):
    # Goal "report unresolved positions": absence is not a contradiction.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        "TER",
        "END",
    )
    result = map_residues(pdb, "AGS")
    assert result.chain == "A"
    assert result.numbering == {}
    assert result.unresolved == (1, 2, 3)


def test_map_residues_multimodel_dedupes(tmp_path):
    # FR-10 (issue-3 C-6 precedent): identical repeats across models are one
    # entry per resSeq, never double-counted.
    atoms = [_atom(i + 1, n, "A", i + 1) for i, n in enumerate(["ALA", "GLY", "SER"])]
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        "MODEL        1",
        *atoms,
        "ENDMDL",
        "MODEL        2",
        *atoms,
        "ENDMDL",
    )
    result = map_residues(pdb, "AGS")
    assert result.numbering == {1: 1, 2: 2, 3: 3}
    assert result.unresolved == ()


def test_map_residues_cross_model_conflict_raises(tmp_path):
    # Same resSeq, different residue across models is a data contradiction.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        "MODEL        1",
        _atom(1, "ALA", "A", 1),
        "ENDMDL",
        "MODEL        2",
        _atom(2, "SER", "A", 1),
        "ENDMDL",
    )
    with pytest.raises(InvariantError, match="conflicting residues"):
        map_residues(pdb, "AGS")


def test_map_residues_skips_altloc_b(tmp_path):
    # First-alternate convention: altLoc 'A' wins, 'B' is ignored entirely.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        _atom(1, "ALA", "A", 1),
        _atom(2, "GLY", "A", 2, alt_loc=" "),
        _atom(3, "GLY", "A", 2, alt_loc="A"),
        _atom(4, "THR", "A", 2, alt_loc="B"),
        _atom(5, "SER", "A", 3),
    )
    result = map_residues(pdb, "AGS")
    assert result.numbering == {1: 1, 2: 2, 3: 3}
    assert result.unresolved == ()


def test_map_residues_insertion_code_raises(tmp_path):
    # Refuse, never guess: an iCode breaks the arithmetic bridge.
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "ALA", "A", 1), _atom(2, "GLY", "A", 5, i_code="A")],
    )
    with pytest.raises(InvariantError, match="insertion code"):
        map_residues(pdb, "AGS")


def test_map_residues_unknown_resname_raises(tmp_path):
    # THREE_TO_ONE whitelist applies to ATOM records too.
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "MSE", "A", 1), _atom(2, "GLY", "A", 2)],
    )
    with pytest.raises(InvariantError, match="MSE"):
        map_residues(pdb, "AGS")


def test_map_residues_nonnumeric_resseq_raises(tmp_path):
    pdb = _ala_gly_ser_file(
        tmp_path,
        [_atom(1, "ALA", "A", 1), "ATOM      2  CA  GLY A  X " + " " * 29],
    )
    with pytest.raises(InvariantError, match="non-numeric resSeq"):
        map_residues(pdb, "AGS")


def test_map_residues_truncated_atom_record_raises(tmp_path):
    # FR-9: a malformed record is an InvariantError, never a bare IndexError.
    pdb = _ala_gly_ser_file(tmp_path, ["ATOM      1  CA  ALA A"])
    with pytest.raises(InvariantError, match="truncated"):
        map_residues(pdb, "AGS")


def test_map_residues_hetatm_ignored(tmp_path):
    # Out-of-scope boundary: HETATM ligands/waters are never parsed.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        "HETATM  901  C01 LIG A 201       1.000   2.000   3.000  1.00 20.00"
        "           C",
        _atom(1, "ALA", "A", 1),
        "HETATM  902  O   HOH A   1       4.000   5.000   6.000  1.00 30.00"
        "           O",
        _atom(2, "GLY", "A", 2),
        _atom(3, "SER", "A", 3),
        "HETATM  903  O   HOH A 202       7.000   8.000   9.000  1.00 30.00"
        "           O",
    )
    result = map_residues(pdb, "AGS")
    assert result.numbering == {1: 1, 2: 2, 3: 3}
    assert result.unresolved == ()


def test_map_residues_numbering_ordered_by_resseq(tmp_path):
    # Determinism NFR: no iteration-order dependence — numbering is ordered
    # by resSeq even when ATOM records arrive out of order.
    pdb = _write(
        tmp_path,
        _seqres(1, "A", ["ALA", "GLY", "SER"], num_res=3),
        _atom(1, "SER", "A", 3),
        _atom(2, "ALA", "A", 1),
        _atom(3, "GLY", "A", 2),
    )
    assert list(map_residues(pdb, "AGS").numbering) == [1, 2, 3]
