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

---

## 2026-12-02 — Chain identity is strict SEQRES==mature equality, established by scan, never by letter/ID

Issue: 4
Decision: `verify_chain_identity(pdb_chain_seq, mature_seq)` requires **exact string equality** (uppercase one-letter codes, no normalization, no containment, no similarity threshold); any deviation raises `InvariantError` naming lengths and first divergence index. `select_toxin_chain(path, mature_seq)` finds the chain by **scanning all parsed SEQRES chains** for that equality — chain letters, PDB IDs and DBREF annotations are never inputs to the identity decision (DBREF may only cross-check a result, and ambiguity resolves via DEC-d's first-listed rule only when DBREF names the same accession for the colliding chains, logged as a finding).
Rationale: The light spec makes identity an invariant — "sequence match required, not assumed" — and the motivating failure (1YI7 is a *Clostridium* xylosidase, not α-bungarotoxin) is exactly the class that containment/threshold semantics would let through. SEQRES is the deposited full chain, so equality is the honest contract; strict-by-default with explicit, auditable relaxation is the DEC-f posture.
Alternatives considered: (B) contiguous-subsequence containment (rejected — accepts mutant/partial constructs as identity); (C) percent-identity threshold (rejected — non-deterministic intent, magic number).
Scope: `src/venomtriage/invariants/pdb_chains.py`, every later issue that selects or trusts a PDB chain (structure metrics, SASA adapters, report generation) must consume `select_toxin_chain`/`verify_chain_identity` rather than hard-coded chain letters.

---

## 2026-12-02 — Residue numbering bridge: SEQRES-anchored, per-residue identity-verified

Issue: 4
Decision: `map_residues(path, mature_seq)` maps ATOM residues via **`mature_pos = resSeq − seqres_first + 1`**, where `seqres_first` is the matched chain's first SEQRES seqNum read from the file (canonical PDB rule: ATOM resSeq ≡ SEQRES seqNum; the formula is convention-agnostic because it re-anchors on the file's own numbering). Every mapped residue is **verified** against the mature sequence (three-letter→one-letter via the module's `THREE_TO_ONE`; out-of-range or identity contradiction raises `InvariantError` — resolved residues must be ⊆ mature). Multi-model repeats dedupe by resSeq (cross-model resName conflict raises); altLoc not in `(' ', 'A')` is skipped; non-blank insertion codes raise; unknown residue names (MSE/UNK/…) raise; HETATM/coordinates are never parsed. A chain with zero ATOM records yields an empty numbering map and **all positions unresolved — reported, not raised**.
Rationale: Trusting DBREF/`pdb_to_unp_offset` arithmetic without verification would *assume* the very bridge the issue exists to prove (same failure mode as the 1YI7 audit finding); best-fit alignment search can silently mis-align. Anchoring on SEQRES and confirming every residue makes a wrong shift structurally loud. Reporting (not raising) on gaps matches the light-spec goal "report unresolved positions" and DEC-f's flags-never-repair rule.
Alternatives considered: (B) DBREF-offset trust (rejected — unverified assumption); (C) shift-search alignment (rejected — silent mis-alignment risk).
Scope: `src/venomtriage/invariants/pdb_chains.py` (`map_residues`), and every later structure-consuming slice (SASA adapters, disulfide↔structure cross-checks, report generation) which must take mature positions from `ResidueMap.numbering`, never raw PDB resSeq.

---

## 2026-12-02 — Non-panel structure fixtures live in `data/fixtures/structures/` with a manifest `structures` array

Issue: 4
Decision: PDB entries used as **test cases rather than accession-keyed protein fixtures** (2QC1 = α-bungarotoxin in an AChR complex; 1YI7 = permanent wrong-PDB negative) are committed at `data/fixtures/structures/{PDBID}.pdb` and recorded in a new top-level `manifest.json` array `"structures"` with DEC-a's per-file provenance shape `{path, pdb_id, source_url, retrieved, sha256}` plus a `purpose` field. `schema_version` stays `"1"` (additive change); `panel.tsv` and the `fixtures` array are untouched — one row per accession (DEC-a) cannot host a second PDB for P60615 or a non-venom entry.
Rationale: `tests/test_fixtures.py::test_manifest_covers_all_fixture_paths` globs `data/fixtures/pdb/*.pdb` and asserts exact manifest equality, and `test_manifest_fields_wellformed` asserts each `fixtures[]` path stem == accession — placing 2QC1/1YI7 in `pdb/` would break two green tests and violate DEC-a naming; synthesizing bytes in tests would violate "never fabricate fixtures" (issue-1 extdocs) and destroy the permanent-regression value of the real 1YI7. A separate directory + array keeps every committed byte hashed and auditable while leaving the panel contract intact.
Alternatives considered: (B) `pdb/` + edit `test_fixtures.py` (rejected — churns a green contract test for data that isn't accession-keyed); (C) no committed fixtures, hand-built bytes only (rejected — the 1YI7 case must stay a *real* wrong-PDB, per the light spec's "permanent test" constraint).
Scope: `data/fixtures/structures/**`, `data/fixtures/manifest.json`, `tests/test_invariants_structure_panel.py`, and every later issue that adds complex/negative structure fixtures — do not extend the `pdb/` glob; `test_fixtures.py` stays unmodified.

---

## 2026-12-02 — 2QC1's toxin is the P60616 isoform: keep DEC-h strict, select against the correct mature chain

Issue: 4
Decision: The fetched `2QC1.pdb` contradicts the light spec's implicit premise that its
toxin chain is the panel's P60615 α-bungarotoxin. Evidence (fetched 2026-12-02,
`https://files.rcsb.org/download/2QC1.pdb`): chain A SEQRES is 74 residues differing
from `resolve_mature(P60615, 21)` at exactly one position — mature position 31,
`A` (P60615) vs `V` (2QC1) — and its `DBREF  2QC1 A    1    74  UNP    P60616
NXL1V_BUNMU     22     95` names **P60616 = "Alpha-bungarotoxin isoform V31"**; chain B
is the mouse AChR α-subunit (P04756). Ruling: **DEC-h strict equality is NOT relaxed.**
AC-4 ("2QC1 chain selection resolves to the correct toxin chain") is satisfied on the
named entry with the *correct* mature chain: `select_toxin_chain(2QC1.pdb,
resolve_mature(parse_fasta(P60616.fasta), 21)) == "A"` and never `"B"`, with
`P60616.fasta` committed under `data/fixtures/structures/` and provenance-recorded in
the manifest `structures` array (UniProt-derived mature boundary FT SIGNAL 1..21 /
CHAIN 22..95, i.e. the same 0-indexed offset 21 as P60615, gated by the DEC-e-style
equivalence `P60616 precursor[21:] == 2QC1 chain A SEQRES`, verified true at fetch time).
The P60615-vs-2QC1 rejection becomes a **permanent strict-identity test**: selecting the
panel mature chain against 2QC1 raises `InvariantError` — a near-identical isoform in an
entry titled "…BOUND TO ALPHA-BUNGAROTOXIN" must not be accepted by sequence-identity
assumption. Verified alternatives that *do* carry the exact P60615 mature chain in a
complex (1HC9 chain B, 8DA1 chain I, 6UWZ chains F+G) are recorded here as evidence only;
no extra structure fixture is committed for them.
Rationale: The light spec's own constraint is "chain identity is an invariant: sequence
match required, not assumed" — 2QC1 is a second, independent instance of the 1YI7 error
class (right-looking structure, wrong sequence), so relaxing equality to make the
positive case pass would delete the invariant the issue exists to enforce. Substituting
another PDB ID would abandon the entry the acceptance criterion names. Option C keeps
both the letter of DEC-h and the substance of AC-4, and every expected value stays
traceable to committed, provenance-pinned bytes.
Alternatives considered: (A) relax DEC-h to containment/percent-identity or add an
`allow_variant` opt-in (rejected — 98.6% identity is precisely what a threshold admits;
DEC-h's stated rationale names this class); (B) substitute 1HC9/8DA1/6UWZ as "the" AC-4
complex (rejected as the primary route — the light spec names 2QC1, and its isoform
finding is more valuable as a permanent negative than as a swapped-out positive);
(C) hard-code the P60616 mature sequence as a test literal (rejected — unauditable;
DEC-a requires fetched annotation to be committed and hashed).
Scope: `data/fixtures/structures/**`, `data/fixtures/manifest.json` (`structures` array),
`tests/test_invariants_structure_panel.py`, and every later structure-consuming slice
(SASA, physchem, report) that resolves a PDB chain to an accession.

---

## 2026-12-02 — CLI orchestration contract: collect-all validate, NOTE-vs-error split, declarative `--out`

Issue: 5
Decision: The CLI orchestrates the three invariant families through one pure production function, `venomtriage.pipeline.validate_panel(panel_path, repo_root) -> ValidationResult(checked, errors, notes)`, and `cli.py` maps it to exit codes. Normative rules: **(1) collect-all** — every (panel-row × family) cell runs; each `InvariantError` becomes one line `validate: ERROR — {accession}: {family}: {detail}` in panel-row order; the exit code is 1 iff `errors` is non-empty (never fail-fast). **Sole exception — composition short-circuit:** a row whose **composition** cell fails does *not* run its downstream cells (disulfides, pdb-chains) — those families consume exactly the mature chain composition just rejected, so their failures would be derivative noise, not independent findings; that row reports only the composition error, while all other rows run every cell (rows are never short-circuited) and `ValidationResult.checked` counts cells actually run. **(2) NOTE-vs-error split** — `map_residues` unresolved positions are `notes`, exit-code-neutral, per DEC-i "reported, not raised"; the panel fixtures' unresolved counts are deliberately **not** pinned to zero anywhere in the repo, so no consumer may treat gaps as failure. **(3) empty panel is an error** — a header-only panel exits 1 ("refusing silent pass", per the provenance policy). **(4) `run --out` is declarative** — `run` validates, prints a stub-report line naming the out dir, and writes/creates **nothing** until the report slice owns that contract; a validate failure means the stub line is absent. **(5) `fetch` is a print-only stub** that never reads the panel bytes (rc 0 even for a nonexistent path) so the real-fetch slice owns all panel/cache semantics. **(6) preserved CLI contracts** — `--version` → rc 0; no-args → rc 1 with the legacy `Usage:` line on **stdout** (argparse's stderr/rc-2 default applies only to invalid flags/subcommands).
Rationale: AC-1's "specific errors" (plural) plus CI ergonomics demand the full breach list in one run; the NOTE split is the only reading consistent with DEC-i and with the tests' deliberate non-assertion of `unresolved == ()` (issue-4 panel tests); a vacuous pass on an empty panel is the silent-corruption antipattern the repo forbids; and `--out`/`fetch` minimalism keeps the out-of-scope slices (report generation, network fetch) from inheriting half-implemented contracts.
Alternatives considered: fail-fast validate (rejected — hides downstream errors, forces repeated CI runs); `run` creating the out dir (rejected — side effect without a consumer, pre-implements the report slice); `fetch` parsing the panel to "look real" (rejected — couples the stub to DEC-a data it must not touch); reusing argparse's usage-on-stderr for no-args (rejected — breaks the pinned `tests/test_smoke.py` stdout contract).
Scope: `src/venomtriage/cli.py`, `src/venomtriage/pipeline.py`, README Commands section, the issue-5 test seams R/S/T, and every later caller of `validate_panel` — the report-generation slice (consumes `ValidationResult` + owns `--out` writes) and the real-fetch slice (replaces the stub, must keep exit-code semantics).

---

## 2026-12-03 — Mutation-suite chain selection: `_reference_chain` scope

Issue: 6
Decision: In `tests/test_mutation_suite.py`, `_reference_chain(pdb_path, fasta_path, offset)` supplies the derived reference chain for **AC-1 (FASTA-truncation → `verify_chain_identity`)** and the **unmutated negative control only**. AC-3 (disulfide mutation) resolves its SSBOND chain independently via `pdb_chain_for_accession(committed PDB, "P45639")` per DEC-g; `_reference_chain` is never used to supply AC-3's SSBOND chain. Both chains stay derived — `select_toxin_chain` for identity, `pdb_chain_for_accession` for SSBOND — never hard-coded (DEC-h).
Rationale: DEC-g binds the SSBOND chain to the DBREF-resolved accession chain (`pdb_chain_for_accession`), while DEC-h binds toxin identity to `select_toxin_chain`. AC-1 needs the identity-selected reference chain; AC-3 needs the SSBOND chain from the same PDB. Conflating the two (describing one helper as "shared by AC-1, AC-3, and the negative control") is the consistency defect `@spec-conflict-checker` repeatedly flags after the automated turns.
Alternatives considered: (A) reuse `_reference_chain` for AC-3 (rejected — contradicts DEC-g's DBREF-resolved SSBOND chain and reintroduces assumed-chain semantics); (B) inline the derivation per test and drop the helper (rejected — duplicates logic and invites drift).
Scope: `tests/test_mutation_suite.py`, `specs/issue-6-spec.md` (mutation matrix + `_reference_chain` helper description), and only the issue-6 mutation-suite slice.

---

## 2026-12-03 — SASA adapter: optional `pdb_path`/`mature_seq`, importlib lazy import, chain-scoped ShrakeRupley

Issue: 24

Decision: `compute_sasa(pdb_path=None, mature_seq=None, *, probe_radius=1.4, n_points=100) -> SasaResult` in `src/venomtriage/adapters/sasa.py`. Chain identity and numbering are consumed from `select_toxin_chain` + `map_residues` (DEC-h/DEC-i), never hard-coded. Biopython is imported **inside** the function with `importlib.import_module("Bio.PDB")` / `("Bio.PDB.SASA")` (a literal `from Bio…` AST node would fail the existing all-scope heavy-import pin in `tests/test_adapters.py`), and the `ModuleNotFoundError` hint keeps the exact existing literal naming `pip install venomtriage[structure]`. SASA is computed on the selected chain of `structure[0]` only (isolated chain, not whole-complex occlusion), summed per residue, `round(..., 4)`, emitted in ascending mature-position order; positions absent from model 0 plus `ResidueMap.unresolved` are returned as `SasaResult.unresolved` (reported, never raised). The optional dependency group is `[project.optional-dependencies].structure = ["biopython>=1.81"]` (floor NEEDS VERIFICATION). The adapters seam tests are updated from "stub always raises" to forced-missing + `pytest.importorskip("Bio")` installed tests; `tests/test_report.py` is untouched, so required no-extra CI keeps the exact `missing` census.

Rationale: `select_toxin_chain` requires the mature sequence, so a one-argument `compute_sasa(pdb_path)` can never identify the toxin chain; making both inputs optional (`pdb_path=None`, `mature_seq=None`) preserves the light-spec no-extra call shape (lazy import raises the pinned hint before arity validation) while enabling the real call. Defaulting `pdb_path` is required so the zero-arg `report._probe_module` probe reaches the lazy import and still gets the pinned `ModuleNotFoundError` rather than a pre-import `TypeError` (which would misclassify `sasa` as `present`). `importlib` is the only lazy-import form that satisfies both "heavy deps inside the function" and the existing AST pin, which cannot distinguish module-scope from function-scope imports. Chain-scoped SASA matches the identity unit and avoids making values depend on an unnamed complex; determinism is pinned by model 0, the two Shrake–Rupley parameters and 4-decimal rounding.

Alternatives considered: required `mature_seq` (rejected — contradicts the literal signature and breaks `compute_sasa(path)` missing-extra tests with `TypeError`); required `pdb_path` (rejected — re-introduces the zero-arg `_probe_module` misclassification: `compute_sasa()` would raise `TypeError` before the lazy import and be classified `present`); literal `from Bio.PDB …` inside the function (rejected — fails the all-scope AST heavy-import test); whole-model SASA then extract the chain (rejected as the default — broadens scope to partner-chain occlusion; a separate future issue can add complex-aware SASA); leaving the unconditional stub pins (rejected — impossible once the backend works and would fail the optional `[structure]` job).

Learned: The repo's heavy-import regression pin is an AST walk over the whole source file, so "lazy import inside the function" must be expressed via `importlib` (or `__import__`), not a plain `from` statement. Also, `report._probe_module` calls public callables with zero args and treats any non-`ModuleNotFoundError` as `present`, so the lazy import must precede the `pdb_path`/`mature_seq` validation.

Scope: `src/venomtriage/adapters/sasa.py`, `pyproject.toml` (`[structure]` extra), `tests/test_adapters.py`, `docs/reference.md` §PDB chain identity (remove the stale blanket "SASA and structure metrics are out of scope" claim at line 302) plus §Adapters and the source-layout `sasa.py` note, `docs/limits.md` (qualify "no SASA" to "no SASA is reported" and scope the Phase-1 "structure/MHC adapters are out of scope" sentence to optional adapters), `.github/workflows/ci.yml` optional `structure-extra` job, and every future adapter that lazy-imports a heavy backend listed by the AST pin. The `docs/limits.md` no-adapter-value-in-report claim and report rendering stay with the follow-up report issue.

> Ratification note: the D-1 optional-`pdb_path`/`mature_seq` signature and D-2 chain-isolated SASA scope were adopted from the issue-24 spec's recommended options in the absence of a human ruling (spec-driven-workflow "agent must proceed" path). If overruled, the blast radius is `sasa.py` + `tests/test_adapters.py` only.

> Signature correction (issue-24 automated spec review, turn 2): the Decision above was corrected from `compute_sasa(pdb_path, mature_seq=None, *, …)` to `compute_sasa(pdb_path=None, mature_seq=None, *, …)`. The original required `pdb_path` conflicted with the rationale's import-before-validation requirement: `report._probe_module` calls callables with zero args, so a required positional raises `TypeError` before the lazy import and misclassifies `sasa` as `present`. Required `pdb_path` is now explicitly rejected in Alternatives; no other part of the ruling changed.

---

## 2026-12-03 — SASA report contract: conditional `tables/sasa.csv`, `sasa` report section, six-artifact missing path

Issue: 25

Decision: SASA is reported in its **own additive section** and is never part of the core payload. (1) **Present** (`[structure]` importable, `collect_adapters()` reports `sasa` = `present`): `report.json` gains a top-level `sasa` object `{status: "present", hint: "", backend: {name: "biopython", version: <Bio.__version__>, algorithm: "ShrakeRupley", probe_radius: 1.4, n_points: 100}, inputs: [{accession, path, sha256}], rows: [{accession, position, residue, sasa}], per_accession: [{accession, chain, unresolved}]}`; `report.md` gains `## SASA` between `## Adapters` and `## Tables`; and `tables/sasa.csv` is written with exactly the columns `accession,position,residue,sasa`, panel-row order × ascending 1-based mature `position`, `sasa` as `f"{x:.4f}"`, LF-only. Rows are produced by `compute_sasa` unchanged (issue-24) and validated by `validate_sasa_table` against `SASA_SCHEMA` before any artifact is written. (2) **Missing** (`[structure]` absent): `sasa` is `{status: "missing", hint: <pinned install hint>, backend: null, inputs: [], rows: [], per_accession: []}`, the report.md section states `status: missing` with the reason, and **no `tables/sasa.csv` is written** — exactly the six existing artifacts. A header-only `sasa.csv` is explicitly **not** emitted. (3) `tables/adapters.csv` and the report adapters block keep enumerating adapters via `pkgutil`; `sasa` is `present`/`missing` with no new status values. (4) SASA values never enter `totals`, `reconciliation`, or any core table; the four core CSV schemas and the per-accession row fields are unchanged. (5) Provenance: `backend_provenance(probe_radius, n_points)` reads `Bio.__version__` via `getattr(..., "unknown")` at call time; `inputs` carries the SHA256 over the exact bytes of each PDB the SASA pass reads.

Rationale: The issue's AC-1 (`tables/sasa.csv` on a passing run) and AC-4 (missing extra ⇒ `missing`, core CI green) are only jointly satisfiable if the CSV is conditional on the extra: the required CI job never installs Biopython, and it must keep the six-artifact contract that `tests/test_report.py` and `tests/test_report_cli.py` pin. A header-only missing-mode file would be a seventh artifact in the required gate and would blur "not computed" with "computed, zero rows". Keeping SASA in its own section and out of `totals`/`reconciliation` preserves the C-9 literals (247 / 38 / 19) and the reconciliation gate, because SASA is an adapter-derived, non-reconciling number. Hashing each PDB and recording the backend version and parameters is the issue's provenance requirement: a reader can reproduce or detect drift of an adapter number.

Alternatives considered: (A) always write `tables/sasa.csv`, header-only when missing (rejected — changes the required six-artifact contract and encodes "not computed" as an empty computed table); (B) fold SASA into `tables/composition.csv`-style core tables or into `totals` (rejected — violates the "core payload isolated" constraint and would pull adapter numbers into reconciliation arithmetic); (C) hard-code `Bio.__version__` without a fallback (rejected — a missing attribute would crash the provenance block instead of being labeled `unknown`); (D) a new adapter status value such as `partial`/`error` (rejected — FR-3 keeps the existing `present`/`missing` vocabulary).

Scope: `src/venomtriage/adapters/sasa.py` (`SASA_SCHEMA`, `validate_sasa_table`, `backend_provenance`), `src/venomtriage/report.py` (SASA collection, `sasa` payload section, `## SASA` block, conditional `tables/sasa.csv`), `tests/test_adapters.py`, `tests/test_report.py` (the former "no adapter-derived value" pin and missing-mode SASA assertions), `tests/test_report_sasa.py` (installed-path, skipped without Biopython), `docs/reference.md` §Report/§Adapters, `docs/limits.md`, `README.md` artifact tree, `.github/workflows/ci.yml` (non-required `structure-extra` job only). The required stdlib `ci` job and the `[structure]` extra's declared dependency are unchanged.

---

## 2026-12-03 — Mutation-suite register extended to eight cases for issue 25

Issue: 25

Decision: `tests/test_mutation_suite.py` gains an eighth case, `test_sasa_table_position_out_of_range_raises`, which corrupts a test-local SASA row's `position` to `0` and asserts `validate_sasa_table` raises `SASA table row 0 column 'position' value 0 outside range (1, None)`. The distinctness register (`EXPECTED_MESSAGES["AC-8"]`, `test_distinctness_register`) and `docs/reference.md` §Mutation suite move from seven to eight. The case exercises the issue-25 stdlib `validate_sasa_table` guard only (no Biopython import), so it runs in the required no-extra CI job.

Rationale: AGENTS.md "Testing conventions" requires a mutation case for every added guard. `validate_sasa_table` was added by issue 25 but was only unit-tested in `tests/test_adapters.py`; the register was pinned at seven issue-6 cases, so the dedicated negative-path suite did not exercise the new rejection paths. An eighth case keeps the register the single source of mutation coverage without changing the seven existing messages.

Alternatives considered: (A) add the SASA case only to `tests/test_adapters.py` (rejected — that is the existing coverage the finding says is insufficient, and AGENTS.md points at the mutation suite); (B) replace an existing AC case (rejected — would drop issue-6 coverage); (C) key the new message outside `EXPECTED_MESSAGES` (rejected — breaks the uniform register mechanism).

Scope: `tests/test_mutation_suite.py` (`EXPECTED_MESSAGES`, the new test, `test_distinctness_register`) and `docs/reference.md` §Mutation suite. No production code, fixtures, or required CI dependency change.

---

## 2026-12-03 — SASA finite guard and ninth mutation case

Issue: 25

Decision: `validate_sasa_table` rejects a non-finite `float` (`math.isfinite` false) in any ranged column before the range comparisons, raising `InvariantError` `SASA table row {index} column {column!r} value {value!r} is not finite`. A ninth mutation case, `test_sasa_table_non_finite_sasa_raises`, corrupts a test-local SASA row's `sasa` to `float("nan")` and asserts that message; `EXPECTED_MESSAGES["AC-9"]`, `test_distinctness_register` (range(1, 10), nine entries), and `docs/reference.md` §SASA/§Mutation suite move from eight to nine. The case stays on the stdlib `validate_sasa_table` path (no Biopython import), so it runs in the required no-extra CI job.

Rationale: `NaN` is a `float`, passes the type check, and evades both `value < low` and `value > high` because every comparison with `NaN` is false; without a finite guard a non-finite SASA value would slip past the schema gate and into `tables/sasa.csv`. AGENTS.md "Testing conventions" requires a mutation case for every added guard, and the distinctness register is the single source of mutation coverage.

Alternatives considered: (A) rely on `sasa < low`/`sasa > high` alone (rejected — `NaN` comparisons are false, so it passes); (B) reject non-finite only for `sasa` (rejected — the guard is schema-range generic and also protects any future float range column); (C) add the case only to `tests/test_adapters.py` (rejected — AGENTS.md points at the mutation suite, and the register would miss it).

Scope: `src/venomtriage/adapters/sasa.py` (`import math`, finite check in `validate_sasa_table`), `tests/test_mutation_suite.py` (`EXPECTED_MESSAGES["AC-9"]`, the new test, `test_distinctness_register`), `docs/reference.md` §SASA schema gate and §Mutation suite. No fixtures or required CI dependency change.

---

## 2026-12-03 — MHC-I (`mhcflurry`) adapter feasibility spike: no-go (for now)

Issue: 26
Status: **no-go** (unconditional for the current evidence; re-ruling requires the four reopen conditions below).
Decision: Do **not** add a `mhcflurry` / `[mhci]` adapter now. `src/venomtriage/adapters/mhci.py` stays the stub (`predict_mhci` raises `ModuleNotFoundError` with the pinned hint), `pyproject.toml` gets no `[mhci]` extra, and `docs/limits.md` stays byte-unchanged. Forced next step (FR-8): record the Won't Do closure note at `specs/issue-26-wontdo.md`; the tracker closure is human handoff and is recorded as `NEEDS VERIFICATION`.
Rationale: Four independent blockers, each sufficient on its own. (1) The model-weight licence is unstated and therefore unknown; it cannot be assumed permissive (FR-2). (2) No stable per-file SHA256 pin was obtained, and the extdocs release pin `2.5.34` does not resolve on the index this sandbox sees, so AC-3 is not met (FR-3). (3) The CPU two-run equality is not executed: `mhcflurry`, `torch` and `Bio` are not importable here, so the determinism claim would be unverified (FR-4). (4) `docs/limits.md` lines 13 and 41 are absolutes ("no MHC binding", "no other adapter-derived value is rendered") that a go would contradict; an unchanged limits file forces no-go (FR-6, NFR-5). The code licence is permissive (Apache-2.0 per extdocs), so the blocker is the weights and the unverified pin, not the code.
Reopen conditions (all four required for a future **go** under a new dated block): (R1) the weight-bundle licence is stated with an SPDX identifier or explicit redistribution/use terms, recorded with source URL and retrieval date; (R2) the exact `mhcflurry` release and the 2.3.0 weight bundle are pinned, every extracted file is SHA256-listed, and `sha256sum -c` passes offline with `OPENVAX_OFFLINE=1 DATACACHE_OFFLINE=1`; (R3) the CPU recipe below is executed with two identical runs on a recorded machine; (R4) the narrow `docs/limits.md` amendment quoted in "Scientific framing" is applied in a reviewed change.
Alternatives considered: (A) conditional-go with an implementation issue now (rejected — would ship a stub-to-real adapter while weight licence and pin are unknown; violates NFR-3 and the "decide, don't guess" rule); (B) go with an unchanged `docs/limits.md` (rejected — FR-6 makes that internally inconsistent); (C) vendor the weights into the repo (rejected — weights are never committed, NFR-3/NFR-6); (D) try an unpinned runtime download (rejected — violates NFR-3 pin-and-checksum). The no-go is the spec's own default when the evidence is incomplete.

Licence (code): `mhcflurry` — Apache-2.0 (SPDX `Apache-2.0`), per extdocs (README "License" section; LICENSE = Apache License 2.0), retrieved 2026-12-03. Release-metadata re-check of the pinned wheel: NEEDS VERIFICATION. Permissive, not a blocker.
Licence (model weights): bundle `models_class1_presentation`, release 2.3.0 — terms **not stated** in mhcflurry docs or README; SPDX **UNKNOWN** — NEEDS VERIFICATION. Treated as restrictive/unknown, not permissive (FR-2). Blocker (R1).

Offline pinning: exact pin = NEEDS VERIFICATION. The index visible to this sandbox lists `mhcflurry` 2.5.31 and 2.5.35 with 2.5.32–2.5.34 absent (extdocs pin), so the pin is unstable as recorded. Weight-bundle per-file SHA256: NEEDS VERIFICATION (docs say catalogue checksums exist for 2.3.0 and `mhcflurry downloads info models_class1_presentation --verify` checks them, but no per-file values are enumerated). Verify-before-use procedure (designed, not executed): fetch once on a networked maintainer box, hash each extracted file into a committed `mhci-weights.sha256` list (hashes only, never weights), then in use run `OPENVAX_OFFLINE=1 DATACACHE_OFFLINE=1 sha256sum -c mhci-weights.sha256` before any `Class1PresentationPredictor.load()`; any mismatch aborts. Status: PARTIAL — AC-3 not satisfied; see Follow-up.

CPU determinism: flags `torch.use_deterministic_algorithms(True)` (no `warn_only`, so no silent fallback), `torch.set_num_threads(1)`, fixed seed 42 (`mhcflurry.common.configure_random_seed`, `configure_pytorch`; signatures NEEDS VERIFICATION), env `PYTHONHASHSEED=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUBLAS_WORKSPACE_CONFIG=:4096:8`, allele list `sorted(predictor.supported_alleles)`, tiling order = panel row order, then start position ascending, then sorted allele. Two-run equality: **NOT executed** — NEEDS VERIFICATION; infeasible here because the required runtime is not installable offline (FR-7, no-dependency spike). Follow-up command: `for r in a b; do PYTHONHASHSEED=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUBLAS_WORKSPACE_CONFIG=:4096:8 python -m venomtriage.mhci_recipe --out /tmp/mhc-$r.csv; done && cmp /tmp/mhc-a.csv /tmp/mhc-b.csv` (module name is hypothetical until the implementation issue). Residual nondeterminism recorded: reproducibility only for same software + hardware; cross-version/hardware equality not guaranteed; `use_deterministic_algorithms` misses in-place ops on overlapping tensors and `out=` aliasing; a fixed seed alone does not guarantee identical weights across devices/dependencies/numerics (extdocs warning); float output must be rounded to a fixed precision before comparison. MHC output must stay out of the required gate.

CI shape: future `mhci-extra` job, non-required (`continue-on-error: true`), mirroring `structure-extra` in `.github/workflows/ci.yml` (lines 25–39): `pip install -e '.[mhci]'` then `python -m pytest tests/test_adapters.py -k mhci -v`. Specified only; NOT added here (the implementation issue adds it). Required `ci` job and `make ci` unchanged: stdlib, `pip install pytest` + `pip install -e .` + `venomtriage --version` + `make ci`. Not a required check.

Scientific framing (36–74 aa toxins): 9-mer tiling gives L−8 windows — **28** for 36 aa and **66** for 74 aa (enumeration-verified). Predictions per peptide = (L−8) × A alleles with A fixed by the sorted allele list. 9-mer tiling and allele selection are **model inputs, not validated predictions**; any MHC-derived value is an unvalidated model input with backend provenance, never a venomtriage prediction. `docs/limits.md` **unchanged**: header lines 3–4 ("not a predictor, not a validated model, and makes no clinical claims") present; line 13 "no activity, no MHC binding." and line 41 "no other adapter-derived value is rendered." are the absolutes a go would have to amend. Proposed (NOT applied) narrow amendment: (a) line 13 → "no activity. venomtriage predicts no MHC binding; when `[mhci]` is installed, an upstream model's binding output may be rendered only as an explicitly unvalidated model input with backend provenance."; (b) line 41 → "…; beyond SASA, `[mhci]`-gated values may be rendered under the same provenance discipline as SASA (backend name, version, weight-bundle id, input SHA256). No other adapter-derived value is rendered." Lines 3–4 stay byte-identical; no clinical or activity claim.

Evidence table:

| Claim | Source / version / hash | Status |
|-------|-------------------------|--------|
| `mhcflurry` code licence Apache-2.0 | extdocs §mhcflurry; github.com/openvax/mhcflurry README + LICENSE; retrieved 2026-12-03 | recorded (not re-fetched offline) |
| `mhcflurry` docs version 2.5.34 / install `>=2.5,<2.6` | extdocs §mhcflurry (https://openvax.github.io/mhcflurry/) | recorded; pin 2.5.34 NOT on sandbox index (lists 2.5.0–2.5.31 and 2.5.35; 2.5.32–2.5.34 absent) — NEEDS VERIFICATION |
| Weight bundle `models_class1_presentation` 2.3.0 | extdocs §mhcflurry | recorded |
| Weight licence / SPDX | none stated in docs or README | NEEDS VERIFICATION (unknown) |
| Per-file SHA256 of weights | not enumerated in docs | NEEDS VERIFICATION |
| `torch.use_deterministic_algorithms(mode, *, warn_only=False)` | https://docs.pytorch.org/docs/2.15/generated/torch.use_deterministic_algorithms.html (extdocs, 2026-12-03) | recorded |
| torch licence BSD-3-Clause-style | extdocs §torch | recorded |
| pandas 3.1.2 BSD; scikit-learn 1.9.1 BSD; matplotlib 3.11.2 PSF-based | extdocs §pandas/§scikit-learn/§matplotlib | recorded; resolved pins NEEDS VERIFICATION |
| TensorFlow in mhcflurry deps | handover risk flag only; not in extdocs | NEEDS VERIFICATION |
| `pip download mhcflurry==2.5.34 --no-deps` | offline sandbox attempt: "No matching distribution" | recorded (failed) |
| Two-run CPU equality | not executed (`mhcflurry`/`torch`/`Bio` not importable, 3/3) | NEEDS VERIFICATION |
| 9-mer count 36 aa → 28; 74 aa → 66 | enumeration of L−8 windows | verified (arithmetic) |
| `docs/limits.md` header + lines 13, 41 | committed file, grep-verified | verified |
| #25 repo evidence (sasa.py, `[structure]`, `structure-extra`, 2026-12-03 SASA entries) | repo files, read at S1 | verified (repo); #25 tracker closure NEEDS VERIFICATION (human) |
| Tracker: file follow-up / Won't Do closure of #26 | not queried (offline) | NEEDS VERIFICATION (human handoff) |

Follow-up (offline-safe, FR-8): **no-go** → Won't Do closure note at `specs/issue-26-wontdo.md` (rationale, reopen conditions R1–R4). Tracker closure of #26 as Won't Do: NEEDS VERIFICATION (human handoff). Confirming #25 closed: NEEDS VERIFICATION (human handoff). No follow-up implementation issue is filed on a no-go. Re-ruling checklist = R1–R4 above.

Scope: Decision-only. Binding rulings cited, not re-derived: 2026-12-01 CI lint gate (`compileall`, stdlib-only); 2026-12-01 packaging (`setuptools.build_meta`, `pythonpath`); 2026-12-01 fixture provenance (SHA256 over committed bytes); 2026-12-03 SASA adapter (optional extra, `importlib` lazy import, AST pin); 2026-12-03 SASA report contract (`structure-extra` non-required job shape). Files this ruling binds: `decisions.md`; `specs/issue-26-*` (git-ignored working state, not committed); `src/venomtriage/adapters/mhci.py` (unchanged); `pyproject.toml` (unchanged); `docs/limits.md` (unchanged); `docs/reference.md` (unchanged — the §Adapters "`[mhci]` extra is still undefined" note remains true on a no-go); `.github/workflows/ci.yml` (unchanged). DoD-12 (coverage ≥ 80%) — N/A: no executable file changes (Markdown only). `make ci` run as a regression gate only.

---

## 2026-12-03 — MHC-I (`mhcflurry`) spike, issue 26, pass 2: offline pin verified; no-go unchanged

Issue: 26
Supersedes in part: the "Offline pinning" paragraph and blocker (2) of the earlier block `## 2026-12-03 — MHC-I (`mhcflurry`) adapter feasibility spike: no-go (for now)`. This pass also corrects these stale claims in that earlier block: (a) the "committed `mhci-weights.sha256`" hash-list location (~line 246) — actual is the git-ignored `specs/issue-26-weights.sha256`, embedded here; (b) the evidence-table rows still reading NEEDS VERIFICATION for the 2.5.34 pin and per-file SHA256 (~lines 259, 262) — superseded by the verified 2.5.35 pin; (c) the `Status: PARTIAL` pinning line (~line 246); and (d) reopen condition R2's original wording (~line 240), which mis-attributes `OPENVAX_OFFLINE=1 DATACACHE_OFFLINE=1` to `sha256sum` (those env switches apply to a future `mhcflurry` load, not to hashing) and the ci.yml line-range "25–39" (actual 25–40). That block is not edited (FR-9); this dated entry is the amendment.
Status: **no-go** (unchanged). Blocker (2), the pin/checksum, is narrowed: the pin and the 44/44 local SHA256 check are verified, but R2's offline/runtime-switch run remains OPEN. Blockers (1) weight licence, (3) executed determinism and (4) unchanged `docs/limits.md` still stand.
Decision: AC-3 / FR-3 / DoD-4 is **PARTIAL** with a verified pin and local checksum: `mhcflurry==2.5.35` with weight bundle `models_class1_presentation` release 2.3.0, every extracted file SHA256-listed below, and verify-before-use by `sha256sum -c` (44/44 verified locally; the offline/runtime-switch run remains OPEN under R2). The ruling stays **no-go** because the weight licence is still unknown (reopen R1), two-run CPU equality is still not executed (R3), and `docs/limits.md` is still unchanged (R4). `src/venomtriage/adapters/mhci.py`, `pyproject.toml`, `docs/limits.md`, `docs/reference.md` and `.github/workflows/ci.yml` remain unchanged. Forced next step is unchanged (FR-8): Won't Do closure note at `specs/issue-26-wontdo.md`, with the tracker closure marked `NEEDS VERIFICATION` (human handoff).
Rationale: (a) The extdocs pin `2.5.34` does not resolve: `pip index versions mhcflurry` (2026-12-03) lists `2.5.35` as the latest release, and `2.5.34` is absent. Its replacement is `2.5.35`, whose PyPI JSON (`https://pypi.org/pypi/mhcflurry/2.5.35/json`) gives the wheel and sdist digests below. (b) The `2.5.35` wheel bundles `mhcflurry/downloads.yml` with `current-release: 2.3.0`, and lists `models_class1_presentation` in release 2.3.0 with `sha256: 768e3608…614db` and `size: 160356140`. The release-2.3.0 tarball was downloaded from the GitHub release URL and matched that SHA256 and size exactly. The GitHub release-asset digest and the release's `SHA256SUMS` asset give the same value, so four sources agree. (c) Verify-before-use was executed on the extracted tree: `sha256sum -c` passes 44/44; a one-byte mutation of `models/weights.csv` in a scratch copy makes it fail with `FAILED` and rc=1. Passing this check does not make the ruling a go, because the weight licence is still unstated.
Alternatives considered: (A) keep the `2.5.34` pin (rejected: absent from the index); (B) pin `2.5.31` (rejected: `2.5.35` is the newest index release and the one whose bundled catalogue names weights 2.3.0; `2.5.31` was not checked); (C) flip to conditional-go on pinning alone (rejected: R1, R3 and R4 still block, and FR-2 forbids assuming an unknown weight licence is permissive); (D) run `mhcflurry downloads info models_class1_presentation --verify` after installing `mhcflurry` (deferred: it would install the heavy torch runtime into the environment; the catalogue covers the archive SHA256; the 44 per-file digests are self-generated from the extraction of the archive whose SHA256 matches the catalogue, so `sha256sum -c` confirms the tree matches that verified extraction, and the native command is recorded as a follow-up).
Licence (code, re-verified this pass): `mhcflurry` 2.5.35 wheel METADATA `License-Expression: Apache-2.0`, with `licenses/LICENSE` = Apache License 2.0; GitHub API repository licence `Apache-2.0` (`https://github.com/openvax/mhcflurry/blob/master/LICENSE`), retrieved 2026-12-03. Permissive; not a blocker.
Licence (model weights, re-checked this pass): no terms found in the 2.3.0 release body, `downloads.yml`, the 2.5.35 wheel, the 44 bundle files (no licence, notice or readme file), or the repository tree (only `LICENSE`, which covers code). Status: **UNKNOWN, NEEDS VERIFICATION** (reopen R1). Treated as restrictive, not permissive (FR-2). Retrieved 2026-12-03.
Offline pinning (verified this pass; NOT committed, all downloads kept under `/tmp/opencode/dl`):
- `mhcflurry` release: **2.5.35**. Wheel `mhcflurry-2.5.35-py3-none-any.whl`, 594681 bytes, SHA256 `9e0d828f509e126bc90284941be9aea10c2fe91bbef44fda30551e33896364af`. Sdist `mhcflurry-2.5.35.tar.gz`, 883264 bytes, SHA256 `86f275fd092ab968448be936509dfc90571b8d89af29b2dff393099e6a689fd7`. Requires Python >=3.11.
- Weight bundle: `models_class1_presentation`, release **2.3.0**, archive `models_class1_presentation.20260928.tar.bz2`, 160356140 bytes, SHA256 `768e360832b3d45dfe9d5e8cde4ffcb90abdb87773ca65f3a86ba7cc20f614db`, URL `https://github.com/openvax/mhcflurry/releases/download/2.3.0/models_class1_presentation.20260928.tar.bz2`.
- Per-file SHA256 of the 44 files extracted from that archive (paths relative to the archive's extraction root; `sha256sum` format; the same list is kept git-ignored at `specs/issue-26-weights.sha256`, hashes only, never weights):
```
e56b514caa224e38258c633f2f611a475ba814b93e0965724d127b16bf9b3238  models/GENERATE.sh
0967249e8d73dc06a675ecfafae71f03f90d13a274bb1c0122140d22d521df8a  models/affinity_predictor/allele_sequences.csv
ebee03e6c88ed6ed768953196dd48e3c1e410abd72ce5729867410776a965ad6  models/affinity_predictor/info.txt
5e749c5b9da19ee2b0467aa2486b447a9e2971b13f7954a803f75f93fc12d56e  models/affinity_predictor/manifest.csv
9cb4ee611dfce6b7f8c3365bd420546ef4f05e91af3e18ef58abec4dbd30df2b  models/affinity_predictor/percent_ranks.json
80bcdf5c250ce9954524b7bffccf80f030add9e9a090dd61bed0380f55652980  models/affinity_predictor/pseudosequences.mhcflurry.39aa.csv
842afffc5d56629608adf61508a5693787a09345216dd361a353476ef7f60565  models/affinity_predictor/weights_PAN-CLASS1-1-023e475ab69a6b2e.npz
c804b5a4945df017d6c85160c51a51b49014cc435cae8cb97d7df11fa48f7e19  models/affinity_predictor/weights_PAN-CLASS1-1-21872705eecbad28.npz
fc3c2ca844fdcbd37af9f46e9ef818d91fd9ba30b46d75999ecb05de665900c7  models/affinity_predictor/weights_PAN-CLASS1-1-5c21c209aa71dcbe.npz
8d500ec31eeb23e15bef14e913256a78fb9dca7aecd80ddff74876e601619e3f  models/affinity_predictor/weights_PAN-CLASS1-1-5e8cfd8467919f6a.npz
fd9599b56c8aab097377e803b55d5f8d3ffc0bf3150521ffaa0ee6d97ea646f2  models/affinity_predictor/weights_PAN-CLASS1-1-a1852d5c4dd657ba.npz
64580b7f7ae5d1178c88f47108cd309f2ddd140f23d080070344fc13733dc221  models/affinity_predictor/weights_PAN-CLASS1-1-b8cfcfd3e5868e3d.npz
2aa1a0f6493ab89718e1a1da789864aa1195ca3db0805ab07c5265b0959dc664  models/affinity_predictor/weights_PAN-CLASS1-1-c734d88715df1670.npz
57ce2368b733ec79ef5bd2014e59dbae2c8e8e6878ad720e46f63ef74d533312  models/affinity_predictor/weights_PAN-CLASS1-1-e7ade34181bb9774.npz
8a8d098b259fdc8d44647748d80543208e084b2fc34924a21667592efae02856  models/affinity_predictor/weights_PAN-CLASS1-1-edb7484c5406eaca.npz
6bdb3ed4ecf0a4d9e1fe525fc1e29eac03740c2a5d943d65fb40d3afa3231d18  models/affinity_predictor/weights_PAN-CLASS1-1-f38e10af5757cedc.npz
72fd23175ee80150e7aa4c2b3a539747f54fc33972fac5c5fcfb1790cd639821  models/affinity_predictor/weights_PAN-CLASS1-1-f54dfdc7a7f34534.npz
da310aad1251ea225af7f8e9330266fb13bc7aee4b67e4dfd55c3aff55bc7468  models/affinity_predictor_train_data.csv.bz2
d262b457324fab4a55e32fec7c03fb557f7207428584c1bbece4e00f97bac11b  models/inference_export.json
bf943067a3cec7faf51b5d0bc9d25dbee3f470d7f3ab0286ec6756d16687383e  models/info.txt
39e53c5ea6ad30d19f59b9822e47832d8b154cd8b28d5a8cab365540fb40e233  models/percent_ranks.json
77a1ae374699083b72bf668ea683ccfb6ef7234a876d1971cd3e72c19605c870  models/processing_predictor_no_flank_train_data.csv.bz2
f4cd17561199ff17cfbca9c0d12916a83ea2b417837ab07d092551437a4d64bf  models/processing_predictor_with_flanks/info.txt
57d305002b9924375a9e399684f9e7e6dc08ca6b5af40486d92575e09cc76a7e  models/processing_predictor_with_flanks/manifest.csv
7acbffb7a61d613bf82540ed106d049f32910a77173b33e828f34d0b0dc0e81f  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-0-8ad35a033762a838.npz
c82a5f95ee7e206265467d9bdfab92daa84535b3e6319a0cfa613048ebd07898  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-1-9192668617f23d74.npz
1868756ee5f729f5fdf96276036bab5c7bf4205478717d6d720c8a80e618f24f  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-2-1e4fb6ad31df3e22.npz
305a7085814fc24f849ac556710f723b78dcd97cf3fe3f30b8bde9be7fe87cf3  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-3-8bc0e3428d0e5cf2.npz
dc134e9b4774adc8117c9d505a055b3550c18454c829b29f6ab12563398c08e5  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-4-75375b3a41044ed1.npz
058a0b4409b6f25347a48c4bfa410e98d25d937c4182658ec1967caa37652094  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-5-76db7593e8038320.npz
c5182c629bd4928d00b01ceb58c19c5fa0d6a555fe2e4ea61c4eca17a73b40ec  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-6-658c7b4255f233d8.npz
fecc6950b92f07a022baf2214edfe05877af803ea94b515e8003e889601ed871  models/processing_predictor_with_flanks/weights_CLEAVAGE-CLASSI-7-4536fc3d6ab474bd.npz
2431ef4636bb0862136aaade1882dd53d5c0409d4707f6129c318045bebdb46d  models/processing_predictor_with_flanks_train_data.csv.bz2
f4cd17561199ff17cfbca9c0d12916a83ea2b417837ab07d092551437a4d64bf  models/processing_predictor_without_flanks/info.txt
93a2ed30e31a905cc30eefdbfea38743fdfa0265857569d5d39d4accb0f4c35f  models/processing_predictor_without_flanks/manifest.csv
ffc2e34d1970054886dee3a8ba1455f5d901c7fdf9bad0cb0dc1749fb2116b4a  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-0-cc22ef7c55f2731b.npz
977aae98fd2bd8d56cb24b0bd4d19323d15da512419f6824ac4048ddd6ae0517  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-1-64371e63390e16fe.npz
28bab3620e5ca4b64510a5198a121cb37bcebd92b5e4921262bfeb8a3f204b2c  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-2-3b5d5a81459aef7a.npz
21c310755e0a2fa8c5b684b40f63179bf897f20f07ecd15962f2ca60346d2375  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-3-d3a2e835a1e6756e.npz
98dfda6df43ff0753681588a4b089db0f0566589f755fe98161aab0fe3ab9d4c  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-4-65673d67bc4de23d.npz
9e89488c5787d72fd0a1d8463138e85e1b4278c5225fc2229f3bc048af64c2a5  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-5-8ef6d765fb1b4b27.npz
39cde64d0df86661ec46166b68010968e64e0263c0fdf9cbe9b0fa16c8a61021  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-6-0746724132d39a58.npz
dc9be1251c79b6588e9288f38f9f7f75ad6d80eab5d33b6236c751d61e1ebd6b  models/processing_predictor_without_flanks/weights_CLEAVAGE-CLASSI-7-94cc1cdf0256677d.npz
ce91f12e0d6f437ed5477d55fd9df81bef6bdb5a70344be8c6a9f71bd83402fd  models/weights.csv
```
- Verify-before-use (no network): `tar -xjf models_class1_presentation.20260928.tar.bz2 -C <dir>`, then copy the git-ignored hash list (also embedded above) to the extraction root as `mhci-weights.sha256` with `cp specs/issue-26-weights.sha256 <dir>/mhci-weights.sha256`, then `(cd <dir> && sha256sum -c mhci-weights.sha256)`. The authoritative committed source is the fenced hash list embedded in this block, extractable with ``awk '/^```$/{f=!f;next} f' decisions.md > <dir>/mhci-weights.sha256`` scoped to this block's fence, so the check works from committed content alone. It MUST report 44 `OK` before any `Class1PresentationPredictor.load()`; any `FAILED` aborts. Executed this pass: 44/44 OK on the clean tree; rc=1 with `./models/weights.csv: FAILED` on a mutated scratch copy. Network isolation was not demonstrated (`unshare -rn` returned "Operation not permitted"); the check is local hashing with no network call. `OPENVAX_OFFLINE=1 DATACACHE_OFFLINE=1` (extdocs) are the runtime switches for a future `mhcflurry` load and were not exercised, since `mhcflurry` is not installed.
Status (AC-3 / FR-3 / DoD-4): **PARTIAL** — pin, weight bundle and per-file SHA256 recorded; verify-before-use executed locally (44/44); the offline/runtime-switch run is NOT exercised (R2 OPEN).
CPU determinism (unchanged from the earlier block, restated for the reopen checklist): recipe `torch.use_deterministic_algorithms(True)` (no `warn_only`), `torch.set_num_threads(1)`, seed 42, `PYTHONHASHSEED=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUBLAS_WORKSPACE_CONFIG=:4096:8`, allele list `sorted(predictor.supported_alleles)`, tiling order = panel row order, then start position, then sorted allele. Two-run equality: **NOT executed**, `NEEDS VERIFICATION` (reopen R3). Pass 2 did not install `torch`/`mhcflurry` (heavy runtime, outside the no-dependency spike). Residual nondeterminism as in the earlier block.
CI shape, scientific framing, `docs/limits.md`: unchanged from the earlier block. `docs/limits.md` is byte-unchanged, so the ruling remains no-go (reopen R4).
Alleles: the full `sorted(predictor.supported_alleles)` set of the pinned 2.5.35 release, unfiltered — no population or panel-specific selection is claimed; any narrower selection is deferred to the follow-up implementation issue.
Reopen conditions after pass 2: R1 (weight licence stated with SPDX or terms, source and retrieval date) — OPEN; R2 (exact release and 2.3.0 weight bundle pinned, per-file SHA256 listed, `sha256sum -c` passes offline) — **44/44 `sha256sum -c` locally; offline/runtime-switch run NOT exercised (OPEN)**; R3 (CPU recipe executed with two identical runs on a recorded machine) — OPEN; R4 (narrow `docs/limits.md` amendment applied in a reviewed change) — OPEN.
Evidence table (pass 2):

| Claim | Source / version / hash | Status |
|-------|-------------------------|--------|
| `mhcflurry` 2.5.34 pin resolves | `pip index versions mhcflurry` (2026-12-03): latest 2.5.35; 2.5.34 absent | refuted; replaced by 2.5.35 |
| `mhcflurry` 2.5.35 wheel SHA256 | `pip download` + PyPI JSON digest `9e0d828f…64af` (equal) | verified |
| `mhcflurry` 2.5.35 sdist SHA256 | PyPI JSON digest `86f275fd…fd7` (downloaded file equal) | verified |
| Code licence Apache-2.0 | wheel METADATA + `licenses/LICENSE`; GitHub API `spdx_id: Apache-2.0` | verified |
| Weight bundle 2.3.0 catalogue entry | `downloads.yml` in the 2.5.35 wheel (`current-release: 2.3.0`) | verified |
| Weight bundle archive SHA256 | downloaded archive `768e3608…614db`, size 160356140 = catalogue = GitHub asset digest = release `SHA256SUMS` | verified (four sources) |
| Per-file SHA256 (44 files) | `sha256sum` over the extracted archive; `sha256sum -c` 44/44 OK; mutated copy FAILED rc=1 | verified (local) |
| Weight licence / SPDX | none in release body, `downloads.yml`, wheel, bundle files, repository tree | UNKNOWN — NEEDS VERIFICATION (R1) |
| Two-run CPU equality | not executed (runtime not installed in this spike) | NEEDS VERIFICATION (R3) |
| `docs/limits.md` unchanged | `git diff` empty for the file | verified; forces no-go (R4) |

Follow-up (offline-safe, FR-8): unchanged. Won't Do closure note at `specs/issue-26-wontdo.md` (updated this pass to cite the verified pin); tracker closure of #26 as Won't Do: NEEDS VERIFICATION (human handoff). Confirming #25 closed: NEEDS VERIFICATION (human handoff).
Code review (DoD-14): the review in this workflow happens in the pipeline's dedicated review phase after the DoD gate. This pass does not self-approve; the "code review approved" item is recorded as pending that phase (NEEDS VERIFICATION).
Scope: `decisions.md` only (one appended dated block). Git-ignored working state updated: `specs/issue-26-wontdo.md`, `specs/issue-26-weights.sha256`, `specs/issue-26-progress.md`. Downloads live only under `/tmp/opencode/dl` and are not committed. Model weights are not committed (NFR-3). No code, test, fixture, packaging, CI or `docs/` change. DoD-12 (coverage) N/A: Markdown-only change.
