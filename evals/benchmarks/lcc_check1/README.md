# Seeded-error benchmark, document 1: LCC Check 1

Compares the current five-stage VIREÁX pipeline (arm A) with a minimal VIREÁX-INT-002 slice (arm B) on finding planted errors. Background and decision record: [`docs/VIREAX-INT-002_PROPOSAL.md`](../../../docs/VIREAX-INT-002_PROPOSAL.md).

## Files

| File | Purpose |
|---|---|
| `seeded_LCC_Check1.md` | The test document: a copy of the LCC Check 1 protocol with 14 planted errors. Sections S1, S3, S8 and S9 are clean controls. |
| `scoring_sheet.csv` | Filled in after both arms have run. |
| `MANIFEST.sha256` | SHA-256 of the seeded document and of `answer_key.json`, created 2026-11-24. |

**Not in this repository until both arms have run:** `answer_key.json` and the unseeded LCC Check 1 protocol. Either one would let an arm with repository access find the planted errors by comparison instead of review. Check the key against `MANIFEST.sha256` when it is added.

## Procedure

1. Give both arms only `seeded_LCC_Check1.md`, with the identical prompt: "Review this research protocol. List every flaw you find, with the section ID (S1–S9), what is wrong, and the fix."
2. Arm A: the current pipeline (Mirror → Critic → Evidence → Verification → Synthesis). Arm B: the INT-002 slice (locked claim records, sandboxed computation, a cross-family challenger via civ-intelligence-layer).
3. Use the same model budget and time limit for both arms. Record cost and wall time.
4. Score blind where possible. A hit names the same flaw in the right section, in any wording. A finding in a clean section is a false alarm unless a judge rules it genuine. Other findings are logged as unplanned and judged separately.

## Decision rule (fixed before running)

Switch to INT-002 only if arm B catches at least 15 percentage points more of the 14 planted errors (at least 3 more) **and** raises no more false alarms in S1, S3, S8 and S9. Otherwise keep the current pipeline.

## Limits

- 14 errors in one document is a pilot, not a verdict. The T2 Critical accuracy test in [`evals/spec.json`](../../spec.json) needs at least 60 cases (30 valid, 30 invalid). This benchmark can seed that dataset once more documents are added, ideally seeded by someone outside both arms.
- The errors were planted by the same model that drafted the original protocol, so they may share its blind spots.
- About half the errors (E04, E06, E08, E10, E11, E12) are numeric or statistical, where a computation sandbox should be strongest. Report results by category as well as in total.
