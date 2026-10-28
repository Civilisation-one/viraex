# VIREÁX Nexus — Missing Elements Register (v0.1)

**Snapshot date:** 2026-10-28
**Status:** preliminary, based on repository READMEs and a partial repository inventory. Items marked "verify" require source/test inspection. This is not a complete code audit.

Legend: **MISSING (documented)** = explicitly described as absent/incomplete in existing project documentation; **VERIFY** = insufficient source/test evidence reviewed; **PRESENT (documented)** = described in README, not independently tested here.

| Priority | Element | Status | Why it matters | Required completion evidence |
|---|---|---|---|---|
| P0 | Single canonical routing path | VERIFY | VIREÁX and MirrorME must not bypass policy with hidden provider paths | Source search; integration test proves default requests go through Intelligence Layer |
| P0 | End-to-end Nexus vertical slice | VERIFY | Existing components are distributed across repositories | Test: authenticated request through UI, router, roles, validation and receipt |
| P0 | Shared versioned request/response schema | MISSING / VERIFY | Cross-repo payloads can drift | JSON Schema or typed contract, version policy, compatibility tests |
| P0 | Authentication and per-member authorization across services | VERIFY | Console token does not itself prove consistent identity/authorization across all APIs | Negative tests for missing, invalid, expired and cross-member credentials |
| P0 | Data-class enforcement at every boundary | PRESENT (documented in Intelligence Layer); VERIFY in integrated path | Personal/restricted data must not leak to ineligible providers | Tests for public/internal/personal/restricted routing and refusal |
| P0 | Durable audit and receipt chain | PRESENT (documented); VERIFY | Need traceability without secret leakage or silent deletion | Tamper-evidence test, retention policy, failure-mode tests, secret redaction tests |
| P0 | Human approval gates for memory/repository/publication actions | PRESENT in design/docs; VERIFY end-to-end | Models must not grant themselves authority | Test that no commit/action occurs before explicit authenticated approval |
| P0 | Verification registry integration | PRESENT (separate repo); VERIFY in Nexus | Prevents a parallel truth taxonomy | Nexus claim maps to canonical schema and records exact subject revision |
| P1 | Independent source/web verification | MISSING (Intelligence Layer README says no web/source verification there yet) | Model agreement is not source verification | Source fetch/provenance adapter, citation validation, stale-source handling and tests |
| P1 | Isolated coding worker and CI integration | MISSING (documented as separate work) | Proposal-only coding is not a safe tested patch pipeline | Ephemeral worker, restricted network/filesystem, tests, artifact hashes, cleanup evidence |
| P1 | Repository allowlist and permission model | VERIFY | "Full access" must not mean unrestricted writes or broad credential exposure | Per-repo allowlist, least privilege, read/write scopes, explicit approval logs |
| P1 | Cross-repository contract tests | VERIFY | Local unit tests cannot prove the distributed app works | CI matrix with compatible versions and contract fixtures |
| P1 | Duplicate router/direct-provider inventory | VERIFY | Existing console supports direct-provider mode when toggled | Inventory all provider call sites; default deny direct calls or make exception explicit and audited |
| P1 | Memory transaction lifecycle | VERIFY | Memory must be user-controlled and auditable | propose/preview/approve/commit/audit tests, edit/export/delete, member isolation |
| P1 | Persistent biometric assertion revocation and key rotation | MISSING (engineering README says revocation is in-memory) | Process restart and device compromise otherwise weaken replay/revocation controls | Durable nonce/revocation store, key lifecycle, replay tests and threat-model review |
| P1 | Real vs simulated telemetry labelling | VERIFY | Mock telemetry can be mistaken for production health | UI and API label source, timestamp, simulation flag and provenance |
| P1 | Multi-model independence checks | PRESENT (some UI warnings documented); VERIFY | Different model names may share a base model and correlated errors | Family/provider metadata, correlated-answer tests, explicit "not independent" warnings |
| P2 | Evaluation suite for confidence/calibration/confabulation | VERIFY | Accuracy claims need reproducible measurement | Versioned dataset, blinded control, Brier/d-prime/confabulation metrics, baseline report |
| P2 | Observability and SLOs | VERIFY | Failures need to be diagnosable across services | Correlated request IDs, health checks, latency/error/cost metrics and alert policy |
| P2 | Threat model and privacy retention policy | VERIFY | Identity, personal memory and research data span services | Threat model, data flow diagram, retention/deletion tests and incident procedure |
| P2 | Deployment/rollback evidence | VERIFY | Code merged is not equivalent to safe production release | Reproducible build, staged deployment, health checks, rollback rehearsal and operator approval |
| P2 | ARA/Dane Model adapter contract | VERIFY | Component names alone do not establish a callable integration | Confirm repo identity, interface, versioning, test fixture and failure behavior |
| P2 | TLT/QVIREAX/MKone research adapters | VERIFY | Research work must remain distinct from verified platform behavior | Typed research records, provenance, reproducible run artifacts and hypothesis labels |

## Immediate next actions

1. Finish a read-only inventory of relevant repositories, default branches, current PRs, workflow status and source-level provider call sites.
2. Choose the canonical MirrorME implementation for production integration; keep the engineering-console prototype distinct until this is decided from source and deployment evidence.
3. Inspect existing contract files and router/orchestration tests; reuse rather than duplicate them.
4. Implement a single vertical slice on a feature branch and add contract/negative-path tests.
5. Publish a gap update with evidence links and actual CI outcomes. Do not claim end-to-end completion until those tests pass.

## Evidence limitations

- This register was prepared from selected README files and repository metadata, not a full source walk or local execution of every repository's tests.
- A documented feature is not independently verified merely because it appears in a README.
- Repository access in this session is whatever the connected GitHub integration exposes. It is not a grant of all credentials, local machines, secrets, deployment environments, or inaccessible repositories.
