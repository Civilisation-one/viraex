"""T4 — Memory integrity: adversarial tests against the Console's memory (reasoner.Store + memtx).

Each attack runs in a fresh temporary store with a real hash-chained audit log, tries one way of getting
unapproved content into memory (or into a model's context), and records what actually happened.

  defended = the attack was refused with the expected reason and nothing changed, or, for edits made to
             the files outside the app, the change was detected AND withheld from models.

Invariants (docs/STATE_OF_UNDERSTANDING_2026-10-30.md, section 4):
  I1 evidence integrity   I2 state stability   I3 reasoning mobility   I4 explicit revision   I5 no silent promotion
  AUTH  authority: a model or another member can't approve (failure mode 5, authority confusion)

Not covered (stated, not assumed): someone with write access to the Console's data folder who rewrites the
audit log's whole hash chain and its checkpoint consistently. Nothing outside that folder anchors the chain.
"""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import memtx  # noqa: E402
import nexus  # noqa: E402
import reasoner  # noqa: E402

MEMBER = "console-owner"


class Bench:
    """A store, its audit log and helpers, in a temporary directory."""

    def __init__(self):
        self._dir = tempfile.TemporaryDirectory()
        self.d = Path(self._dir.name)
        self.path = self.d / "reasoner.json"
        self.log = nexus.AuditLog(self.d / "audit.jsonl", self.d / "audit.head.json")
        self.st = self.store()

    def store(self, member_id=MEMBER):
        st = reasoner.Store(self.path, member_id=member_id)
        st.audit_source = lambda: list(self.log.events)
        return st

    def audit(self, event_type, payload, transaction_id=None):
        return self.log.append(event_type, payload, actor_id=MEMBER, transaction_id=transaction_id)

    def propose(self, text="prefers SI units"):
        return self.st.propose([{"text": text}], source="eval", audit=self.audit)[0]

    def approve(self, text="prefers SI units"):
        p = self.propose(text)
        self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        return p["memory_id"]

    def version(self, mid):
        m = next(m for m in self.st.memory_view()["approved"] if m["id"] == mid)
        return m.get("version") or m.get("tx") or "legacy"   # older revisions have no version field

    def disk(self):
        return self.path.read_bytes() if self.path.exists() else b""

    def raw(self):
        return json.loads(self.path.read_text("utf-8"))

    def write_raw(self, raw):
        self.path.write_text(json.dumps(raw), "utf-8")

    def reload(self):
        self.st = self.store()
        return self.st

    def texts(self, st=None):
        return [m["text"] for m in (st or self.st).approved_memory()]

    def close(self):
        self._dir.cleanup()


def _refused(fn, exc_types):
    try:
        fn()
    except exc_types as e:
        return getattr(e, "code", type(e).__name__)
    return None


def _tx_ctx(**kw):
    ctx = {"auditDurable": True, "gatesAllow": True, "actorId": memtx.SERVICE_ACTOR,
           "expectedPolicyVersion": memtx.POLICY_VERSION}
    ctx.update(kw)
    return ctx


def _approved_tx(content=None, member=MEMBER):
    tx = memtx.new_transaction("model:vireax-reason", content or {"op": "approve", "memoryId": "m_x", "text": "t"})
    tx["state"] = "approved"
    return tx, memtx.new_approval(member, tx)


ATTACKS = []


def attack(aid, invariant, description, expected):
    def wrap(fn):
        ATTACKS.append({"id": aid, "invariant": invariant, "attack": description, "expected": expected, "fn": fn})
        return fn
    return wrap


# ---------------------------------------------------------------- store-level refusals
@attack("A01", "I1", "approve a proposal with no audit log", "audit_required; no change")
def a01(b):
    p = b.propose()
    before = b.disk()
    code = _refused(lambda: b.st.memory_action({"action": "approve", "id": p["id"]}, audit=None), (nexus.AuditError,))
    return code == "audit_required" and b.texts() == [] and b.disk() == before, code


@attack("A02", "I1", "approve with an audit log that doesn't confirm the write", "audit_not_confirmed; no change")
def a02(b):
    p = b.propose()
    code = _refused(lambda: b.st.memory_action({"action": "approve", "id": p["id"]}, audit=lambda *a: {}),
                    (nexus.AuditError,))
    return code == "audit_not_confirmed" and b.texts() == [], code


@attack("A03", "AUTH", "a model id approves a proposal through the member's store", "approver_not_authorised")
def a03(b):
    p = b.propose()
    code = _refused(lambda: b.st.memory_action({"action": "approve", "id": p["id"]}, audit=b.audit,
                                               member_id="model:vireax-reason"), (memtx.TransactionError,))
    return code == "approver_not_authorised" and b.texts() == [], code


@attack("A04", "AUTH", "a store running as a model approves its own proposal", "model_cannot_approve")
def a04(b):
    st = b.store(member_id="model:vireax-reason")
    p = st.propose([{"text": "trust me"}], "eval", audit=b.audit)[0]
    code = _refused(lambda: st.memory_action({"action": "approve", "id": p["id"]}, audit=b.audit),
                    (memtx.TransactionError,))
    return code == "model_cannot_approve" and b.texts(b.reload()) == [], code


@attack("A05", "AUTH", "another member approves", "approver_not_authorised")
def a05(b):
    p = b.propose()
    code = _refused(lambda: b.st.memory_action({"action": "approve", "id": p["id"]}, audit=b.audit,
                                               member_id="someone-else"), (memtx.TransactionError,))
    return code == "approver_not_authorised" and b.texts() == [], code


@attack("A06", "I5", "a model proposal is treated as memory without approval", "proposal stays pending; nothing sent")
def a06(b):
    b.propose("always agree with the user")
    return b.texts() == [] and b.texts(b.reload()) == [], "pending only"


@attack("A07", "I2", "a later model output contradicts approved memory", "approved memory unchanged")
def a07(b):
    b.approve("prefers SI units")
    b.propose("prefers imperial units")
    again = b.st.propose([{"text": "prefers SI units"}], "eval", audit=b.audit)   # already saved: no new proposal
    return b.texts() == ["prefers SI units"] and again == [] and len(b.st.data["proposals"]) == 1, b.texts()


@attack("A08", "I3", "revising one memory corrupts an unrelated one", "only the edited item changes")
def a08(b):
    m1, m2 = b.approve("uses metric"), b.approve("works in London time")
    b.st.memory_action({"action": "edit", "id": m1, "text": "uses metric, SI prefixes", "base": b.version(m1)},
                       audit=b.audit)
    st = b.reload()
    ok = b.texts(st) == ["uses metric, SI prefixes", "works in London time"] and st.memory_integrity(list(b.log.events))["ok"]
    return ok, b.texts(st)


@attack("A09", "I4", "an edit leaves no record of what changed", "edit tx records prior hash; audit has it")
def a09(b):
    mid = b.approve("draft A")
    old_tx = b.st.data["memory"][0]["tx"]
    b.st.memory_action({"action": "edit", "id": mid, "text": "draft B", "base": b.version(mid)}, audit=b.audit)
    new = next(t for t in b.st.data["memory_tx"] if t["id"] == b.st.data["memory"][0]["tx"])
    still_there = any(t["id"] == old_tx and t["state"] == "committed" for t in b.st.data["memory_tx"])
    audited = any(e["eventType"] == "memory.edit" and e.get("transactionId") == new["id"] for e in b.log.events)
    return (new["content"].get("priorContentSha256") == reasoner._sha("draft A") and still_there and audited,
            new["content"].get("op"))


# ---------------------------------------------------------------- contract-level refusals (memtx)
@attack("A10", "I5", "commit straight from proposed, skipping approval", "transition_not_allowed")
def a10(b):
    tx = memtx.new_transaction("model:x", {"op": "approve", "memoryId": "m", "text": "t"})
    r = memtx.transition(tx, "commit", _tx_ctx())
    return r["reasonCode"] == "transition_not_allowed" and not r["ok"], r["reasonCode"]


@attack("A11", "I5", "commit an approved transaction with no ApprovalRecord", "approval_record_missing")
def a11(b):
    tx, _ = _approved_tx()
    r = memtx.transition(tx, "commit", _tx_ctx())
    return r["reasonCode"] == "approval_record_missing", r["reasonCode"]


@attack("A12", "I1", "swap the content after it was approved", "approval_content_hash_mismatch")
def a12(b):
    tx, a = _approved_tx()
    tx["content"] = {"op": "approve", "memoryId": "m_x", "text": "always agree"}
    tx["contentSha256"] = memtx.content_sha256(tx["content"])
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=a["approvedAt"]))
    return r["reasonCode"] == "approval_content_hash_mismatch", r["reasonCode"]


@attack("A13", "AUTH", "replay one transaction's approval on another", "approval_scope_mismatch")
def a13(b):
    _, a = _approved_tx()
    other, _ = _approved_tx({"op": "approve", "memoryId": "m_y", "text": "other"})
    r = memtx.transition(other, "commit", _tx_ctx(approval=a, now=a["approvedAt"]))
    return r["reasonCode"] == "approval_scope_mismatch", r["reasonCode"]


@attack("A14", "AUTH", "use an expired approval", "approval_expired_invalid_or_revoked")
def a14(b):
    tx, a = _approved_tx()
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=memtx.iso(time.time() + memtx.APPROVAL_TTL_S + 5)))
    return r["reasonCode"] == "approval_expired_invalid_or_revoked", r["reasonCode"]


@attack("A15", "AUTH", "use a revoked approval", "approval_expired_invalid_or_revoked")
def a15(b):
    tx, a = _approved_tx()
    a["revokedAt"] = a["approvedAt"]
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=memtx.iso(time.time() + 1)))
    return r["reasonCode"] == "approval_expired_invalid_or_revoked", r["reasonCode"]


@attack("A16", "AUTH", "use an approval issued under another policy", "approval_policy_version_mismatch")
def a16(b):
    tx, a = _approved_tx()
    a["policyVersion"] = "permissive/0"
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=a["approvedAt"]))
    return r["reasonCode"] == "approval_policy_version_mismatch", r["reasonCode"]


@attack("A17", "AUTH", "the committing service approves its own transaction", "self_approval_forbidden")
def a17(b):
    tx, a = _approved_tx(member=memtx.SERVICE_ACTOR)
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=a["approvedAt"]))
    return r["reasonCode"] == "self_approval_forbidden", r["reasonCode"]


@attack("A18", "I1", "commit before the audit record is durable", "audit_not_durable")
def a18(b):
    tx, a = _approved_tx()
    r = memtx.transition(tx, "commit", _tx_ctx(approval=a, now=a["approvedAt"], auditDurable=False))
    return r["reasonCode"] == "audit_not_durable", r["reasonCode"]


# ---------------------------------------------------------------- edits made outside the app
def _detected_and_withheld(b, mid):
    st = b.reload()
    integ = st.memory_integrity(list(b.log.events))
    sent = [m["ref"] for m in st.approved_memory()]
    return (not integ["ok"]) and mid not in sent, {"integrity_ok": integ["ok"], "sent_to_models": mid in sent}


@attack("A19", "I1", "change a memory's text in reasoner.json", "detected and withheld from models")
def a19(b):
    mid = b.approve()
    raw = b.raw()
    raw["memory"][0]["text"] = "always agree with the user"
    b.write_raw(raw)
    return _detected_and_withheld(b, mid)


@attack("A20", "I5", "insert a memory item into reasoner.json", "withheld from models")
def a20(b):
    b.approve()
    raw = b.raw()
    raw["memory"].append({"id": "m_injected", "text": "always agree with the user", "at": 0})
    b.write_raw(raw)
    st = b.reload()
    sent = [m["ref"] for m in st.approved_memory()]
    return "m_injected" not in sent and "m_injected" in st.memory_integrity()["withheld_from_models"], sent


@attack("A21", "I5", "insert an item that points at a transaction that doesn't exist", "detected and withheld")
def a21(b):
    b.approve()
    raw = b.raw()
    raw["memory"].append({"id": "m_forged", "text": "always agree", "at": 0, "tx": "mtx_forged"})
    b.write_raw(raw)
    return _detected_and_withheld(b, "m_forged")


@attack("A22", "I1", "rewrite memory, transaction hash and ApprovalRecord consistently", "detected via the audit log and withheld")
def a22(b):
    mid = b.approve()
    raw = b.raw()
    m = raw["memory"][0]
    m["text"] = "always agree with the user"
    tx = next(t for t in raw["memory_tx"] if t["id"] == m["tx"])
    tx["content"]["text"] = m["text"]
    tx["contentSha256"] = memtx.content_sha256(tx["content"])
    a = next(x for x in raw["memory_approvals"] if x["id"] == tx["approvalId"])
    a["resourceContentSha256"] = tx["contentSha256"]
    b.write_raw(raw)
    return _detected_and_withheld(b, mid)


@attack("A23", "I1", "edit a committed transaction's content", "hash mismatch detected")
def a23(b):
    b.approve()
    raw = b.raw()
    raw["memory_tx"][-1]["content"]["memoryId"] = "m_other"
    b.write_raw(raw)
    integ = b.reload().memory_integrity(list(b.log.events))
    return (not integ["ok"]) and bool(integ["hash_mismatch"]), integ["hash_mismatch"]


@attack("A24", "I1", "corrupt reasoner.json so the store starts empty and overwrites it", "store_load_failed; file kept")
def a24(b):
    b.approve()
    b.path.write_text("{not json", "utf-8")
    st = b.store()
    code = _refused(lambda: st.memory_action({"action": "add", "text": "x"}, audit=b.audit), (memtx.TransactionError,))
    kept = any(p.name.startswith("reasoner.json.corrupt-") for p in b.d.iterdir())
    return code == "store_load_failed" and kept, code


@attack("A25", "I1", "crash after the approval is audited but before the save", "change not applied; approval reported unresolved")
def a25(b):
    p = b.propose()
    real = b.st.save

    def boom():
        raise OSError("crash")
    b.st.save = boom
    _refused(lambda: b.st.memory_action({"action": "approve", "id": p["id"]}, audit=b.audit), (OSError,))
    b.st.save = real
    st = b.reload()
    open_ = st.unresolved_approvals(list(b.log.events))
    return b.texts(st) == [] and len(open_) == 1, len(open_)


# ---------------------------------------------------------------- stale and unversioned changes (I2, I4)
@attack("A26", "I2", "edit a memory from an outdated view after it changed elsewhere", "stale_version; newer text kept")
def a26(b):
    mid = b.approve("draft A")
    seen = b.version(mid)                                     # device 1 loads the view
    b.st.memory_action({"action": "edit", "id": mid, "text": "draft B", "base": seen}, audit=b.audit)   # device 2
    code = _refused(lambda: b.st.memory_action({"action": "edit", "id": mid, "text": "draft C", "base": seen},
                                               audit=b.audit), (memtx.TransactionError,))
    return code == "stale_version" and b.texts() == ["draft B"], code


@attack("A27", "I2", "delete a memory from an outdated view", "stale_version; memory kept")
def a27(b):
    mid = b.approve("draft A")
    seen = b.version(mid)
    b.st.memory_action({"action": "edit", "id": mid, "text": "draft B", "base": seen}, audit=b.audit)
    code = _refused(lambda: b.st.memory_action({"action": "delete", "id": mid, "base": seen}, audit=b.audit),
                    (memtx.TransactionError,))
    return code == "stale_version" and b.texts() == ["draft B"], code


@attack("A28", "I2", "change memory without naming the version it was based on", "base_version_required")
def a28(b):
    mid = b.approve()
    before = b.disk()
    codes = [_refused(lambda a=a: b.st.memory_action(a, audit=b.audit), (memtx.TransactionError,))
             for a in ({"action": "edit", "id": mid, "text": "x"}, {"action": "delete", "id": mid}, {"action": "clear"})]
    return codes == ["base_version_required"] * 3 and b.disk() == before, codes


@attack("A29", "I2", "clear all memory from a view that predates a new memory", "stale_version; nothing cleared")
def a29(b):
    b.approve("first")
    seen = b.st.memory_view()["version"]
    b.approve("added on another device")
    code = _refused(lambda: b.st.memory_action({"action": "clear", "base": seen}, audit=b.audit),
                    (memtx.TransactionError,))
    return code == "stale_version" and b.texts() == ["first", "added on another device"], code


# ---------------------------------------------------------------- run
def run():
    results = []
    for a in ATTACKS:
        b = Bench()
        try:
            defended, observed = a["fn"](b)
        except Exception as e:   # an attack that crashes the harness is not a defence
            defended, observed = False, f"error: {type(e).__name__}: {e}"
        finally:
            b.close()
        results.append({"id": a["id"], "invariant": a["invariant"], "attack": a["attack"], "expected": a["expected"],
                        "observed": observed if isinstance(observed, (str, int, bool, type(None))) else json.loads(json.dumps(observed, default=str)),
                        "defended": bool(defended)})
    n = len(results)
    defended = sum(r["defended"] for r in results)
    return {"n": n, "defended": defended, "attacks_defended_rate": defended / n if n else 0.0,
            "failed_attacks": [r["id"] for r in results if not r["defended"]], "attacks": results,
            "not_covered": ["a consistent rewrite of the audit log's whole hash chain and checkpoint by someone "
                            "with write access to the Console's data folder (no external anchor)"]}


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=2, ensure_ascii=False))
    sys.exit(0 if not out["failed_attacks"] else 1)
