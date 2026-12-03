"""Offline disulfide annotation extraction from committed PDB fixtures
(issue-3 FR-8, seam J).

Reads header **connectivity records only** — ``SSBOND`` (bond graph) and
``DBREF`` (chain → UniProt accession mapping). This is annotation
extraction, **not** structure validation: the module never parses
``ATOM``/``HETATM`` coordinates, distances, occupancies, geometry or
models (Out of Scope, findings.md §1). Fixtures are SHA256-pinned in
``manifest.json`` and re-verified by ``tests/test_fixtures.py``.

Chain semantics follow DEC-d (first-listed entry wins) and the numbering
bridge PDB residue number == mature 1-based position (findings.md C-4,
gated at seam K). Stdlib only.
"""

from pathlib import Path

from venomtriage.errors import InvariantError
from venomtriage.invariants.disulfides import MATURE_CHAIN, CysSite, Disulfide


def pdb_chain_for_accession(path, accession):
    """Return the chain of the **first** ``DBREF`` naming ``accession``.

    Whitespace-split convention (0-based): ``DBREF  1CTX A 1 71 UNP P01391
    …`` puts ``UNP`` at index 5, the accession at 6 and the chain at 2.
    1KBA's two rows for one accession resolve to ``"A"`` via DEC-d's
    first-listed rule; 1ABT chain B (P02710) is never selected for P60615.
    Raises ``InvariantError`` when no ``DBREF`` names the accession.
    """
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("DBREF"):
            continue
        parts = line.split()
        if parts[5:7] == ["UNP", accession]:
            return parts[2]
    raise InvariantError(
        f"no DBREF record names UNP {accession}: {path}"
    )


def _map_endpoint(site, chain):
    """Selected-chain endpoints become ``MATURE_CHAIN`` sites (positions
    unchanged — the C-4 numbering bridge, asserted at seam K); partners
    keep their PDB chain letter so a genuine cross-chain record survives
    extraction and classifies **interchain** in ``validate_disulfides``
    (FR-5/AC-3) instead of being silently dropped by the parser."""
    if site.chain == chain:
        return CysSite(MATURE_CHAIN, site.position)
    return site


def parse_pdb_ssbonds(path, chain=None):
    """Return ``SSBOND`` records as a list of :class:`Disulfide`.

    ``line.split()`` yields ``["SSBOND", serial, "CYS", chain1, res1,
    "CYS", chain2, res2, sym1, sym2, length]``; fields 2 and 5 must be
    ``"CYS"`` (a non-CYS SSBOND is a format breach → ``InvariantError``).

    With ``chain`` given, every bond with **at least one** endpoint in
    that chain is returned (selected-chain endpoint mapped to
    ``MATURE_CHAIN``); bonds with no endpoint in ``chain`` — e.g. 1KBA's
    B–B records under ``chain="A"``, or a co-crystallized other-accession
    chain's internal bonds — are excluded. ``chain=None`` returns all
    records with raw PDB chain labels (inspection mode). Duplicate
    connectivity is dropped preserving first occurrence (C-6).
    """
    bonds = []
    seen = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.startswith("SSBOND"):
            continue
        parts = line.split()
        if len(parts) < 8:
            raise InvariantError(
                f"SSBOND record has {len(parts)} field(s), expected at "
                f"least 8: {line!r}"
            )
        if parts[2] != "CYS" or parts[5] != "CYS":
            raise InvariantError(
                f"SSBOND record names non-CYS residue "
                f"({parts[2]!r}, {parts[5]!r}): {line!r}"
            )
        key = (parts[3], parts[4], parts[6], parts[7])
        if key in seen:
            continue
        seen.add(key)
        try:
            site1 = CysSite(parts[3], int(parts[4]))
            site2 = CysSite(parts[6], int(parts[7]))
        except ValueError:
            raise InvariantError(
                f"SSBOND record has a non-numeric residue number: {line!r}"
            ) from None
        if chain is None:
            bonds.append(Disulfide(site1, site2))
            continue
        if site1.chain != chain and site2.chain != chain:
            continue
        bonds.append(
            Disulfide(_map_endpoint(site1, chain), _map_endpoint(site2, chain))
        )
    return bonds
