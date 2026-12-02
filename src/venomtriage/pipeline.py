"""Panel-wide orchestration of the invariant families (issue-5 FR-2).

Production caller for the three invariant families — composition
(issue-2), disulfides (issue-3) and PDB chains (issue-4) — over every
row of a DEC-a panel TSV. The orchestration previously existed only
inside test helpers (findings.md C-3); this module is the promote.

Contract (root decisions.md, 2026-12-02 CLI orchestration entry):

* **collect-all** (D-1): every (row × family) cell runs — across rows
  never fail-fast, and independent family breaches on one row are each
  reported; each breach becomes one ``"{accession}: {family}: {detail}"``
  error string in panel-row order. Sole exception: a row whose
  **composition** cell fails short-circuits its downstream cells — the
  mature chain those families consume is exactly what failed validation,
  so re-reporting it under other families would be derivative noise, not
  an independent finding.
* **empty panel is an error** (D-2): a header-only panel refuses the
  silent pass (provenance policy, findings.md §2.12).
* **data problems never raise**: missing panel, missing fixture files
  and ``InvariantError`` breaches all surface as ``errors`` entries;
  only genuine bugs (``TypeError`` …) propagate.

Stdlib-only (FR-11): ``json``/``pathlib``/``typing`` + ``venomtriage``;
no network, no writes — the module reads committed bytes under an
explicit ``repo_root`` (D-4) and is deterministic (panel-row order ×
fixed family order, FR-6).
"""

import json
from pathlib import Path
from typing import NamedTuple

from venomtriage.errors import InvariantError
from venomtriage.invariants import (
    check_composition,
    composition,
    parse_fasta,
    parse_pdb_ssbonds,
    parse_uniprot_tsv,
    pdb_chain_for_accession,
    resolve_mature,
    validate_composition_table,
    validate_disulfides,
)
from venomtriage.invariants.pdb_chains import (
    map_residues,
    parse_pdb,
    select_toxin_chain,
    verify_chain_identity,
)

# DEC-a: the manifest is part of the committed fixture layout; its
# per-accession ``pdb_to_unp_offset`` is the mature-boundary annotation
# consumed by every precursor→mature resolution (DEC-e — consumed, not
# re-derived).
_MANIFEST_RELATIVE = Path("data") / "fixtures" / "manifest.json"


class ValidationResult(NamedTuple):
    """Observable outcome of :func:`validate_panel` (never a repair).

    ``checked`` counts the (row × family) cells **actually run** — a
    short-circuted cell is not counted. ``errors`` is empty on a pass;
    ``notes`` are exit-code-neutral reports (FR-8, DEC-i).
    """

    checked: int  # rows × families actually run
    errors: list  # "{accession}: {family}: {detail}" — empty ⇒ pass
    notes: list  # unresolved-position reports (never affect exit code)


def _manifest_offsets(repo_root):
    """{accession: pdb_to_unp_offset} from the committed manifest (DEC-e)."""
    manifest = json.loads(
        (repo_root / _MANIFEST_RELATIVE).read_text(encoding="utf-8")
    )
    return {
        entry["accession"]: entry["pdb"]["pdb_to_unp_offset"]
        for entry in manifest["fixtures"]
    }


def _validate_composition(acc, row, repo_root, offsets):
    """Issue-2 pipeline, verbatim order (findings.md §2.10):
    parse_fasta → resolve_mature → composition → check_composition →
    validate_composition_table. Returns the mature chain for downstream
    families; raises ``InvariantError``/``FileNotFoundError`` on breach."""
    precursor = parse_fasta(repo_root / row["fasta_path"])
    if acc not in offsets:
        raise InvariantError(
            f"manifest has no pdb_to_unp_offset for accession {acc}"
        )
    mature = resolve_mature(precursor, offsets[acc])
    counts = composition(mature)
    check_composition(counts, len(mature))
    validate_composition_table(
        [{"residue": r, "count": c} for r, c in sorted(counts.items())]
    )
    return mature


def _validate_disulfides(acc, row, repo_root, mature):
    """Issue-3 pipeline (FR-2b, DEC-f/DEC-g): the committed SSBOND records
    of the DBREF-selected chain must pair the mature cysteine framework
    exactly — strict default (``allow_partial=False``), safe because the
    panel data classifies all four entries ``annotated`` (findings §2.10).
    """
    pdb_path = repo_root / row["pdb_path"]
    chain = pdb_chain_for_accession(pdb_path, acc)
    bonds = parse_pdb_ssbonds(pdb_path, chain)
    validate_disulfides(mature, bonds)


def _validate_pdb_chains(acc, row, repo_root, mature, notes):
    """Issue-4 pipeline (FR-2c, DEC-h/DEC-i): select the toxin chain by
    strict SEQRES == mature scan, re-verify identity, bridge ATOM residues
    to mature positions. ``map_residues`` gaps become NOTE entries —
    reported, never errors (FR-8; DEC-i)."""
    pdb_path = repo_root / row["pdb_path"]
    chain = select_toxin_chain(pdb_path, mature)
    verify_chain_identity(parse_pdb(pdb_path)[chain], mature)
    residue_map = map_residues(pdb_path, mature)
    if residue_map.unresolved:
        positions = ", ".join(str(pos) for pos in residue_map.unresolved)
        notes.append(
            f"{acc}: pdb-chains: {len(residue_map.unresolved)} unresolved "
            f"mature positions: {positions}"
        )


def validate_panel(panel_path, repo_root):
    """Run the invariant families over every panel row; collect findings.

    ``panel_path`` is used as given (its error line must name the path the
    user typed, FR-10); row ``fasta_path``/``pdb_path`` values are
    repo-root-relative (DEC-a) and resolved against the explicit
    ``repo_root`` (D-4). Exit-code semantics belong to the CLI; this
    function only reports (D-1).
    """
    try:
        rows = parse_uniprot_tsv(panel_path)
    except FileNotFoundError:
        return ValidationResult(0, [f"panel not found: {panel_path}"], [])
    except (OSError, UnicodeDecodeError) as exc:
        return ValidationResult(0, [f"panel: {exc}"], [])
    except InvariantError as exc:
        return ValidationResult(0, [f"panel: {exc}"], [])
    if not rows:
        return ValidationResult(
            0, ["panel: no data rows — refusing silent pass"], []
        )
    missing = {"accession", "fasta_path", "pdb_path"} - set(rows[0])
    if missing:
        return ValidationResult(
            0,
            [f"panel: missing required column(s): {', '.join(sorted(missing))}"],
            [],
        )

    try:
        offsets = _manifest_offsets(repo_root)
    except (
        FileNotFoundError,
        json.JSONDecodeError,
        KeyError,
        OSError,
        UnicodeDecodeError,
        TypeError,
    ) as exc:
        return ValidationResult(0, [f"manifest: {exc}"], [])
    errors = []
    notes = []
    checked = 0
    for row in rows:
        acc = row["accession"]
        try:
            mature = _validate_composition(acc, row, repo_root, offsets)
        except (InvariantError, OSError, UnicodeDecodeError) as exc:
            errors.append(f"{acc}: composition: {exc}")
            checked += 1
            continue  # downstream families consume `mature` — D-1 note
        checked += 1
        try:
            _validate_disulfides(acc, row, repo_root, mature)
        except (InvariantError, OSError, UnicodeDecodeError) as exc:
            errors.append(f"{acc}: disulfides: {exc}")
        checked += 1
        try:
            _validate_pdb_chains(acc, row, repo_root, mature, notes)
        except (InvariantError, OSError, UnicodeDecodeError) as exc:
            errors.append(f"{acc}: pdb-chains: {exc}")
        checked += 1
    return ValidationResult(checked, errors, notes)
