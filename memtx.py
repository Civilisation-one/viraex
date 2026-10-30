"""VIREÁX Nexus — memory transactions bound to the VXP-INT-001 contracts (standard library only).

Adopts, without changing them, the shared contracts in civ-intelligence-layer:
  contracts/schemas/memory-transaction.schema.json   MemoryTransaction 1.0
  contracts/schemas/approval-record.schema.json      ApprovalRecord 1.0
  contracts/schemas/verification-result.schema.json  VerificationResult 1.0
  contracts/src/transitions.ts                       the nine-state transition machine (ported 1:1 below;
                                                     tests replay golden vectors produced by the TypeScript)

Lifecycle for every memory change in the Console:
  propose → preview → approve (ApprovalRecord bound to the content hash) → commit (durable audit first)
  → verify (read back from disk) → audit

Policy "vireax-console-memory/1" (the Console's local authority policy):
  * Model output can only *propose*. A proposer id starting with "model:" can never be an approver.
  * Only the authenticated Console member (VIREAX_ACTOR_ID) approves. The approval is the member's
    explicit action in the app, and it binds the exact content they approved (SHA-256).
  * A member's own direct change (add, edit, delete, clear) is proposed and approved by that member.
    This is recorded as such — it is not presented as independent review.
  * The transition actor is the Console service, so the contract's self-approval check compares the
    approver with the service that performs the commit.
  * Deleting a memory redacts its text from earlier transactions; their hashes stay as proof.
"""
import calendar
import hashlib
import secrets
import time

import nexus

SCHEMA_VERSION = "1.0"
POLICY_VERSION = "vireax-console-memory/1"
SERVICE_ACTOR = nexus.SERVICE_ID          # who performs transitions (the Console process)
APPROVAL_TTL_S = 300
MODEL_PREFIX = "model:"

STATES = ("proposed", "previewed", "awaiting_approval", "approved", "committed", "rejected", "deferred",
          "recovery_required", "recovery_verified")
TERMINAL = ("committed", "rejected")

# Port of EDGES in contracts/src/transitions.ts. Keep identical; tests/test_memtx.py replays the TS vectors.
EDGES = {
    "proposed": {"preview": "previewed", "request_approval": "awaiting_approval", "reject": "rejected", "defer": "deferred"},
    "previewed": {"request_approval": "awaiting_approval", "reject": "rejected", "defer": "deferred"},
    "awaiting_approval": {"approve": "approved", "reject": "rejected", "defer": "deferred"},
    "approved": {"commit": "committed", "reject": "rejected", "defer": "deferred", "recover": "recovery_required"},
    "committed": {"recover": "recovery_required"},
    "rejected": {},
    "deferred": {"request_approval": "awaiting_approval", "preview": "previewed", "reject": "rejected"},
    "recovery_required": {"verify_recovery": "recovery_verified", "rollback": "rejected"},
    "recovery_verified": {"rollback": "rejected", "request_approval": "awaiting_approval"},
}


class TransactionError(Exception):
    """A transition the contract refuses. Nothing was changed."""

    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


# ---------------------------------------------------------------- time (UTC ISO-8601 ending in Z, ms)
def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t % 1 * 1000):03d}Z"


def parse_iso(s):
    """Milliseconds since the epoch, like Date.parse, or None."""
    try:
        if not isinstance(s, str) or not s.endswith("Z"):
            return None
        main, _, frac = s[:-1].partition(".")
        if frac and not frac.isdigit():
            return None
        base = calendar.timegm(time.strptime(main, "%Y-%m-%dT%H:%M:%S"))
        return base * 1000 + (int((frac + "000")[:3]) if frac else 0)
    except (ValueError, OverflowError):
        return None


# ---------------------------------------------------------------- hashing
def content_sha256(content):
    """SHA-256 over the same canonical JSON the audit chain uses (matches contracts/src/audit.ts)."""
    return hashlib.sha256(nexus.canonical_json(content).encode("utf-8")).hexdigest()


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(8)}"


# ---------------------------------------------------------------- the transition machine (transitions.ts)
def _approval_invalid(a, tx, ctx):
    if not a:
        return "approval_record_missing"
    if ctx.get("actorId") and a.get("approverId") == ctx["actorId"]:
        return "self_approval_forbidden"
    scope = a.get("scope") or []
    if a.get("action") != "commit" or a.get("resourceId") != tx["id"] or "commit" not in scope or tx["id"] not in scope:
        return "approval_scope_mismatch"
    if ctx.get("expectedPolicyVersion") and a.get("policyVersion") != ctx["expectedPolicyVersion"]:
        return "approval_policy_version_mismatch"
    if a.get("resourceContentSha256") and a["resourceContentSha256"] != tx["contentSha256"]:
        return "approval_content_hash_mismatch"
    now = parse_iso(ctx.get("now") or iso(time.time()))
    approved, expires = parse_iso(a.get("approvedAt")), parse_iso(a.get("expiresAt"))
    revoked = parse_iso(a["revokedAt"]) if a.get("revokedAt") else None
    if (now is None or approved is None or expires is None or expires <= now or approved > now
            or (a.get("revokedAt") and (revoked is None or revoked <= now))):
        return "approval_expired_invalid_or_revoked"
    return None


def transition(tx, event, ctx):
    """Same edges, checks, order and reason codes as transitionMemory() in transitions.ts.
    Returns {"ok", "state", "reasonCode"}; never mutates tx."""
    nxt = EDGES.get(tx.get("state"), {}).get(event)
    if not nxt:
        return {"ok": False, "state": tx.get("state"), "reasonCode": "transition_not_allowed"}
    if event in ("approve", "commit"):
        bad = _approval_invalid(ctx.get("approval"), tx, ctx)
        if bad:
            return {"ok": False, "state": tx["state"], "reasonCode": bad}
    if event == "commit":
        if not ctx.get("auditDurable"):
            return {"ok": False, "state": tx["state"], "reasonCode": "audit_not_durable"}
        if not ctx.get("gatesAllow"):
            return {"ok": False, "state": tx["state"], "reasonCode": "gates_not_allowed"}
        if "commit" not in ((ctx.get("approval") or {}).get("scope") or []):
            return {"ok": False, "state": tx["state"], "reasonCode": "approval_scope_mismatch"}
    if event == "verify_recovery":
        return {"ok": True, "state": "recovery_verified", "reasonCode": "recovery_verified_requires_reapproval"}
    return {"ok": True, "state": nxt, "reasonCode": "transition_allowed"}


def decision_status(state):
    if state in ("approved", "committed", "rejected"):
        return state
    if state in ("deferred", "recovery_required", "recovery_verified"):
        return "deferred"
    return "pending"


# ---------------------------------------------------------------- contract records
def new_transaction(proposer_id, content, now=None):
    t = time.time() if now is None else now
    return {"id": new_id("mtx"), "schemaVersion": SCHEMA_VERSION, "createdAt": iso(t),
            "proposerId": str(proposer_id), "content": content, "contentSha256": content_sha256(content),
            "state": "proposed", "auditEventIds": []}


def new_approval(approver_id, tx, now=None, ttl=APPROVAL_TTL_S):
    t = time.time() if now is None else now
    return {"id": new_id("apr"), "schemaVersion": SCHEMA_VERSION, "createdAt": iso(t),
            "approverId": str(approver_id), "action": "commit", "resourceId": tx["id"],
            "resourceContentSha256": tx["contentSha256"], "scope": ["commit", tx["id"]],
            "policyVersion": POLICY_VERSION, "approvedAt": iso(t), "expiresAt": iso(t + ttl)}


def new_verification(tx, status, evidence_ids, reason=None, now=None):
    t = time.time() if now is None else now
    v = {"id": new_id("ver"), "schemaVersion": SCHEMA_VERSION, "createdAt": iso(t), "subjectId": tx["id"],
         "status": status, "verifierId": SERVICE_ACTOR + ":readback", "evidenceIds": list(evidence_ids)}
    if reason:
        v["reasonCode"] = reason
    return v


def check_policy(tx, approver_id, member_id):
    """The Console's authority policy, evaluated before the contract machine runs.
    Returns a reason code when the approval must be refused, else None."""
    if not approver_id or approver_id != member_id:
        return "approver_not_authorised"
    if str(approver_id).startswith(MODEL_PREFIX):
        return "model_cannot_approve"
    if str(tx.get("proposerId", "")).startswith(MODEL_PREFIX) and tx["proposerId"] == approver_id:
        return "self_approval_forbidden"
    return None


def apply(tx, event, ctx):
    """Run one transition and update tx in place. Raises TransactionError (tx unchanged) if refused."""
    r = transition(tx, event, ctx)
    if not r["ok"]:
        raise TransactionError(r["reasonCode"], f"memory transaction {tx['id']}: {event} refused ({r['reasonCode']})")
    tx["state"] = r["state"]
    return r


def public(tx):
    """Transaction as shown in listings: the contract record without the memory text."""
    out = {k: v for k, v in tx.items() if k != "content"}
    c = tx.get("content") if isinstance(tx.get("content"), dict) else {}
    out["op"] = c.get("op")
    out["memoryId"] = c.get("memoryId")
    out["redacted"] = bool(c.get("redacted"))
    out["status"] = decision_status(tx.get("state"))
    return out


def integrity(transactions):
    """Recompute every transaction's content hash. Redacted (deleted-by-member) content is expected
    not to match and is counted separately; any other mismatch is a failure."""
    bad, redacted = [], 0
    for tx in transactions:
        c = tx.get("content")
        if isinstance(c, dict) and c.get("redacted"):
            redacted += 1
            continue
        if content_sha256(c) != tx.get("contentSha256"):
            bad.append(tx.get("id"))
    return {"checked": len(transactions), "redacted": redacted, "mismatched": bad, "ok": not bad}
