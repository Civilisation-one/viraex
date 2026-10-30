# VIREÁX Nexus — Missing Elements Register (v0.5)

**Snapshot date:** 2026-10-30
**Status:** v0.2 added source-level and test evidence for the rows marked **PASS** or **PARTIAL** (see [Evidence for v0.2](#evidence-for-v02)); v0.3 added contract-bound memory transactions (see [Evidence for v0.3](#evidence-for-v03)); v0.4 hardens them after external review (see [Evidence for v0.4](#evidence-for-v04)); v0.5 adds the T1–T5 evaluation suite and withholds unverified memory from models (see [Evidence for v0.5](#evidence-for-v05)). Rows still marked VERIFY or MISSING are unchanged from v0.1 and rest on READMEs only.

Legend: **PASS** = implemented and covered by tests that ran, with the evidence linked; **PARTIAL** = part of the requirement passes, the rest is named; **MISSING (documented)** = explicitly described as absent/incomplete in existing project documentation; **VERIFY** = insufficient source/test evidence reviewed; **PRESENT (documented)** = described in README, not independently tested here.

| Priority | Element | Status | Why it matters | Required completion evidence |
|---|---|---|---|---|
| P0 | Single canonical routing path | PARTIAL — Console inventoried; MirrorME not yet | VIREÁX and MirrorME must not bypass policy with hidden provider paths | Source search; integration test proves default requests go through Intelligence Layer |
| P0 | End-to-end Nexus vertical slice | PASS (read-only slice, local stub model); real providers not exercised | Existing components are distributed across repositories | Test: authenticated request through UI, router, roles, validation and receipt |
| P0 | Shared versioned request/response schema | MISSING / VERIFY | Cross-repo payloads can drift | JSON Schema or typed contract, version policy, compatibility tests |
| P0 | Authentication and per-member authorization across services | VERIFY | Console token does not itself prove consistent identity/authorization across all APIs | Negative tests for missing, invalid, expired and cross-member credentials |
| P0 | Data-class enforcement at every boundary | PRESENT (documented in Intelligence Layer); VERIFY in integrated path | Personal/restricted data must not leak to ineligible providers | Tests for public/internal/personal/restricted routing and refusal |
| P0 | Durable audit and receipt chain | PASS in Console (VXP-INT-001 AuditEvent); retention policy MISSING | Need traceability without secret leakage or silent deletion | Tamper-evidence test, retention policy, failure-mode tests, secret redaction tests |
| P0 | Human approval gates for memory/repository/publication actions | PASS for Console memory (VXP-INT-001 `ApprovalRecord` bound to content hash, before commit); repository/publication not in the Console | Models must not grant themselves authority | Test that no commit/action occurs before explicit authenticated approval |
| P0 | Verification registry integration | PRESENT (separate repo); VERIFY in Nexus | Prevents a parallel truth taxonomy | Nexus claim maps to canonical schema and records exact subject revision |
| P1 | Independent source/web verification | MISSING (Intelligence Layer README says no web/source verification there yet) | Model agreement is not source verification | Source fetch/provenance adapter, citation validation, stale-source handling and tests |
| P1 | Isolated coding worker and CI integration | MISSING (documented as separate work) | Proposal-only coding is not a safe tested patch pipeline | Ephemeral worker, restricted network/filesystem, tests, artifact hashes, cleanup evidence |
| P1 | Repository allowlist and permission model | VERIFY | "Full access" must not mean unrestricted writes or broad credential exposure | Per-repo allowlist, least privilege, read/write scopes, explicit approval logs |
| P1 | Cross-repository contract tests | VERIFY | Local unit tests cannot prove the distributed app works | CI matrix with compatible versions and contract fixtures |
| P1 | Duplicate router/direct-provider inventory | PASS for this repository (see evidence); other repositories VERIFY | Existing console supports direct-provider mode when toggled | Inventory all provider call sites; default deny direct calls or make exception explicit and audited |
| P1 | Memory transaction lifecycle | PASS in Console for one member (v0.5: only verified memory is sent to models; stale edits refused; T4 29/29) (propose → preview → approve → commit → verify → audit, edit/export/delete, restart; v0.4: mandatory audit, retention, approval-without-commit recovery, fsync); multi-member isolation and MirrorME not wired | Memory must be user-controlled and auditable | propose/preview/approve/commit/audit tests, edit/export/delete, member isolation |
| P1 | Persistent biometric assertion revocation and key rotation | MISSING (engineering README says revocation is in-memory) | Process restart and device compromise otherwise weaken replay/revocation controls | Durable nonce/revocation store, key lifecycle, replay tests and threat-model review |
| P1 | Real vs simulated telemetry labelling | VERIFY | Mock telemetry can be mistaken for production health | UI and API label source, timestamp, simulation flag and provenance |
| P1 | Multi-model independence checks | PRESENT (some UI warnings documented); VERIFY | Different model names may share a base model and correlated errors | Family/provider metadata, correlated-answer tests, explicit "not independent" warnings |
| P2 | Evaluation suite for confidence/calibration/confabulation | PARTIAL — T1–T5 harness with frozen rules; T4 PASS (29/29); T1, T2, T3, T5 have no dataset yet | Accuracy claims need reproducible measurement | Versioned dataset, blinded control, Brier/d-prime/confabulation metrics, baseline report |
| P2 | Observability and SLOs | PARTIAL — correlated run ids and live `/nexus/status`; latency/error metrics and alerts MISSING | Failures need to be diagnosable across services | Correlated request IDs, health checks, latency/error/cost metrics and alert policy |
| P2 | Threat model and privacy retention policy | VERIFY | Identity, personal memory and research data span services | Threat model, data flow diagram, retention/deletion tests and incident procedure |
| P2 | Deployment/rollback evidence | VERIFY | Code merged is not equivalent to safe production release | Reproducible build, staged deployment, health checks, rollback rehearsal and operator approval |
| P2 | ARA/Dane Model adapter contract | VERIFY | Component names alone do not establish a callable integration | Confirm repo identity, interface, versioning, test fixture and failure behavior |
| P2 | TLT/QVIREAX/MKone research adapters | VERIFY | Research work must remain distinct from verified platform behavior | Typed research records, provenance, reproducible run artifacts and hypothesis labels |

## Evidence for v0.5

Revisions: `Civilisation-one/viraex` branch `feature/evals-t1-t5-v0.5` on top of `main@758eb84` (v0.4 merged). Implements section 8 of [`STATE_OF_UNDERSTANDING_2026-10-30.md`](STATE_OF_UNDERSTANDING_2026-10-30.md).

| Finding | Was | Now | Evidence |
|---|---|---|---|
| F — detected but still used | Memory text changed on disk, an item injected into `reasoner.json`, or an item pointing at a forged transaction was reported by the integrity check but still sent to models by `approved_memory()` | Only items bound to a committed transaction with a matching hash, a matching ApprovalRecord and a matching `memory.approval` audit event are sent; the rest are listed in `withheld_from_models` and marked in the app | T4 A19–A21; `WithheldMemory` in `test_memtx.py` |
| G — consistent rewrite undetected | Rewriting memory text, transaction hash and ApprovalRecord together passed the integrity check | Integrity compares committed hashes with the audit log (`memory_not_in_audit`); the item is withheld and `/nexus/status` fails | T4 A22 |
| I — stale updates | An edit or delete made from an outdated view (another device or tab) silently overwrote the newer change | Edit, delete and clear must name the version they were based on (`base`: the item's committed transaction, or a hash of the whole view for clear). Missing → `base_version_required`, outdated → `stale_version` (HTTP 409); the app reloads and says nothing was saved | T4 A26–A29 |
| H — no evaluation suite | Register row VERIFY | `evals/`: frozen rules hash per test, every case scored, INCONCLUSIVE below minimum n, without a required subgroup or without a baseline; append-only history | `tests/test_evals.py` (17 tests, including two mutation checks that make T4 fail) |

**T4 on main vs this branch:** 21/29 vs 29/29 (`python3 -m evals.run`). Uncovered: a consistent rewrite of the whole audit chain and checkpoint by someone with write access to the data folder.

**API change:** `POST /reason/memory` edit, delete and clear now require `base`; older clients get `base_version_required`.

**Behaviour change:** memory saved before transactions existed (pre-v0.3) is withheld until the member re-saves it with Edit.

**Test run (2026-10-30):** viraex 135 tests, OK (4 skipped without `CIV_IL_DIR`); was 116.

## Evidence for v0.4

Revisions: `Civilisation-one/viraex` branch `feature/nexus-memory-hardening-v0.4` on top of `main@2f946ec` (v0.3 merged). Responds to an external review of v0.3 (findings A–D) plus one defect found while checking them (E).

| Finding | Was | Now | Tests |
|---|---|---|---|
| A — audit optional at the store | `Store.memory_action` without an audit callback committed with no record (the old `test_reasoner.py` memory tests did exactly that) | Every approve, reject, add, edit, delete, clear and recovery needs a callback that returns the recorded event with its id; missing → `audit_required`, unconfirmed → `audit_not_confirmed`, nothing changes. No unaudited mode exists, tests included | `test_memory_changes_without_an_audit_log_are_refused` |
| B — pruning orphaned live memory | `_trim_tx` could drop the commit behind an active memory item, which then read as unverified | Transactions behind stored memory and pending proposals are never pruned; pruned history keeps a compact commitment (id, state, content hash, approval id) in `memory_tx_archive` so old approvals still resolve | `test_retention_never_prunes_what_verifies_current_memory`, `test_retention_at_the_real_limit` (520 transactions past an early memory) |
| C — approval without commit | Documented, no procedure | Detected from the audit log (`memory.approval` with no committed transaction); `/nexus/status` reports it and `memory_transactions` fails until resolved. `resolve_recovery` confirms the change was not applied, records `memory.recovery` (`not_applied`, `reapproval_required`), and never replays: applying it needs a new approval. The server supplies the audit events; client-sent events are ignored | `test_crash_between_audit_and_save_is_detected_not_replayed` (process dies between audit and save, then restart), `test_failed_save_leaves_an_approval_to_resolve`, `test_resolving_needs_audit_and_a_real_approval`, `test_recovery_ignores_audit_events_sent_by_the_client` |
| D — crash durability | temp file + `os.replace`, no fsync | File fsynced before the rename, directory fsynced after it (POSIX; Windows has no directory fsync) | `test_writes_are_synced_before_and_after_the_rename`, `test_interrupted_write_keeps_the_previous_file` |
| E — unreadable `reasoner.json` | Silently started empty; the next save overwrote the user's memory | File moved aside as `reasoner.json.corrupt-<time>`, memory changes refused (`store_load_failed`), status FAIL. Restore the file and restart | `test_unreadable_store_is_kept_and_memory_changes_are_refused` |

**Durability, stated precisely.** Memory state survives a process crash or restart at any point (tested). After a successful save the file and the rename have been fsynced, so on filesystems that honour fsync they survive power loss too. That last part is reasoned from the code, not tested: no power-cut or filesystem-fault injection was run.

**Test run (2026-10-28):** viraex 116 tests, OK with `CIV_IL_DIR` set (1 skipped: root permission test); was 106.

**Still open from the review:** contract revision pinning in CI, MirrorME memory, cross-service auth, orchestration-side audit, a real-provider run, deployment evidence. Recovery has an API but no screen in the app yet.

## Evidence for v0.3

Revisions: `Civilisation-one/viraex` branch `feature/nexus-memory-transactions-v0.3` on top of `main@df0eba4`; `Civilisation-one/civ-intelligence-layer@7b0a88a` (unchanged).

**What this adds** (`memtx.py`, `reasoner.Store`, wired into `serve.py`): every Console memory change is a VXP-INT-001 `MemoryTransaction`. No new contract, schema or state machine — the TypeScript ones are adopted.

| Requirement | Implementation | Tests (`tests/test_memtx.py`, `tests/test_server_nexus.py`) |
|---|---|---|
| Same transition machine as the contract | `transitions.ts` ported 1:1 (edges, checks, order, reason codes) | 1,296 golden vectors produced by `transitions.ts` (16 approval contexts × 9 states × 9 events) replay exactly; with `CIV_IL_DIR` set the vectors are regenerated and compared, so drift fails the build |
| Records are the shared contracts | `MemoryTransaction`, `ApprovalRecord`, `VerificationResult` 1.0 | With `CIV_IL_DIR`: every record validates against `contracts/schemas/*.schema.json` and the Intelligence Layer's `validateContract` |
| Models only propose | Reasoning-run proposals open a transaction with `proposerId` `model:vireax-reason`; `model:` ids can never approve; only the authenticated member (`VIREAX_ACTOR_ID`) can | `test_proposal_opens_a_model_transaction_and_changes_no_memory`, `test_only_the_member_approves_and_never_a_model` |
| Approval binds what was approved | `ApprovalRecord` binds approver, `commit`, transaction id, content SHA-256, scope, policy `vireax-console-memory/1`, 5-minute window; a member's edit before approving opens a new member-proposed transaction and the model's is rejected as superseded | `test_approval_binds_member_content_and_policy`, `test_member_edit_supersedes_the_model_proposal` |
| No record, no change | `memory.approval` and `memory.<op>` are durably audited before the change; failure of either leaves memory, transaction state and file byte-identical | `test_no_change_without_the_approval_record`, `test_no_change_without_the_commit_record` |
| Failed write is undone and recorded | In-memory state restored, `memory.commit_failed` audited | `test_failed_save_restores_state_and_is_recorded` |
| Verify from disk | After commit the file is re-read; result is a `VerificationResult` (`memory.verify`). A failed readback moves the transaction to `recovery_required` — no silent repair | `test_readback_failure_requires_recovery` |
| Delete means gone | Deleting or clearing redacts the text from earlier transactions (hashes kept); text never reaches the audit log | `test_delete_leaves_no_text_behind`, `test_clear_closes_open_proposals` |
| Restart persistence | Real Console process stopped and restarted on the same data folder: memory, transaction, approval and verification are intact, chain `memory.proposed → memory.approval → memory.approve → memory.verify` by transaction id | `MemoryAcrossRestart.test_approved_proposal_survives_restart` |
| Tamper and out-of-band edits detected | `GET /nexus/status` → `memory_transactions` re-hashes every transaction and checks each stored item against its commit; items saved before v0.3 are listed as `legacy_untracked`, not assumed | `test_survives_restart_and_detects_tampering`, `test_items_from_before_transactions_are_reported_not_assumed` |
| Listings carry no memory text | `GET /reason/memory/transactions` (token required) returns hashes and ids | `test_listing_carries_hashes_not_text` |

**Test run (2026-10-28):** viraex 106 tests, OK with `CIV_IL_DIR` set (1 skipped: the permission test that cannot run as root); was 85. The app UI and the `/reason/memory` API are unchanged.

**Policy note for review.** Under `vireax-console-memory/1`, a member's own direct change (add, edit, delete, clear, or editing a proposal before saving it) is proposed and approved by that member. The contract's self-approval check is applied to the Console service that performs the commit, and model proposers are checked separately. This is recorded honestly as self-approval by the member, not independent review. If direct edits should need a second approver, that is a policy change, not a code gap.

**Known limits.** One member per Console (no multi-member isolation yet). The approval and commit are two audit events; a crash between them leaves an approval with no commit, which is visible in the audit and changes nothing. Recovery (`recovery_required → recovery_verified → re-approval`) is recorded but has no UI yet. (v0.4: approval-without-commit recovery added; see above.) MirrorME memory is not connected.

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

1. ~~Adopt `ApprovalRecord` / `MemoryTransaction` (VXP-INT-001) for Console memory~~ — done in v0.3. Remaining: decide whether member-direct edits need a second approver (see v0.3 policy note).
2. Map Research Mode statuses onto `Claim.epistemicStatus` + `VerificationResult` and decide with `Civilisation-one/verification` which registry is canonical (no second truth registry).
3. Have the orchestration service write its own `AuditEvent`s (the contracts package exists there but no service uses it yet), then cross-check the two chains by run id.
4. Choose the canonical MirrorME implementation; keep the engineering-console prototype distinct.
5. Run the slice against one real provider under a small budget and record the receipts — only then mark the slice PASS for production models.

## Evidence limitations

- Rows still marked VERIFY or MISSING were prepared from selected README files and repository metadata, not a full source walk. Only `viraex` and `civ-intelligence-layer` were cloned and tested for v0.2.
- A documented feature is not independently verified merely because it appears in a README.
- Repository access in this session is whatever the connected GitHub integration exposes. It is not a grant of all credentials, local machines, secrets, deployment environments, or inaccessible repositories.
