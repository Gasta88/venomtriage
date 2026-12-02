# decisions.md

Cross-issue architectural rulings. Read before drafting specs or making design calls
(AGENTS.md Rule 3). Dated-block format per the spec-driven-workflow skill.

---

## 2026-12-01 — Fixture layout, panel.tsv schema, and manifest location

Issue: 1
Decision: Protein fixtures live at `data/fixtures/fasta/{ACC}.fasta` and `data/fixtures/pdb/{ACC}.pdb` (named by UniProt accession); the panel is `data/fixtures/panel.tsv` with header row `accession	protein_name	organism	fasta_path	pdb_path` and exactly one data row per accession; provenance lives in `data/fixtures/manifest.json` with per-file `{path, source_url, retrieved (ISO-8601 date), sha256}` plus `pdb_id` for PDB entries. All hashes are SHA256 over the exact committed bytes; `.gitattributes` pins `eol=lf` for `.fasta/.pdb/.tsv/.json`.
Rationale: Keying by accession makes panel ↔ manifest ↔ files joinable without name ambiguity; hashing committed bytes (not canonicalized content) keeps verification a one-liner in stdlib tests and makes silent corruption structurally impossible (issue-1 Context).
Alternatives considered: `{ACC}_{PDBID}.pdb` naming (rejected — couples filenames to a value that can change upstream); manifest at repo root (rejected — provenance should travel with the fixtures).
Scope: `data/fixtures/**`, `tests/test_fixtures.py`, all later issues that consume the panel or add fixtures.

---

## 2026-12-01 — CI lint gate stays stdlib-only (`compileall`), no ruff/flake8

Issue: 1
Decision: `make lint` runs `python -m compileall -q src tests`; no third-party linter is added to the CI gate.
Rationale: Constraints are "core must remain stdlib-only" and "CI runs offline on committed fixtures only"; a compile-all gate is zero-dependency, catches syntax-level breakage across the whole tree (the old single-file `py_compile` was a near-noop), and keeps the required gate `make ci` fast and hermetic. Style enforcement can be revisited if it ever earns its install cost.
Alternatives considered: ruff as lint (rejected for now — extra CI dependency, deferred); keeping the one-file `py_compile` (rejected — vacuous gate).
Scope: `Makefile`, `.github/workflows/ci.yml`.

---

## 2026-12-01 — Packaging: canonical `setuptools.build_meta` backend, pytest `pythonpath=["src"]`, editable install in CI

Issue: 1
Decision: (1) `pyproject.toml` build-backend is `setuptools.build_meta` — the previously committed `setuptools.backends._legacy:_Backend` is non-canonical and absent from setuptools 66.1.1 on the dev machine; (2) tests import the src-layout package via `[tool.pytest.ini_options] pythonpath = ["src"]` (no `conftest.py` sys.path hacks); (3) the CI workflow runs `pip install -e .` and `venomtriage --version` before `make ci`, so AC-1/AC-2 are exercised by the required gate.
Rationale: `setuptools.build_meta` exists in every relevant setuptools version, so installs are deterministic across dev machines and runners; `pythonpath` keeps `make test` runnable without install (fast inner loop) while the CI install step still proves the packaging boundary.
Alternatives considered: keeping the exotic backend string (rejected — unverifiable, C-1); a root `conftest.py` inserting `src/` into `sys.path` (rejected — hidden magic, breaks under pytest isolation); install-only resolution without `pythonpath` (rejected — slows local iteration).
Scope: `pyproject.toml`, `.github/workflows/ci.yml`, every later test-adding issue.

---

## 2026-12-01 — PDB fixture selection strictly via UniProt cross-refs

Issue: 1
Decision: For each panel accession, the PDB entry is chosen from the UniProt entry's own PDB cross-references (first-listed experimental entry; record `pdb_id` + `https://files.rcsb.org/download/{PDBID}.pdb` in the manifest). Protein names/organisms in `panel.tsv` are read from the fetched UniProt entry, never asserted from memory.
Rationale: The vision's provenance rule ("every number must trace to a hashed input and pinned tool version") extends to fixture *selection*: a deterministic, documented resolution path beats hand-picked PDB IDs that no one can re-derive. The four accessions' toxin-name mapping (α-BTX, α-CTX, κ-BTX, chlorotoxin) was not verifiable offline during spec authorship (issue-1 Risk R-3), so retrieval-time data is authoritative.
Alternatives considered: hard-coding well-known PDB IDs (rejected — unauditable, drifts from UniProt canonical choice); predicted structures as fallback (rejected for Phase 1; escalate via the three-option protocol if any accession has zero PDB xrefs).
Scope: `data/fixtures/**` retrieval procedure (issue-1 S2), future fetch-command issue (Phase 2+).

---

## 2026-12-02 — Mature-chain boundary from committed annotation

Issue: 2
Decision: `resolve_mature(precursor, signal_start)` takes a **0-indexed slice start** equal to the committed `manifest.json` `pdb_to_unp_offset` for each accession; the mature chain is `precursor[pdb_to_unp_offset:]`. This offset is accepted as the UniProt-derived signal-peptide boundary (it equals the 21-residue signal peptide for the two precursors P60615/P01398 and 0 for the two already-mature fixtures P01391/P45639), **gated by an equivalence test** that asserts the sliced mature chain matches the PDB SEQRES mature chain already pinned by `tests/test_fixtures.py::test_pdb_seqres_matches_fasta_at_offset`. If that equivalence ever fails for an accession, upgrade to a dedicated `signal_peptide_end` field fetched from the UniProt `FT SIGNAL` annotation at implementation time and hashed into `manifest.json` (per DEC-a) — never silently reinterpret the offset.
Rationale: The issue-2 constraint requires mature resolution from "UniProt annotations, not pipeline output"; `pdb_to_unp_offset` is retrieval-time UniProt/PDB-cross-ref data (DEC-d), not a pipeline product, and is the only committed sequence-offset field — so it satisfies the constraint while being verifiable entirely offline. The equivalence test reuses an already-green repo convention (C-3), making off-by-one and boundary-source errors fail loudly instead of silently.
Alternatives considered: (B) add a dedicated `signal_peptide_end` field now (rejected as the default — needs a live UniProt `FT SIGNAL` fetch this sandbox cannot perform, and duplicates a value the offset already carries); deriving the boundary from a signal-peptide predictor or pipeline output (rejected — violates the "not pipeline output" constraint and breaks determinism).
Scope: `src/venomtriage/invariants/composition.py` (`resolve_mature`), `data/fixtures/manifest.json` (only if Option B is triggered), and every later invariant slice that resolves precursor→mature (disulfide, physchem, structure).

---

## 2026-12-02 — Disulfide partial/interchain semantics: strict Cys/2 with explicit partial opt-in

Issue: 3
Decision: `validate_disulfides(mature, annotated_disulfides, *, allow_partial=False)` enforces, for a **non-empty** annotation, `2 × intrachain_bonds + interchain_mature_endpoints == cys_count`. Over-counts, double-used cysteines, self-bonds, non-Cys endpoints and out-of-range endpoints raise `InvariantError` **unconditionally**. An under-count raises in strict mode and becomes an enumerated `unpaired_cys` flag plus `AnnotationConfidence.PARTIAL` **only** when the caller passes `allow_partial=True`. Interchain bonds are always flags, never errors. An **empty** annotation short-circuits to `AnnotationConfidence.ABSENT` and never raises. `AnnotationConfidence` is a `StrEnum` with exactly the three light-spec literals `annotated | partial | absent`.
Rationale: The light spec's AC-2 ("`InvariantError` if disulfide count ≠ Cys/2") and AC-4/AC-6 ("partial and interchain bonds are features, not errors") are mutually contradictory on a literal reading. Option C is the only reconciliation that keeps both: the equality stays hard by default (so "silent data corruption must be structurally impossible" still holds), interchain bonds close the arithmetic legitimately (a partner outside the chain consumes a cysteine without breaching the count), and tolerating an incomplete framework is an explicit, auditable caller decision that still enumerates every unpaired cysteine — i.e. flagged, never normalized.
Alternatives considered: (A) equality always wins and partial is reachable only via interchain accounting (rejected — makes AC-4's `allow_partial` path unobservable and cannot express a genuinely unpaired cysteine); (B) flags always win, never raise on a count mismatch (rejected — deletes AC-2 and lets corruption through).
Scope: `src/venomtriage/invariants/disulfides.py` (the decision table is normative), every `validate_disulfides` caller, and every later slice that consumes `AnnotationConfidence` (physchem, structure, report generation).

---

## 2026-12-02 — Disulfide annotation source: committed PDB SSBOND now, UniProt FT DISULFID for AC-6

Issue: 3
Decision: `annotated_disulfides` are sourced in two layers. **(1) Now, offline:** `parse_pdb_ssbonds(path, chain)` extracts `SSBOND` connectivity records from the already-committed, SHA256-pinned PDB fixtures, with the chain resolved by `pdb_chain_for_accession` (first `DBREF` naming the accession — DEC-d's first-listed rule). This drives the panel-wide invariant (issue-3 AC-7) and the PDB↔mature numbering bridge. **(2) For AC-6:** the authoritative annotation for the α-cobratoxin `partial` claim is the UniProt `FT DISULFID` feature set, which is **not committed anywhere in the repo**; it must be fetched once at implementation time and committed as `data/fixtures/disulfides.tsv` with a full `manifest.json` provenance record per DEC-a, after which SSBOND becomes the equivalence gate (the DEC-e pattern). Until that fetch happens, AC-6 stays an explicit non-strict `xfail` with a logged blocker.
Rationale: Measurement on committed bytes shows the light spec's AC-6 cannot be satisfied by the PDB route: 1CTX is **single-chain** (`COMPND CHAIN: A`, `DBREF 1CTX A 1 71 UNP P01391 1 71`) and its five `SSBOND` records pair all ten mature cysteines {3,14,20,26,30,41,45,56,57,62} exactly — so a PDB-driven validator classifies P01391 as `annotated`, not `partial`. PDB numbering does equal mature 1-based numbering for all four fixtures (1CTX/1CHL offset 0; 1KBA 1–66 ↔ UNP 22–87 with offset 21; 1ABT 1–74 with offset 21), which makes SSBOND a legitimate, hash-pinned, offline connectivity source — but a *structure-derived* one, not the *annotation* the light spec means. Reading connectivity records is annotation extraction, not the out-of-scope "PDB structure validation" (no coordinates, distances, occupancies or geometry are ever parsed).
Alternatives considered: (A) UniProt `FT DISULFID` only (rejected as the immediate source — `rest.uniprot.org` is UNRESOLVED/403 from the sandbox per issue-1 extdocs, so it would block the whole slice on an unavailable fetch); (B) SSBOND only, with AC-6 deleted from the light spec (rejected — silently discards an acceptance criterion and asserts a negative about UniProt data nobody has fetched); (C) special-case P01391 to report `partial` (rejected outright — that is exactly the silent normalization the issue's own constraint forbids).
Learned: Chain filtering is mandatory, not optional — 1ABT chain B is a *different* accession (P02710, *Torpedo* AChR α-chain) co-crystallized with α-bungarotoxin, and 1KBA lists two DBREF rows (A and B) for one accession. Two fixtures are multi-model NMR (1ABT 4 models, 1CHL 7) but their `SSBOND` records sit in the header before the first `MODEL`, so per-model duplication must be guarded against, not assumed away.
Scope: `src/venomtriage/invariants/pdb_records.py`, `src/venomtriage/invariants/disulfides.py`, `data/fixtures/**` (only if `disulfides.tsv` is added, per DEC-a), `tests/test_invariants_disulfide_panel.py`, the future UniProt-fetch issue, and every later slice that consumes `AnnotationConfidence`.
