"""PDB chain identity & residue mapping invariants (issue-4).

Stdlib fixed-column parsing of SEQRES/ATOM/DBREF records. Chain identity
is established by sequence match, never assumed by chain letter or PDB ID
(DEC-h). Coordinates are located but never interpreted (no distances/
occupancy/geometry — SASA and structure metrics are out of scope). No
network, no third-party parsers (Constraints; issue-3's ``pdb_records``
module deliberately never parses ATOM, so this reader lives apart).

Fixed-column field map (1-based PDB columns, wwPDB File Format v3.3,
verified against the committed fixture bytes — see
specs/issue-4-progress.md):

============  =====================  ==========================
Record        Field                  Slice (0-based)
============  =====================  ==========================
SEQRES        serNum 8-10            ``line[7:10]``
SEQRES        chainID 12             ``line[11]``
SEQRES        numberOfResidues 14-17 ``line[13:17]``
SEQRES        names 20-78            ``line[19:78]``, 4 apart
ATOM          altLoc 17              ``line[16]``
ATOM          resName 18-20          ``line[17:20]``
ATOM          chainID 22             ``line[21]``
ATOM          resSeq 23-26           ``line[22:26]``
ATOM          iCode 27               ``line[26]``
DBREF         chainID 13             ``line[12]``
DBREF         database 27-32         ``line[26:32]``
DBREF         dbAccession 34-41      ``line[33:41]``
============  =====================  ==========================
"""

from pathlib import Path
from typing import NamedTuple

from venomtriage.errors import InvariantError

# PDB three-letter residue names -> one-letter codes: the 20 canonical
# residues (same table as tests/test_fixtures.py, findings §2.16).
# Anything else (MSE, UNK, AOX, …) is unknown and breaches the invariant.
THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C",
    "GLN": "Q", "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I",
    "LEU": "L", "LYS": "K", "MET": "M", "PHE": "F", "PRO": "P",
    "SER": "S", "THR": "T", "TRP": "W", "TYR": "Y", "VAL": "V",
}

_EMPTY_PDB_SEQ = "empty PDB chain sequence cannot confirm identity"
_EMPTY_MATURE_SEQ = (
    "empty mature sequence: no PDB chain can match it (caller error)"
)

# SEQRES carries at most thirteen 3-char names, 4 columns apart, from col 20.
_SEQRES_NAME_SLOTS = 13
_SEQRES_NAME_START = 19

# First-alternate convention: altLoc blank or 'A' is used, anything else
# ('B', 'C', …) is skipped.
_ACCEPTED_ALTLOCS = (" ", "A")


class ResidueMap(NamedTuple):
    """Explicit residue numbering bridge returned by :func:`map_residues`.

    ``chain`` is the PDB chain letter established by sequence match, never
    assumed. ``numbering`` maps each resolved ATOM ``resSeq`` to its 1-based
    mature position, ordered by ``resSeq``. ``unresolved`` lists the mature
    positions with no resolved residue, ascending — reported, never repaired
    (Goal "report unresolved positions"; DEC-f flags-never-repair).
    """

    chain: str
    numbering: dict
    unresolved: tuple


def _parse_seqres_int(field, line, label):
    """Return ``int(field)`` or raise ``InvariantError`` naming the record."""
    if not field.strip() or not field.strip().lstrip("-").isdigit():
        raise InvariantError(
            f"SEQRES record has a non-numeric {label} {field!r}: {line!r}"
        )
    return int(field)


def _seqres_names(line):
    """Return the three-letter names in the SEQRES name block (cols 20-78).

    Slots are 4 columns apart; a blank slot ends the line, and a name that
    is not in :data:`THREE_TO_ONE` is an unknown-residue breach.
    """
    block = line[_SEQRES_NAME_START:_SEQRES_NAME_START + 59]
    names = []
    for slot in range(_SEQRES_NAME_SLOTS):
        name = block[slot * 4:slot * 4 + 3]
        if not name.strip():
            continue
        if name not in THREE_TO_ONE:
            raise InvariantError(
                f"SEQRES record names unknown residue {name!r} "
                f"(not one of the 20 canonical): {line!r}"
            )
        names.append(THREE_TO_ONE[name])
    return names


def _read_seqres(path):
    """Return ``({chain: sequence}, {chain: first serNum})`` in one scan.

    Shared by :func:`parse_pdb` and :func:`map_residues` so the SEQRES
    anchor used by the numbering bridge comes from the same fixed-column
    pass that produced the sequences.
    """
    sequences = {}
    declared = {}
    last_seqnum = {}
    first_seqnum = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("SEQRES"):
            continue
        chain = line[11]
        seq_num = _parse_seqres_int(line[7:10], line, "seqNum")
        count = _parse_seqres_int(line[13:17], line, "residue count")
        if chain in last_seqnum and seq_num <= last_seqnum[chain]:
            raise InvariantError(
                f"SEQRES seqNum {seq_num} is not increasing after "
                f"{last_seqnum[chain]} for chain {chain!r}: {line!r}"
            )
        last_seqnum[chain] = seq_num
        first_seqnum.setdefault(chain, seq_num)
        if chain in declared and declared[chain] != count:
            raise InvariantError(
                f"SEQRES chain {chain!r} declares conflicting residue "
                f"counts ({declared[chain]} then {count}): {line!r}"
            )
        declared.setdefault(chain, count)
        sequences.setdefault(chain, [])
        sequences[chain].extend(_seqres_names(line))
    for chain, names in sequences.items():
        if declared[chain] != len(names):
            raise InvariantError(
                f"SEQRES chain {chain!r} declares a residue count of "
                f"{declared[chain]} but has {len(names)} names on its "
                f"records"
            )
    return (
        {chain: "".join(names) for chain, names in sequences.items()},
        first_seqnum,
    )


def parse_pdb(path):
    """Return ``{chainID: sequence}`` for every chain with SEQRES records.

    Fixed-column read of the SEQRES records (AC-1/FR-2): chains appear in
    file order, sequences are the uppercase one-letter codes concatenated
    across that chain's SEQRES lines. A file without SEQRES records yields
    ``{}`` — this is a mechanical parse; identity enforcement belongs to
    :func:`verify_chain_identity` / :func:`select_toxin_chain`.

    Raises ``InvariantError`` on a parse-shape breach: non-numeric serNum
    or numberOfResidues, a declared count that disagrees with the names
    present for the chain, an unknown residue name, or non-monotonic
    serNum within one chain.
    """
    return _read_seqres(path)[0]


def verify_chain_identity(pdb_chain_seq, mature_seq):
    """Raise ``InvariantError`` unless ``pdb_chain_seq == mature_seq`` exactly.

    DEC-h: identity is strict equality of uppercase one-letter codes — no
    normalization, no containment, no similarity threshold. A mismatch
    names both lengths and the first divergence index; an empty input
    cannot confirm anything and is rejected (empty mature chain is a
    caller error).
    """
    if not pdb_chain_seq:
        raise InvariantError(_EMPTY_PDB_SEQ)
    if not mature_seq:
        raise InvariantError(_EMPTY_MATURE_SEQ)
    if pdb_chain_seq == mature_seq:
        return None
    overlap = min(len(pdb_chain_seq), len(mature_seq))
    divergence = next(
        (i for i in range(overlap) if pdb_chain_seq[i] != mature_seq[i]),
        None,
    )
    if divergence is None:
        detail = "identical over the shared prefix"
    else:
        detail = (
            f"first difference at index {divergence} "
            f"(pdb {pdb_chain_seq[divergence]!r}, "
            f"mature {mature_seq[divergence]!r})"
        )
    raise InvariantError(
        f"chain identity mismatch: pdb len {len(pdb_chain_seq)} vs mature "
        f"len {len(mature_seq)}, {detail}"
    )


def _sequence_is_identical(pdb_chain_seq, mature_seq):
    """Boolean view of :func:`verify_chain_identity` (one rule governs)."""
    try:
        verify_chain_identity(pdb_chain_seq, mature_seq)
    except InvariantError:
        return False
    return True


def _dbref_accessions(path):
    """Return ``{chainID: [accession, …]}`` from ``UNP`` DBREF records.

    Fixed columns per the external-docs correction: chainID col 13
    (``line[12]``), database cols 27-32 (``line[26:32]``), dbAccession cols
    34-41 (``line[33:41]``). Annotation is used **only** to break a
    same-accession multimer tie (DEC-d) and for test cross-checks — never
    as an identity input (DEC-h).
    """
    accessions = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("DBREF"):
            continue
        if line[26:32].strip() != "UNP":
            continue
        accession = line[33:41].strip()
        if accession:
            accessions.setdefault(line[12], []).append(accession)
    return accessions


def select_toxin_chain(path, mature_seq):
    """Return the single chain whose SEQRES sequence *is* ``mature_seq``.

    Identity is established by scanning every parsed chain (DEC-h): chain
    letters, PDB IDs and DBREF annotations are never inputs to the
    decision. Zero matches raise — including a file with no SEQRES at all;
    two or more matches raise as ambiguous, with the single documented
    exception of DEC-d's first-listed rule when one accession's DBREF
    records name **all** the colliding chains (a symmetric multimer, e.g.
    1KBA chains A and B for P01398 — a finding, never a silent pick).
    """
    # An empty mature chain is a caller error: nothing can match it.
    if not mature_seq:
        raise InvariantError(_EMPTY_MATURE_SEQ)
    chains = parse_pdb(path)
    matches = [
        chain
        for chain, sequence in chains.items()
        if _sequence_is_identical(sequence, mature_seq)
    ]
    if not matches:
        raise InvariantError(
            f"no chain in {path} matches the mature chain — identity not "
            f"established"
        )
    if len(matches) == 1:
        return matches[0]
    dbrefs = _dbref_accessions(path)
    named = [set(dbrefs.get(chain, ())) for chain in matches]
    if all(named) and set.intersection(*named):
        return matches[0]
    raise InvariantError(
        f"ambiguous: chains {','.join(matches)} both match the mature chain "
        f"in {path}"
    )


def _atom_resseq(line):
    """Return the ATOM resSeq (cols 23-26) or raise on a non-numeric field."""
    field = line[22:26]
    if not field.strip() or not field.strip().lstrip("-").isdigit():
        raise InvariantError(
            f"ATOM record has a non-numeric resSeq {field!r}: {line!r}"
        )
    return int(field)


def map_residues(path, mature_seq):
    """Bridge the identity-selected chain's ATOM residues to mature positions.

    Identity comes first, always: the chain is the one whose SEQRES equals
    ``mature_seq`` (DEC-h). Positions are then bridged by the canonical PDB
    rule ``mature_pos = resSeq - seqres_first + 1``, where ``seqres_first``
    is that chain's first SEQRES serNum read from the file (DEC-i — the
    formula is convention-agnostic because it re-anchors on the deposit's own
    numbering). **Every** mapped residue is verified against the mature
    chain, so a wrong shift contradicts residue identities and raises rather
    than passing silently.

    Raises ``InvariantError`` when a residue resolves outside ``1..len`` or
    contradicts the mature sequence at its mapped position (AC-6), when a
    residue name is unknown, when an insertion code breaks the arithmetic
    bridge, when the same resSeq carries different residues across models,
    or when a resSeq field is non-numeric. Multi-model repeats of an
    identical residue dedupe (FR-10); ``HETATM`` records, coordinates,
    occupancies and B-factors are never parsed. A chain with SEQRES but no
    ATOM records yields an empty numbering and every position unresolved —
    reported, not raised.
    """
    chain = select_toxin_chain(path, mature_seq)
    _, first_seqnums = _read_seqres(path)
    seqres_first = first_seqnums[chain]

    letters = {}
    numbering = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("ATOM") or line[21] != chain:
            continue
        if len(line) < 27:
            raise InvariantError(
                f"ATOM record is truncated at {len(line)} columns, expected "
                f"at least 27: {line!r}"
            )
        if line[16] not in _ACCEPTED_ALTLOCS:
            continue
        if line[26].strip():
            raise InvariantError(
                f"ATOM record has insertion code {line[26]!r}, which breaks "
                f"the SEQRES-anchored numbering bridge: {line!r}"
            )
        res_name = line[17:20]
        letter = THREE_TO_ONE.get(res_name)
        if letter is None:
            raise InvariantError(
                f"ATOM record names unknown residue {res_name!r} (not one of "
                f"the 20 canonical): {line!r}"
            )
        res_seq = _atom_resseq(line)
        if res_seq in letters:
            if letters[res_seq] != letter:
                raise InvariantError(
                    f"ATOM chain {chain!r} resSeq {res_seq} carries "
                    f"conflicting residues {letters[res_seq]!r} and "
                    f"{letter!r} across models"
                )
            continue  # identical repeat across models: dedupe (FR-10)
        letters[res_seq] = letter
        mature_pos = res_seq - seqres_first + 1
        if mature_pos < 1 or mature_pos > len(mature_seq):
            raise InvariantError(
                f"resolved residue {res_name} (chain {chain!r}, resSeq "
                f"{res_seq}) lies outside the mature chain: position "
                f"{mature_pos} is not in 1..{len(mature_seq)}"
            )
        if mature_seq[mature_pos - 1] != letter:
            raise InvariantError(
                f"resolved residue {res_name} (chain {chain!r}, resSeq "
                f"{res_seq}) contradicts mature position {mature_pos} "
                f"(mature {mature_seq[mature_pos - 1]!r}, pdb {letter!r})"
            )
        numbering[res_seq] = mature_pos
    ordered = {res_seq: numbering[res_seq] for res_seq in sorted(numbering)}
    resolved = set(ordered.values())
    unresolved = tuple(
        pos for pos in range(1, len(mature_seq) + 1) if pos not in resolved
    )
    return ResidueMap(chain, ordered, unresolved)
