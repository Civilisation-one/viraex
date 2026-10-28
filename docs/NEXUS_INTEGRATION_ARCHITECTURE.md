# VIREÁX Nexus Integration Architecture (v0.1)

**Status:** design baseline. A read-only vertical slice with a correlated audit receipt (v0.2) and contract-bound memory transactions (v0.3) are implemented and tested (see `NEXUS_MISSING_ELEMENTS.md`); production providers, MirrorME and the verification registry are not yet connected.
**Canonical implementation anchor:** this repository (`Civilisation-one/viraex`).
**Existing system of record:** `Civilisation-one/civ-intelligence-layer` for model routing, policy, budgets, receipts and orchestration.

## Non-negotiable invariants

1. Model output is advisory, untrusted data. It does not grant tools, permissions, publication rights, or write access.
2. A generated claim is not a verified claim. Preserve verification states and the exact subject revision, environment, and check invocation.
3. No provider API key is stored in browser code, model prompts, memory, or receipts. Credentials remain server-side.
4. Route all provider calls through the Intelligence Layer by default. Direct-provider mode, where retained, must be explicit, visibly marked, and governed by the existing policy.
5. Personal/restricted data is routed only to eligible local/trusted execution according to the Intelligence Layer policy. Never silently downgrade policy.
6. Memory writes require explicit user approval. Proposed, approved, committed, and audited are distinct states.
7. Repository changes are proposal-only until a human approves them. No model may merge, deploy, publish, or execute a write command on its own.
8. Unknown, unavailable, skipped, and failed checks must not be reported as passed.
9. Preserve subsystem boundaries: scientific hypotheses (TLT, QVIREAX, MKone) remain research objects, not platform facts.
10. Keep an auditable trace linking request, policy version, context references, model calls/receipts, critic objections, evidence checks, synthesis, approvals and resulting action.

## Target request lifecycle

`INPUT → IDENTITY/PERMISSIONS → CONTEXT → MIRROR → CRITIC → EVIDENCE → SYNTHESIS → VALIDATION → USER DECISION → AUDIT`

- **Identity/permissions:** resolve member/session and request data class before context assembly.
- **Context:** retrieve only authorized memory and repository knowledge; attach source identifiers and revision/hash.
- **Mirror:** reflect the request, assumptions, intent and uncertainty without adding unsupported facts.
- **Critic:** independently identify contradictions, alternative explanations, missing assumptions and likely failure modes. Preserve objections and rulings.
- **Evidence:** distinguish source-backed evidence from model claims; execute only allowlisted read-only checks unless the user explicitly approves a separate action.
- **Synthesis:** reconcile the outputs without erasing dissent or upgrading claim status merely due to model consensus.
- **Validation:** validate schema, citations/provenance, arithmetic, policy, data class, and required tests.
- **User decision:** approval required for memory commits, repository writes, publication, or other consequential actions.
- **Audit:** emit a receipt even for denial/failure; do not leak secrets or sensitive payloads.

## System ownership and integration map

| System | Intended role | Integration boundary | Current evidence / gap |
|---|---|---|---|
| `Civilisation-one/viraex` | Phone-friendly console, chat, budget controls, research mode, command approval | UI and local console API | Existing implementation; Nexus integration is not end-to-end validated |
| `Civilisation-one/civ-intelligence-layer` | Canonical model router, provider adapters, policy, budgets, receipts, orchestration, module gateway | Versioned request/response contracts; RouterPort | README describes router and orchestration as implemented; source/web verification and isolated coding worker/CI integration remain gaps |
| `Civilisation-one/MirrorMe` | Personal node, user-owned memory, goals, knowledge and consent | Explicit member identity and memory APIs | Architecture documented; each live endpoint and permission contract must be verified before wiring |
| `CV1admin/MirrorME-9614ba48` | Engineering console, telemetry, Observer Mode, multi-model experiments | Treat as a separate UI/prototype until canonical ownership is resolved | README says active adapter can be static/mock; do not treat mock outputs as real model evidence |
| `Civilisation-one/verification` | Canonical claim and verification registry | Claim schema and verification result contract | Existing registry defines PASS/FAIL/SKIPPED/UNAVAILABLE/ERROR; integrate instead of creating a competing truth registry |
| ARA / Dane Model | Cognitive/reasoning component | Adapter with versioned input/output schema | Repository identity and production API contract must be confirmed |
| Consciousness Observer Mode | Observation and assertion stream | Typed events: observation, evidence, inference, hypothesis, simulation, preference, goal | Biometric assertion gate is not proof of identity, consciousness, or liveness; durable revocation/key rotation need production design |
| Thin Line Theory (TLT) | Research workspace and reproducible checks | Research task + claims + evidence + run receipts | Treat as a research hypothesis; require preregistered tests and reproducible artifacts |
| QVIREAX / MK3A / Quantum-Chain | Separate quantum-network/security research and infrastructure | Separate contracts and threat models; no implied physics validation | Integrate status/evidence only where interfaces and verification artifacts exist |
| MKone / MK Core | Cognitive engine and research models | Explicit adapter; version/model identity; independent tests | Must not silently equate model outputs with verified scientific results |

## Contract requirements

Every cross-service request should carry:
- `contract_version`
- `request_id` and idempotency key
- authenticated member/session identity (never model-generated)
- purpose and data class
- requested operation and risk level
- context references with immutable revision/hash where available
- policy version
- timeout/token/spend bounds

Every response should carry:
- `request_id`, `status`, `contract_version`
- advisory output and structured claims
- evidence references and verification records (or explicit `UNAVAILABLE`)
- critic objections and disposition
- model/provider identifiers and router receipt references
- usage/cost with unknown usage preserved as unknown
- required user approvals and proposed actions (not executed actions)
- audit reference

## Phased implementation

### Phase 0 — repository inventory (required before code wiring)
- Confirm canonical repositories, ownership, default branches, open PRs and CI state.
- Map existing endpoints and tests from source, not README alone.
- Identify duplicate routers and direct-provider paths.
- Record each finding with a source path, revision and status.

### Phase 1 — contract and gap baseline
- Adopt Intelligence Layer contracts and verification registry.
- Publish one versioned Nexus request/response schema.
- Add an integration matrix and test plan.
- Do not add a second router, second truth registry, or duplicate memory store.

### Phase 2 — read-only vertical slice
- Console → authenticated Intelligence Layer → routed Mirror/Critic/Evidence/Synthesis → receipt.
- Read-only memory/context access only.
- Test denial paths, data-class restrictions, timeout, missing provider, malformed response, and audit failures.

### Phase 3 — approved writes
- Memory transaction: propose → preview → approve → commit → audit.
- Coding workflow: exact snapshot/hash → proposed diff → independent review → tests → human approval.
- Publication and deployment remain separate explicit approvals.

### Phase 4 — reliability and evaluation
- Contract tests across repositories; failure injection; replay/idempotency tests.
- Multi-model independence tests, calibration and confabulation metrics.
- Secret scanning, dependency/security checks, audit retention and key rotation.
- Operational dashboard exposes real service health, not simulated telemetry.

## Acceptance gates

A phase is not complete until:
- source paths and revisions are recorded;
- contract/schema validation passes;
- automated tests run and results are linked;
- denial and failure cases are tested;
- no secrets or unauthorized personal context leak;
- outputs preserve claim status and objections;
- a human can inspect the audit record;
- integration status is reported as PASS, FAIL, SKIPPED, UNAVAILABLE or ERROR with evidence.

## Explicit non-claims

This document is an integration plan and repository change, not evidence that services are connected, the app is deployed, consciousness is established, or any TLT/QVIREAX/MKone physics claim has been experimentally verified.
