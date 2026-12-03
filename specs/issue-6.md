# issue-6
<!-- Source: GitHub Issue #6 https://github.com/Gasta88/venomtriage/issues/6 -->
## Title
Adapter stubs + mutation test suite

## Body
## User story
As a developer, I want a mutation test suite that corrupts each invariant fixture and asserts the specific error, so that silent data corruption like F1 (fabricated tables) and F5 (wrong PDB) is structurally impossible.

## Goal
Corrupt one fixture per invariant (7 mutations: chain arithmetic, composition, disulfide, structure identity, coordinate mapping, table schema, totals reconcile) and assert the specific `InvariantError`. SASA and MHC-I adapter stubs raise `ModuleNotFoundError` with install hints.

## Constraints
- Each mutation must trigger a specific, distinct error message
- Mutation suite runs in CI (`make ci`)
- Adapter stubs must not import heavy dependencies (no TensorFlow, no FreeSASA)

## Out of scope
- Real adapter implementations
- Network fetch

## Blocked by
- #2
- #3
- #4

## Acceptance criteria
- [ ] Mutation for chain arithmetic: corrupts fixture length, asserts specific `InvariantError`
- [ ] Mutation for composition: adds unknown residue, asserts specific `InvariantError`
- [ ] Mutation for disulfides: changes Cys to Ser at disulfide position, asserts specific `InvariantError`
- [ ] Mutation for structure identity: swaps PDB to wrong structure (1YI7 case), asserts specific `InvariantError`
- [ ] Mutation for coordinate mapping: adds residue not in mature chain, asserts specific `InvariantError`
- [ ] Mutation for table schema: removes required column, asserts specific `InvariantError`
- [ ] Mutation for totals reconcile: changes summary total, asserts specific `InvariantError`
- [ ] `sasa.py` and `mhci.py` raise `ModuleNotFoundError` with install hint
- [ ] `make ci` runs full mutation suite

## Foundry fit
- Fit: yes
- Why: Mutation tests are CI-executable, deterministic, no external dependencies
- Needs before Ready: none
- Verification: `make ci` passes (includes mutation suite)

## Context
This is the test that would have caught F1 (fabricated tables produced credible-looking conclusions) and F5 (wrong PDB accepted silently). Each of the 7 invariants gets one mutation that corrupts a fixture and asserts the specific `InvariantError`. Adapter stubs prove the isolation pattern — they raise `ModuleNotFoundError` when dependencies are missing, with clear install hints. Out of scope: real adapter implementations, network fetch.
Vision source: https://app.notion.com/p/venomtriage-Build-Handover-41c72d662ff381cbb5c7e16530e6c7a9 (as of 2026-11-29)
