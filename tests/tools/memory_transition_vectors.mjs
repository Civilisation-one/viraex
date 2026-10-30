// Golden vectors for the memory transition machine, produced by civ-intelligence-layer's
// contracts/src/transitions.ts. Usage: node tests/tools/memory_transition_vectors.mjs <civ-intelligence-layer dir>
const il = process.argv[2];
if (!il) { console.error("usage: memory_transition_vectors.mjs <civ-intelligence-layer dir>"); process.exit(2); }
const { transitionMemory, decisionStatus } = await import(`${il}/contracts/src/transitions.ts`);

const STATES = ["proposed", "previewed", "awaiting_approval", "approved", "committed", "rejected", "deferred",
  "recovery_required", "recovery_verified"];
const EVENTS = ["preview", "request_approval", "approve", "commit", "reject", "defer", "recover", "verify_recovery", "rollback"];
const NOW = "2026-10-28T12:00:00.000Z";
const H = "a".repeat(64), H2 = "b".repeat(64);
const tx = (state) => ({ id: "mtx_v1", schemaVersion: "1.0", createdAt: "2026-10-28T11:59:00.000Z",
  proposerId: "model:vireax-reason", content: { op: "add" }, contentSha256: H, state, auditEventIds: [] });
const approval = (o = {}) => ({ id: "apr_v1", schemaVersion: "1.0", createdAt: "2026-10-28T11:59:30.000Z",
  approverId: "console-owner", action: "commit", resourceId: "mtx_v1", resourceContentSha256: H,
  scope: ["commit", "mtx_v1"], policyVersion: "vireax-console-memory/1",
  approvedAt: "2026-10-28T11:59:30.000Z", expiresAt: "2026-10-28T12:04:30.000Z", ...o });
const base = { auditDurable: true, gatesAllow: true, now: NOW, actorId: "vireax-console",
  expectedPolicyVersion: "vireax-console-memory/1" };
const CONTEXTS = {
  valid: { ...base, approval: approval() },
  no_approval: { ...base },
  self_approval: { ...base, approval: approval(), actorId: "console-owner" },
  wrong_action: { ...base, approval: approval({ action: "delete" }) },
  wrong_resource: { ...base, approval: approval({ resourceId: "mtx_other" }) },
  scope_missing_commit: { ...base, approval: approval({ scope: ["mtx_v1"] }) },
  scope_missing_resource: { ...base, approval: approval({ scope: ["commit"] }) },
  policy_mismatch: { ...base, approval: approval({ policyVersion: "old/0" }) },
  hash_mismatch: { ...base, approval: approval({ resourceContentSha256: H2 }) },
  no_hash_binding: { ...base, approval: (({ resourceContentSha256, ...a }) => a)(approval()) },
  expired: { ...base, approval: approval({ expiresAt: "2026-10-28T11:59:59.000Z" }) },
  future_approval: { ...base, approval: approval({ approvedAt: "2026-10-28T12:00:01.000Z" }) },
  revoked: { ...base, approval: approval({ revokedAt: "2026-10-28T11:59:45.000Z" }) },
  revoked_later: { ...base, approval: approval({ revokedAt: "2026-10-28T12:01:00.000Z" }) },
  audit_not_durable: { ...base, approval: approval(), auditDurable: false },
  gates_deny: { ...base, approval: approval(), gatesAllow: false },
};
const cases = [];
for (const [ctxName, ctx] of Object.entries(CONTEXTS))
  for (const state of STATES)
    for (const event of EVENTS) {
      const r = transitionMemory(tx(state), event, ctx);
      cases.push({ context: ctxName, state, event, result: r });
    }
console.log(JSON.stringify({
  source: "civ-intelligence-layer contracts/src/transitions.ts",
  now: NOW, transaction: tx("proposed"), contexts: CONTEXTS,
  decisionStatus: Object.fromEntries(STATES.map((s) => [s, decisionStatus(s)])),
  cases,
}, null, 1));
