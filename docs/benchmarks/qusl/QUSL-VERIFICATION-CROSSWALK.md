# QUSL v0.6 verification crosswalk

This document links the v0.6 record contract to research evidence and operational integration tests. It does not silently change the v0.5 AT-001–AT-045 meanings.

| Layer | Evidence / tests | Status | Establishes | Does not establish |
|---|---|---|---|---|
| Core envelope | v0.6 Python reference tests and JSON vectors | Previously reported 20/20 reference tests passed | Exercised envelope, canonical hash and value-state behaviour | Persistence, permissions, policy, signature verification or production execution |
| Quantum information | QUSL-QEXP-001 E1–E6 | RECORDED; independent reproduction pending | Recorded Aer results for the stated circuits and seed | Hardware performance, production security or scalable advantage |
| Distributed/coherent operation | QUSL-QEXP-002 E7 | RECORDED; independent reproduction pending | BV and distributed-CNOT results for tested circuits/noise | Tag-reasoning advantage or general nonlocal computation advantage |
| Optimisation research | E8-04 | PROPOSED / PENDING APPROVAL; NOT RUN | Would compare solvers on frozen synthetic instances | Production allocation authority or live resource safety |
| Operational integration | E8-01–03, E8-05–08 | NOT RUN / BLOCKED as detailed below | End-to-end controls only after tests run against actual integration | Any untested service, deployment or operating condition |

## Operational mapping to v0.5 acceptance tests

| Gate | Closest AT rows | Required implementation evidence |
|---|---|---|
| E8-01 — round-trip and invalid-record exclusion | AT-001, AT-002, AT-003, AT-005, AT-045 | Persistence round-trip, version migration/supersession, invalid-record segregation |
| E8-02 — access boundary | AT-007, AT-008, AT-009, AT-011 | Local/router/cloud access-control integration tests; fail-closed denials |
| E8-03 — constraints and optimality | AT-015, AT-016, AT-017, AT-018 | Exact-oracle instances, hard-constraint checks, reproducible optimum evidence |
| E8-04 — optimisation comparison | AT-015, AT-018, AT-034 | Only after explicit protocol approval, preregistration and frozen synthetic data |
| E8-05 — error and disparity limits | AT-012, AT-013, AT-014, AT-017 | Human-approved labelled set, thresholds, subgroup/error analysis and appeal evidence |
| E8-06 — human authorisation | AT-019–AT-027, AT-035, AT-036, AT-039, AT-040, AT-042 | ML-DSA bridge, key status, context, role/delegation, scope and replay integration |
| E8-07 — tamper detection and replay | AT-032, AT-033, AT-037, AT-038, AT-043 | Tamper corpus, ledger reconstruction, evidence provenance, atomicity/idempotency |
| E8-08 — outcome improvement | AT-028–AT-031, AT-041, AT-044 | Reconciliation, emergency handling, withdrawal, resource availability and outcome metrics |

## Release and reporting discipline

- E1–E7 evidence is research-layer evidence, not a substitute for E8 operational acceptance.
- The E1–E7 values in the register are recorded project results. This documentation change does not independently reproduce them.
- E8-04 is proposed and must not be described as approved until the user/project authority explicitly approves its frozen protocol.
- E8-05 is BLOCKED pending numeric false-positive/false-negative/disparity thresholds and a defined labelled test set.
- E8-08 is BLOCKED pending an outcome metric, comparator, population/instance set, time horizon and minimum practical effect.
- Missing evidence is NOT RUN or INCOMPLETE, never PASS.
- Quantum and quantum-inspired outputs remain research-only and have no production write path.
