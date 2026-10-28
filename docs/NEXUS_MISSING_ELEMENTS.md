# VIREÁX Nexus — Missing Elements Register (v0.2)

**Snapshot date:** 2026-10-28
**Status:** v0.2 adds source-level and test evidence for the rows marked **PASS** or **PARTIAL** below (see [Evidence for v0.2](#evidence-for-v02)). Rows still marked VERIFY or MISSING are unchanged from v0.1 and rest on READMEs only.

Legend: **PASS** = implemented and covered by tests that ran, with the evidence linked; **PARTIAL** = part of the requirement passes, the rest is named; **MISSING (documented)** = explicitly described as absent/incomplete in existing project documentation; **VERIFY** = insufficient source/test evidence reviewed; **PRESENT (documented)** = described in README, not independently tested here.

| Priority | Element | Status | Why it matters | Required completion evidence |
|---|---|---|---|---|
| P0 | Single canonical routing path | PARTIAL — Console inventoried; MirrorME not yet | VIREÁX and MirrorME must not bypass policy with hidden provider paths | Source search; integration test proves default requests go through Intelligence Layer |
| P0 | End-to-end Nexus vertical slice | PASS (read-only slice, local stub model); real providers not exercised | Existing components are distributed across repositories | Test: authenticated request through UI, router, roles, validation and receipt |
| P0 | Shared versioned request/response schema | MISSING / VERIFY | Cross-repo payloads can drift | JSON Schema or typed contract, version policy, compatibility tests |
| P0 | Authentication and per-member authorization across services | VERIFY | Console token does not itself prove consistent identity/authorization across all APIs | Negative tests for missing, invalid, expired and cross-member credentials |
| P0 | Data-class enforcement at every boundary | PRESENT (documented in Intelligence Layer); VERIFY in integrated path | Personal/restricted data must not leak to ineligible providers | Tests for public/internal/personal/restricted routing and refusal |
| P0 | Durable audit and receipt chain | PASS in Console (VXP-INT-001 AuditEvent); retention policy MISSING | Need traceability without secret leakage or silent deletion | Tamper-evidence test, retention policy, failure-mode tests, secret redaction tests |
| P0 | Human approval gates for memory/repository/publication actions | PARTIAL — memory changes need a durable audit record first; repository/publication not in the Console | Models must not grant themselves authority | Test that no commit/action occurs before explicit authenticated approval |
| P0 | Verification registry integration | PRESENT (separate repo); VERIFY in Nexus | Prevents a parallel truth taxonomy | Nexus claim maps to canonical schema and records exact subject revision |
| P1 | Independent source/web verification | MISSING (Intelligence Layer README says no web/source verification there yet) | Model agreement is not source verification | Source fetch/provenance adapter, citation validation, stale-source handling and tests |
| P1 | Isolated coding worker and CI integration | MISSING (documented as separate work) | Proposal-only coding is not a safe tested patch pipeline | Ephemeral worker, restricted network/filesystem, tests, artifact hashes, cleanup evidence |
| P1 | Repository allowlist and permission model | VERIFY | "Full access" must not mean unrestricted writes or broad credential exposure | Per-repo allowlist, least privilege, read/write scopes, explicit approval logs |
| P1 | Cross-repository contract tests | VERIFY | Local unit tests cannot prove the distributed app works | CI matrix with compatible versions and contract fixtures |
| P1 | Duplicate router/direct-provider inventory | PASS for this repository (see evidence); other repositories VERIFY | Existing console supports direct-provider mode when toggled | Inventory all provider call sites; default deny direct calls or make exception explicit and audited |
| P1 | Memory transaction lifecycle | VERIFY | Memory must be user-controlled and auditable | propose/preview/approve/commit/audit tests, edit/export/delete, member isolation |
| P1 | Persistent biometric assertion revocation and key rotation | MISSING (engineering README says revocation is in-memory) | Process restart and device compromise otherwise weaken replay/revocation controls | Durable nonce/revocation store, key lifecycle, replay tests and threat-model review |
| P1 | Real vs simulated telemetry labelling | VERIFY | Mock telemetry can be mistaken for production health | UI and API label source, timestamp, simulation flag and provenance |
| P1 | Multi-model independence checks | PRESENT (some UI warnings documented); VERIFY | Different model names may share a base model and correlated errors | Family/provider metadata, correlated-answer tests, explicit "not independent" warnings |
| P2 | Evaluation suite for confidence/calibration/confabulation | VERIFY | Accuracy claims need reproducible measurement | Versioned dataset, blinded control, Brier/d-prime/confabulation metrics, baseline report |
| P2 | Observability and SLOs | PARTIAL — correlated run ids and live `/nexus/status`; latency/error metrics and alerts MISSING | Failures need to be diagnosable across services | Correlated request IDs, health checks, latency/error/cost metrics and alert policy |
| P2 | Threat model and privacy retention policy | VERIFY | Identity, personal memory and research data span services | Threat model, data flow diagram, retention/deletion tests and incident procedure |
| P2 | Deployment/rollback evidence | VERIFY | Code merged is not equivalent to safe production release | Reproducible build, staged deployment, health checks, rollback rehearsal and operator approval |
| P2 | ARA/Dane Model adapter contract | VERIFY | Component names alone do not establish a callable integration | Confirm repo identity, interface, versioning, test fixture and failure behavior |
| P2 | TLT/QVIREAX/MKone research adapters | VERIFY | Research work must remain distinct from verified platform behavior | Typed research records, provenance, reproducible run artifacts and hypothesis labels |

## Evidence for v0.2

Revisions: `Civilisation-one/viraex` branch `feature/vireax-nexus-integration-v0.1` (this PR) on top of `main@0210f38`; `Civilisation-one/civ-intelligence-layer@7b0a88a` (`main`, after PR #5 "VXP-INT-001 contracts"). Python 3.13, Node 22.23.

**Finding that changed the plan.** The Mirror → Critic → Evidence → Synthesis pipeline already exists: `civ-intelligence-layer/orchestration/src/vireax.ts` runs each role as a separate router call with schema validation, an objection ledger, arithmetic recomputed in code and module checks, and the Console's `vireax-reason` model already forwards to it. The Intelligence Layer also already has the shared contracts (`contracts/`, VXP-INT-001: AuditEvent, ApprovalRecord, MemoryTransaction, VerificationResult, gate, transitions). The Nexus therefore adds no new engines, router or schema; it adopts these.

**What this PR adds** (`nexus.py`, wired into `serve.py`):

| Requirement | Implementation | Tests |
|---|---|---|
| Audit uses the shared contract, not a new one | Events are VXP-INT-001 `AuditEvent` 1.0, hashed with the same canonical JSON as `contracts/src/audit.ts` | Golden vectors produced by `audit.ts` (`tests/fixtures/audit_vectors_vxp_int_001.json`) reproduce byte for byte; the Intelligence Layer's own `JsonlAuditStore` verifies a log written by the Console (`CIV_IL_DIR=… python3 -m unittest tests.test_nexus`) |
| Tamper evidence | SHA-256 chain + checkpoint; full re-verification at start and on `GET /nexus/audit` | Edited payload, removed event, truncated tail (separate checkpoint), emptied log, partial last line, missing checkpoint |
| Fail closed | If the log fails verification or a write fails, reasoning runs (503) and memory changes (503) are refused and nothing reaches orchestration | `BrokenAudit`, `test_write_failure_is_fail_closed` |
| Correlated receipt | One run id from the phone (`vx_request_id`) through orchestration to every router receipt; `requested` → `completed`/`failed`/`denied` events | `test_completed_run_has_correlated_receipt` |
| Duplicate requests | A run id runs once, also across restarts (409) | `test_duplicate_request_runs_once`, `test_duplicate_runs_are_detected_across_restarts` |
| No content in the audit | Question, answer and memory text are stored only as SHA-256; prompts, objections and proposals are counted, not copied | `test_audit_file_holds_no_content`, `test_keeps_proofs_not_content` |
| Failure paths recorded | Orchestration HTTP error, malformed stream, router denial (`NO_ELIGIBLE_MODEL`), missing `ORCH_TOKEN`, missing research task, invalid request id | `tests/test_server_nexus.py` |
| Memory commits | `approve`, `add`, `edit`, `delete`, `reject`, `clear` write an audit event before the change; no record, no change | `test_memory_changes_are_audited_by_hash` |
| Honest status | `GET /nexus/status` measures audit, orchestration, router (up **and** models ready), research store; unwired parts are SKIPPED, unreachable ones UNAVAILABLE, never PASS | `StatusVocabulary`, `test_status_reports_measured_state` |

**Test runs (2026-10-28):** viraex 85 tests, OK (1 skipped: a permission test that cannot run as root); was 51 before this PR. civ-intelligence-layer `npm run typecheck` clean, `npm test` 75/75 — unchanged by this PR.

**Live cross-repository run.** Console (this branch) → real orchestration service → real MKONE router with only the registry's `local-test/stub` model enabled: `GET /nexus/status` reported `vertical_slice: PASS`; a `vireax-reason` run completed with five routed calls (intake, mirror, critic, evidence, synthesis); all five `receipt_ref`s in the Console audit were found in the router's `receipts.jsonl`; the Console's audit log verified with the Intelligence Layer's TypeScript `JsonlAuditStore`. Limits: stub replies are not model output, so role outputs were unvalidated text and this says nothing about answer quality; no real provider was called; `independence` was correctly recorded as `single_model`.

**Provider call sites in this repository** (source walk of `serve.py`): calls to external providers happen in two places only — the key test (lists models, spends nothing) and the provider-chat path, which goes to the MKONE router unless **Send provider chats through the MKONE router** is switched off (default on; `tests/test_server_research.py::test_2_switch_off_is_explicit`). `vireax-fast` and `vireax-reason` only use the router/orchestration. All other outbound calls go to the local VIREÁX/Ollama upstream.

**Known limits of the audit.** The checkpoint defaults to the data folder; set `AUDIT_CHECKPOINT` to separate storage, otherwise deleting the newest events together with the checkpoint is not detectable (`/nexus/status` flags this). Single process only. No retention or export policy yet. After a failure the log stays refused until an operator inspects it — there is deliberately no automatic repair.

## Immediate next actions

1. Adopt `ApprovalRecord` / `MemoryTransaction` (VXP-INT-001) for Console memory, so approvals bind approver, content hash and policy version instead of only being audited.
2. Map Research Mode statuses onto `Claim.epistemicStatus` + `VerificationResult` and decide with `Civilisation-one/verification` which registry is canonical (no second truth registry).
3. Have the orchestration service write its own `AuditEvent`s (the contracts package exists there but no service uses it yet), then cross-check the two chains by run id.
4. Choose the canonical MirrorME implementation; keep the engineering-console prototype distinct.
5. Run the slice against one real provider under a small budget and record the receipts — only then mark the slice PASS for production models.

## Evidence limitations

- Rows still marked VERIFY or MISSING were prepared from selected README files and repository metadata, not a full source walk. Only `viraex` and `civ-intelligence-layer` were cloned and tested for v0.2.
- A documented feature is not independently verified merely because it appears in a README.
- Repository access in this session is whatever the connected GitHub integration exposes. It is not a grant of all credentials, local machines, secrets, deployment environments, or inaccessible repositories.
