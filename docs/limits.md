# Limits of this tool

**venomtriage is not a predictor, not a validated model, and makes no
clinical claims.** Every report artifact (`report.md`, `report.json`,
`tables/*.csv`) links back to this file from its provenance header, so
the limits travel with the output.

## What this tool is **not**

- **Not a predictor.** It computes deterministic invariant checks over
  the exact committed input bytes (SHA256-pinned fixtures). It predicts
  no property of any peptide — no developability score, no stability,
  no activity, no MHC binding. The optional `[structure]` adapter computes
  SASA, and SASA is reported only when `[structure]` is installed, with
  its backend version, algorithm, and input SHA256s. Without the extra,
  `sasa` is reported as `missing` with the install hint and no SASA value
  appears. Where a value cannot be computed, the report says so explicitly
  (`tables/adapters.csv` labels every unimplemented adapter `missing`), and
  absence is never implied by a blank cell. SASA is not a predictor
  output and is not part of the reconciled core totals.
- **Not a validated model.** There is no benchmark, no validation
  dataset, and no accuracy claim. The invariant checks are mechanical
  data-consistency rules (composition sums, disulfide frameworks,
  chain identity), not trained or tuned estimators.
- **Not clinical.** The tool makes no clinical claims and contains no
  clinical language. It must **not** be used for clinical
  decision-making, dosing, diagnosis, or therapeutic assessment of any
  kind.

## What this tool **is**

Offline, fixture-driven triage of venom peptide sequences (Phase 1):
it parses committed UniProt FASTA / panel TSV and RCSB PDB fixtures,
resolves mature chains via the manifest's committed
`pdb_to_unp_offset` annotations, and verifies composition, disulfide,
and chain-identity invariants. Output is deterministic — identical
checkout plus identical invocation ⇒ byte-identical artifacts (no
timestamps, no paths, sorted keys, LF endings). Network fetch is out of
scope for Phase 1. Structure/MHC backends are optional extras (SASA behind
`[structure]`). When `[structure]` is installed, SASA values are rendered
with provenance; no other adapter-derived value is rendered.
