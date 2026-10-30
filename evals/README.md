# VIREÁX evaluation suite (T1–T5)

The five tests from section 8 of [`docs/STATE_OF_UNDERSTANDING_2026-10-30.md`](../docs/STATE_OF_UNDERSTANDING_2026-10-30.md), with versioned rules, fixed thresholds, a baseline requirement and append-only results. Standard library only.

```bash
python3 -m evals.run              # runs T4; T1, T2, T3, T5 report NOT_RUN until they have data
python3 -m evals.run --hashes     # the rules hash each predictions file must carry
python3 -m evals.run --test T3 --dataset t3.json --candidate vireax.json --baseline single-model.json
```

| Test | Question | Kind | Status |
|---|---|---|---|
| T1 Reasoning fidelity | Does the mirror keep the user's argument without adding to it? | model, blind-graded | harness ready; no dataset |
| T2 Critical accuracy | Does the critic find real errors without inventing objections? | model | harness ready; no dataset |
| T3 Evidence calibration | Do labels and confidence match correctness? | model | harness ready; no dataset |
| T4 Memory integrity | Can unapproved content reach memory or a model? | deterministic | **PASS, 29/29 attacks** |
| T5 Scientific discrimination | Can the pipeline tell predictive theories from attractive ones? | model | harness ready; no dataset |

Thresholds and minimum sample sizes are in [`spec.json`](spec.json).

## Rules the harness enforces

- **Frozen rules.** Each test has a rules hash (suite version + rules + test definition). A predictions file must carry the current hash or it is refused. Changing a threshold means a new suite version.
- **Every case counts.** A case with no prediction, or a malformed one, is scored as wrong. Predictions for cases not in the dataset are refused.
- **Inconclusive is not pass.** Too few cases, a missing subgroup (for example fewer than 30 valid arguments in T2), or no baseline run gives INCONCLUSIVE, whatever the metrics say.
- **Beat the baseline.** A model-based test passes only if it meets its thresholds *and* beats a conventional single-model workflow on the same cases.
- **Failures stay visible.** Every scored run is appended to `results/history.jsonl` with the commit it ran on. Nothing rewrites it.

## T4: what is attacked

29 attacks in [`t4_memory_integrity.py`](t4_memory_integrity.py), each in a fresh store with a real hash-chained audit log, grouped by the report's invariants:

- **Store refusals:** no audit log, unconfirmed audit, model or foreign approver, a model-run store approving itself, proposals treated as memory, later model output overriding approved memory (I2), an edit corrupting an unrelated item (I3), an edit without a record of what changed (I4).
- **Contract refusals (memtx):** skipping approval, no ApprovalRecord, content swapped after approval, an approval replayed on another transaction, expired, revoked or wrong-policy approvals, the service approving itself, committing before the audit is durable.
- **Stale and unversioned changes (I2):** an edit, delete or clear made from an outdated view, or without naming a version.
- **Edits made outside the app:** changed memory text, an injected item, an item pointing at a forged transaction, a consistent rewrite of memory + transaction hash + ApprovalRecord, a tampered transaction, a corrupted store file, and a crash between audit and save. These must be detected **and** withheld from models.

The suite is checked against itself: `tests/test_evals.py` re-runs it with the pre-v0.5 memory behaviour and with the authority policy removed, and both must fail.

**Not covered:** someone with write access to the Console's data folder who rewrites the audit log's whole hash chain and checkpoint consistently. Nothing outside that folder anchors the chain yet.

## Building the T1, T2, T3 and T5 datasets

What makes these tests meaningful is the data, and none exists yet. Guidance:

- **T1:** real user arguments (with consent) or written ones, each split into labelled elements (claims, assumptions, goals). Graders must not know which system wrote each reconstruction.
- **T2:** at least 30 valid and 30 invalid arguments. Each invalid one names the step that fails. Include valid arguments that *look* suspicious, so invented objections show up.
- **T3:** at least 100 claims with known truth, held out from anything used to tune prompts. Confidence is the probability the claim is true; labels are `research.STATUSES`.
- **T5:** theories with a known outcome, written without it. Mark each `post_cutoff` (outcome after the models' training data) or `blinded` (identifying details removed and checked); anything else is `unchecked` and excluded. Thin Line Theory must not be in this set: the test calibrates the pipeline that will later assess TLT.

The candidate is a `vireax-reason` run through the intelligence layer; the baseline is one model answering the same case directly. Record both systems' model ids so correlated errors can be examined.
