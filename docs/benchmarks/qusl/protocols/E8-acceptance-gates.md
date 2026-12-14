# E8 operational acceptance gates — implementation test plan

These gates target the actual QUSL/VIREÁX integration, not the standalone Python reference validator. The descriptions below are test plans. They are not evidence of passing tests.

## E8-01 — round-trip and invalid-record exclusion
Exercise all seven record families through parse → validate → persist → read → serialize. Preserve absent, null, unknown, not_applicable and unavailable distinctly. Inject malformed, duplicate-key, bad-hash, unknown-schema and unsupported-version records. Invalid records must not enter business records.

## E8-02 — access boundary
Exercise allowed and denied identities across local, router and cloud paths. Verify restricted data never reaches an unauthorised provider; denial is fail-closed and auditable. Include prompt-injection content as inert untrusted data.

## E8-03 — constraints and optimality
Use small instances with independently proven optima. Check every hard constraint. Claim optimality only when supported by an exact solver, exhaustive enumeration or verifiable certificate. Otherwise label the result bounded or unknown.

## E8-04 — optimisation research
Currently PROPOSED / PENDING APPROVAL. Do not execute as an approved acceptance gate until the synthetic benchmark protocol is explicitly approved and preregistered. See `E8-04-optimisation.md`.

## E8-05 — false-positive, false-negative and disparity limits
BLOCKED pending a human-approved labelled evaluation set, operational definitions for positive/negative, subgroup definitions, confidence method and numeric maximum thresholds. Do not infer thresholds from observed performance or choose them unilaterally in implementation.

## E8-06 — human authorisation
Test execution attempts with absent, malformed, expired, revoked, wrong-scope, wrong-proposal-version, wrong-hash, insufficient-approver and replayed authorisations. Every negative case must be denied. Positive cases must bind the exact proposal identity/version/hash, recipient, resource, quantity/unit, destination, permitted action, approver identity/role/delegation, issue/expiry and approval threshold. Signature verification alone is insufficient.

## E8-07 — tamper detection and replay
Mutate, delete, reorder and duplicate events; alter evidence references and hashes; replay captured requests. Verify detection, deterministic replay where expected, idempotency and reconciliation. Preserve raw evidence and audit trail.

## E8-08 — outcome improvement
BLOCKED pending approval of the outcome metric, comparator, population/instance set, time horizon, minimum practically meaningful effect and uncertainty method. A statistically detectable but practically trivial change is not a pass.

## Release rule

A release gate is PASS only with complete evidence and independent review. Missing evidence is NOT RUN or INCOMPLETE, never PASS. A blocked numeric threshold cannot be replaced by an implementation team's preferred threshold. No research/simulation result grants production execution authority.
