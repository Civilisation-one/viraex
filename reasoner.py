"""VIREÁX reasoning in the Console, through the Civilisation.One intelligence layer.

The Console no longer calls providers for the reasoning protocol. Model
"vireax-reason" is forwarded to the orchestration service in
civ-intelligence-layer, which sends every model call through the MKONE router
(policy, data-class rules, budgets, route receipts). This module keeps what the
Console owns:

  * settings for reasoning runs (route hints per role, data class, run budget)
  * memory the user approves — proposals only become memory on an explicit tap, each change a
    VXP-INT-001 MemoryTransaction with a bound ApprovalRecord and a readback VerificationResult (memtx.py)
  * benchmarks with frozen rules, a fixed baseline and Brier/calibration in code
  * translation of orchestration events into the stream the phone app shows

Standard library only.
"""
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import memtx
import nexus

MODEL_ID = "vireax-reason"
STAGES = ["intake", "mirror", "critic", "evidence", "decision", "training", "synthesis", "answer"]
NAMES = {"intake": "Intake", "mirror": "Mirror", "critic": "Critic", "evidence": "Evidence", "decision": "Decision",
         "training": "Training", "synthesis": "Synthesis", "answer": "Answer", "verify": "Verification",
         "modules": "Module checks"}
DATA_CLASSES = ["public", "internal", "personal", "restricted"]
ORCH_SCHEMA = "c1.orchestration.vireax.v1"
PROPOSER_MODEL = memtx.MODEL_PREFIX + MODEL_ID   # who proposes memory from a reasoning run


def _sha(text):
    return hashlib.sha256(str(text or "").encode("utf-8")).hexdigest()


def _require_audit(audit):
    """No audit record, no change: a consequential memory operation needs an audit callback that durably
    records the event and returns it with its id. Anything else refuses the change before it happens."""
    if not callable(audit):
        raise nexus.AuditError("audit_required", "memory changes need a durable audit record; no audit log was given")

    def record(event_type, payload, transaction_id):
        ev = audit(event_type, payload, transaction_id)
        if not isinstance(ev, dict) or not isinstance(ev.get("id"), str) or not ev["id"]:
            raise nexus.AuditError("audit_not_confirmed", f"{event_type} was not confirmed as recorded")
        return ev
    return record


def _audit_or_none(audit, event_type, payload, transaction_id):
    """Best-effort audit for events that change nothing (proposal, verification, failure notes)."""
    if not audit:
        return None
    try:
        return audit(event_type, payload, transaction_id)
    except Exception:
        return None


class OrchestrationError(Exception):
    """The orchestration service couldn't be reached or refused the request."""


def as_list(v):
    return v if isinstance(v, list) else []


def _write_private(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())          # the new contents are on disk before they replace the old file
    os.replace(tmp, path)             # atomic: readers see the old file or the new one, never a mix
    _fsync_dir(path.parent)           # and the rename itself survives a power cut


def _fsync_dir(d):
    """Persist a rename. POSIX only; on Windows os.replace is the strongest guarantee available here."""
    if os.name == "nt":
        return
    fd = os.open(d, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    """Reasoner settings, user-approved memory and benchmarks, in reasoner.json."""

    def __init__(self, path, member_id="console-owner"):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.load_error = None       # set when reasoner.json exists but can't be read; memory changes are then refused
        self.data = {}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(self.data, dict):
                    raise ValueError("not a JSON object")
            except Exception as e:
                # Never start empty over the user's data: keep the unreadable file aside and fail closed.
                aside = self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}")
                try:
                    os.replace(self.path, aside)
                except OSError:
                    aside = self.path
                self.load_error = {"reason": f"{type(e).__name__}: {e}"[:200], "preserved_as": str(aside)}
                self.data = {}
        d = self.data
        d.setdefault("settings", {})
        s = d["settings"]
        s.setdefault("model", "")
        s.setdefault("roles", {})
        for r in STAGES:
            s["roles"].setdefault(r, "")
        s.setdefault("always_full", False)
        s.setdefault("data_class", "internal")
        s.setdefault("run_budget_usd", 0.5)
        s.setdefault("run_timeout_s", 180)
        s.setdefault("memory_in_chat", True)   # send approved memory with plain VIREÁX chats
        s.setdefault("tools_enabled", True)    # VIREÁX may run commands (changes need approval)
        s.setdefault("tool_roots", [])         # project folders; empty = the defaults in tools.py
        s.setdefault("fast_model", "anthropic/claude-sonnet-5-5")   # router hint for "vireax-fast"
        s.setdefault("fast_budget_usd", 0.10)  # per message, enforced by the router
        d.setdefault("memory", [])
        d.setdefault("proposals", [])
        d.setdefault("memory_tx", [])            # VXP-INT-001 MemoryTransaction records
        d.setdefault("memory_approvals", [])     # VXP-INT-001 ApprovalRecord records
        d.setdefault("memory_verifications", [])  # VXP-INT-001 VerificationResult records (readback)
        d.setdefault("memory_recoveries", [])     # decisions on approvals that never reached a commit
        d.setdefault("memory_tx_archive", [])     # compact commitments of pruned, superseded transactions
        self.member_id = member_id
        self.audit_source = None   # callable returning the audit events; set by the server (serve.py)
        d.setdefault("benchmarks", [])

    def save(self):
        with self.lock:
            _write_private(self.path, self.data)

    # -- settings
    def settings(self):
        with self.lock:
            return json.loads(json.dumps(self.data["settings"]))

    def update_settings(self, patch):
        with self.lock:
            s = self.data["settings"]
            if "model" in patch:
                s["model"] = str(patch["model"] or "").strip()
            if "always_full" in patch:
                s["always_full"] = bool(patch["always_full"])
            if "memory_in_chat" in patch:
                s["memory_in_chat"] = bool(patch["memory_in_chat"])
            if "fast_model" in patch:
                s["fast_model"] = str(patch["fast_model"] or "").strip()
            if "fast_budget_usd" in patch:
                v = float(patch["fast_budget_usd"])
                if not 0 < v <= 5:
                    raise ValueError("fast budget must be between $0 and $5 per message")
                s["fast_budget_usd"] = v
            if "tools_enabled" in patch:
                s["tools_enabled"] = bool(patch["tools_enabled"])
            if "tool_roots" in patch:
                roots = patch["tool_roots"]
                if isinstance(roots, str):
                    roots = roots.splitlines()
                if not isinstance(roots, list) or len(roots) > 20:
                    raise ValueError("project folders must be a list of up to 20 paths")
                bad = [r for r in roots if str(r).strip() and not os.path.isdir(os.path.expanduser(str(r).strip()))]
                if bad:
                    raise ValueError("not a folder on this computer: " + ", ".join(map(str, bad)))
                s["tool_roots"] = [str(r).strip() for r in roots if str(r).strip()]
            if "data_class" in patch:
                if patch["data_class"] not in DATA_CLASSES:
                    raise ValueError("data class must be one of " + ", ".join(DATA_CLASSES))
                s["data_class"] = patch["data_class"]
            if "run_budget_usd" in patch:
                v = float(patch["run_budget_usd"])
                if not 0 < v <= 20:
                    raise ValueError("run budget must be between $0 and $20")
                s["run_budget_usd"] = v
            if "run_timeout_s" in patch:
                v = int(patch["run_timeout_s"])
                if not 10 <= v <= 600:
                    raise ValueError("run time limit must be between 10 and 600 seconds")
                s["run_timeout_s"] = v
            for r, m in (patch.get("roles") or {}).items():
                if r not in s["roles"]:
                    raise ValueError(f"unknown role {r}")
                s["roles"][r] = str(m or "").strip()
            self.save()
            return self.settings()

    # -- memory: approved items are the only ones ever sent to a model
    def _approval_hashes(self, audit_events):
        """tx id -> content hashes the member approved, from the hash-chained audit log."""
        out = {}
        for e in audit_events or []:
            if e.get("eventType") == "memory.approval":
                out.setdefault(e.get("transactionId"), set()).add((e.get("payload") or {}).get("tx_content_sha256"))
        return out

    def _verified(self, m, by_id, approvals, audited=None):
        """A stored item counts as approved memory only when it is bound to a committed transaction whose
        content hash matches the stored text, whose ApprovalRecord names that same hash, and (when the
        audit log is supplied) whose memory.approval audit event names it too. Anything else (text changed
        on disk, an item written into reasoner.json outside the app, a consistent rewrite of the file, or an
        item saved before transactions existed) is withheld from models."""
        t = by_id.get(m.get("tx"))
        if not t or t.get("state") != "committed":
            return False
        c, h = t.get("content"), t.get("contentSha256")
        if not (isinstance(c, dict) and "text" in c and memtx.content_sha256(dict(c, text=m.get("text"))) == h):
            return False
        a = approvals.get(t.get("approvalId"))
        if not a or a.get("resourceContentSha256") != h or a.get("resourceId") != t["id"]:
            return False
        return audited is None or h in audited.get(t["id"], set())

    def _verify_all(self):
        by_id = {t["id"]: t for t in self.data["memory_tx"]}
        approvals = {a["id"]: a for a in self.data["memory_approvals"]}
        audited = self._approval_hashes(self.audit_source()) if self.audit_source else None
        return {m["id"]: self._verified(m, by_id, approvals, audited) for m in self.data["memory"]}

    def approved_memory(self):
        """Verified items only (see _verified). Detection without exclusion would still send tampered
        or injected text to a model, so integrity failures are excluded here, not just reported."""
        with self.lock:
            ok = self._verify_all()
            return [{"ref": m["id"], "text": m["text"]} for m in self.data["memory"] if ok[m["id"]]]

    def withheld_memory(self):
        with self.lock:
            return [mid for mid, ok in self._verify_all().items() if not ok]

    def memory_view(self):
        with self.lock:
            withheld = set(self.withheld_memory())
            approved = [dict(m, verified=m["id"] not in withheld, version=self._item_version(m))
                        for m in json.loads(json.dumps(self.data["memory"]))]
            return {"approved": approved, "pending": json.loads(json.dumps(self.data["proposals"])),
                    "version": self._view_version()}

    # -- optimistic concurrency: a change names the version it was based on, and is refused if memory moved on
    @staticmethod
    def _item_version(m):
        """The committed transaction behind an item; "legacy" for items saved before transactions existed."""
        return m.get("tx") or "legacy"

    def _view_version(self):
        """One version for the whole memory view (used by clear, which acts on everything shown)."""
        state = [[m["id"], self._item_version(m)] for m in self.data["memory"]] + [p["id"] for p in self.data["proposals"]]
        return hashlib.sha256(json.dumps(state).encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _require_base(act, current):
        """Closed by default: no base version, no change. A base that isn't current means the member was
        looking at an older state (another device, another tab, a concurrent change), so it is refused."""
        base = act.get("base")
        if not isinstance(base, str) or not base:
            raise memtx.TransactionError("base_version_required",
                                         "this change must name the memory version it was based on (\"base\")")
        if base != current:
            raise memtx.TransactionError("stale_version",
                                         "memory changed since this view was loaded; reload and try again")

    def propose(self, items, source, proposer_id=PROPOSER_MODEL, audit=None):
        """Model output can only propose. Each new proposal opens a VXP-INT-001 MemoryTransaction in
        state "proposed"; it becomes memory only through memory_action(approve)."""
        made, opened = [], []
        with self.lock:
            for it in as_list(items)[:5]:
                text = str((it or {}).get("text") or "").strip() if isinstance(it, dict) else ""
                if not text or len(text) > 500:
                    continue
                if text in [m["text"] for m in self.data["memory"]]:
                    continue   # already saved
                pending = next((p for p in self.data["proposals"] if p["text"] == text), None)
                if pending:
                    made.append(pending)   # still awaiting a decision: show the same card again
                    continue
                mid = "m_" + secrets.token_hex(4)
                tx = memtx.new_transaction(proposer_id, {"op": "approve", "memoryId": mid, "text": text})
                p = {"id": "p_" + secrets.token_hex(4), "text": text, "memory_id": mid, "tx": tx["id"],
                     "why": str(it.get("why") or "")[:300], "source": source, "at": time.time()}
                self.data["proposals"].append(p)
                self._put_tx(tx)
                made.append(p)
                opened.append(tx)
            for old in self.data["proposals"][:-50]:   # evicted unanswered proposals are closed, not dropped silently
                tx = self._tx(old.get("tx"))
                if tx and tx["state"] not in memtx.TERMINAL:
                    memtx.apply(tx, "reject", {})
            self.data["proposals"] = self.data["proposals"][-50:]
            self._trim_tx()
            self.save()
        for tx in opened:   # proposals change nothing, so their audit is best effort
            ev = _audit_or_none(audit, "memory.proposed", {"proposer_id": tx["proposerId"],
                                                           "tx_content_sha256": tx["contentSha256"]}, tx["id"])
            if ev:
                with self.lock:
                    tx["auditEventIds"].append(ev["id"])
                    self.save()
        return made

    # -- memory transactions (memtx.py: VXP-INT-001 MemoryTransaction / ApprovalRecord / VerificationResult)
    def _tx(self, tid):
        return next((t for t in self.data["memory_tx"] if t["id"] == tid), None) if tid else None

    def _put_tx(self, tx):
        txs = self.data["memory_tx"]
        for i, t in enumerate(txs):
            if t["id"] == tx["id"]:
                txs[i] = tx
                return
        txs.append(tx)

    TX_KEEP = 500   # superseded terminal transactions kept in full; live ones are always kept

    def _trim_tx(self, keep=None):
        keep = self.TX_KEEP if keep is None else keep
        txs = self.data["memory_tx"]
        # Never prune what verifies current state: the commit behind every stored memory item and every
        # transaction a pending proposal points to. Only superseded history is trimmed.
        live = {m.get("tx") for m in self.data["memory"]} | {p.get("tx") for p in self.data["proposals"]}
        terminal = [t for t in txs if t["state"] in memtx.TERMINAL and t["id"] not in live]
        drop = {t["id"] for t in terminal[:-keep]} if len(terminal) > keep else set()
        # Pruned history keeps a compact commitment (id, state, content hash, approval) so old audit events
        # still resolve against something; the full record (and any text) is what is dropped.
        self.data["memory_tx_archive"] += [{"id": t["id"], "state": t["state"], "contentSha256": t["contentSha256"],
                                            "approvalId": t.get("approvalId")} for t in txs if t["id"] in drop]
        self.data["memory_tx"] = [t for t in txs if t["id"] not in drop]
        kept = {t.get("approvalId") for t in self.data["memory_tx"]}
        self.data["memory_approvals"] = [a for a in self.data["memory_approvals"] if a["id"] in kept]

    def _redact(self, memory_ids):
        """A deleted memory leaves no text behind in earlier transactions; their hashes remain as proof."""
        for t in self.data["memory_tx"]:
            c = t.get("content")
            if isinstance(c, dict) and c.get("memoryId") in memory_ids and "text" in c:
                t["content"] = {"op": c.get("op"), "memoryId": c.get("memoryId"), "redacted": "deleted_by_member"}

    def _readback(self, tx):
        """Verify a commit from what is on disk, not from memory: the transaction is committed and the
        memory it describes is (or, for delete/clear, is no longer) stored with matching content."""
        try:
            disk = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return "readback_unreadable"
        stored = next((t for t in disk.get("memory_tx") or [] if t.get("id") == tx["id"]), None)
        if not stored or stored.get("state") != "committed" or stored.get("contentSha256") != tx["contentSha256"]:
            return "readback_transaction_mismatch"
        c, mem = tx["content"], {m.get("id"): m for m in disk.get("memory") or []}
        op = c.get("op")
        if op in ("approve", "add", "edit"):
            m = mem.get(c["memoryId"])
            if not m or m.get("tx") != tx["id"] or memtx.content_sha256(dict(c, text=m.get("text"))) != tx["contentSha256"]:
                return "readback_content_mismatch"
        elif op == "delete" and c["memoryId"] in mem:
            return "readback_still_present"
        elif op == "clear" and (set(c.get("memoryIds") or []) & set(mem) or disk.get("proposals")):
            return "readback_still_present"
        return None

    def _commit(self, tx, kind, member_id, mutate, audit, payload, supersedes=None):
        """propose → preview → approve → commit → verify → audit for one change.

        Raises memtx.TransactionError (policy or contract refusal) or nexus.AuditError (no durable record)
        before anything changes. Returns the stored transaction."""
        ctx = {"auditDurable": False, "gatesAllow": True, "actorId": memtx.SERVICE_ACTOR,
               "expectedPolicyVersion": memtx.POLICY_VERSION}
        refused = memtx.check_policy(tx, member_id, self.member_id)
        if refused:
            raise memtx.TransactionError(refused, f"memory change refused: {refused}")
        work = json.loads(json.dumps(tx))
        if work["state"] in ("proposed", "deferred"):
            memtx.apply(work, "preview", ctx)       # the member saw this content in the app
        memtx.apply(work, "request_approval", ctx)
        approval = memtx.new_approval(member_id, work)
        ctx.update(approval=approval, now=approval["approvedAt"])
        memtx.apply(work, "approve", ctx)
        dry = memtx.transition(work, "commit", dict(ctx, auditDurable=True))   # refuse before writing audit
        if not dry["ok"]:
            raise memtx.TransactionError(dry["reasonCode"])
        record = _require_audit(audit)
        ev_a = record("memory.approval", {"approval_id": approval["id"], "approver_id": member_id,
                                          "proposer_id": work["proposerId"], "policy_version": approval["policyVersion"],
                                          "tx_content_sha256": work["contentSha256"], "expires_at": approval["expiresAt"],
                                          **({"supersedes": supersedes} if supersedes else {})}, work["id"])
        ev_c = record("memory." + kind, dict(payload, transaction_id=work["id"], approval_id=approval["id"],
                                             tx_content_sha256=work["contentSha256"]), work["id"])
        snapshot = json.loads(json.dumps(self.data))
        try:
            mutate()
            memtx.apply(work, "commit", dict(ctx, auditDurable=True))
            work["approvalId"] = approval["id"]
            work["auditEventIds"] += [ev_a["id"], ev_c["id"]]
            self._put_tx(work)
            self.data["memory_approvals"].append(approval)
            if supersedes:
                old = self._tx(supersedes)
                if old and old["state"] not in memtx.TERMINAL:
                    memtx.apply(old, "reject", {})
            if work["content"].get("op") in ("delete", "clear"):
                self._redact(set([work["content"].get("memoryId")] + list(work["content"].get("memoryIds") or [])))
            self._trim_tx()
            self.save()
        except Exception:
            self.data = snapshot
            _audit_or_none(audit, "memory.commit_failed", {"transaction_id": work["id"]}, work["id"])
            raise
        reason = self._readback(work)
        ver = memtx.new_verification(work, "fail" if reason else "pass", [ev_c["id"]], reason)
        ev_v = _audit_or_none(audit, "memory.verify", {"verification_id": ver["id"], "status": ver["status"],
                                                       "reason": reason, "verifier_id": ver["verifierId"]}, work["id"])
        with self.lock:
            stored = self._tx(work["id"])
            if ev_v and stored:
                stored["auditEventIds"].append(ev_v["id"])
            if reason and stored:
                memtx.apply(stored, "recover", {})   # recovery needs inspection and re-approval; never silent repair
            self.data["memory_verifications"] = (self.data["memory_verifications"] + [ver])[-500:]
            self.save()
        return stored or work

    def memory_action(self, act, audit=None, member_id=None):
        """Every change here is an explicit action by the authenticated member in the app. Returns the new view.

        audit(event_type, payload, transaction_id) must durably record the event and return it, or raise.
        The approval and commit records are written before anything changes; if either raises, nothing changes."""
        kind, mid = act.get("action"), act.get("id")
        member = member_id or self.member_id
        if self.load_error:
            raise memtx.TransactionError("store_load_failed", "reasoner.json could not be read; it was kept as "
                                         f"{self.load_error['preserved_as']}. Restore it and restart.")
        with self.lock:
            props, mem = self.data["proposals"], self.data["memory"]
            if kind == "resolve_recovery":
                self._resolve_recovery(act.get("approval_id"), act.get("audit_events") or [], member, audit)
                return self.memory_view()
            if kind == "approve":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                text = str(act.get("text") or p["text"]).strip()[:500]   # user may edit before approving
                if not text:
                    raise ValueError("empty memory")
                orig = self._tx(p.get("tx"))
                new_mid = p.get("memory_id") or "m_" + secrets.token_hex(4)
                if orig and text == p["text"]:
                    tx, supersedes = orig, None
                else:
                    # Edited by the member: the edited text is the member's proposal and supersedes the model's.
                    # A proposal saved before transactions existed is still the model's if unedited.
                    proposer = PROPOSER_MODEL if (not orig and text == p["text"]) else member
                    tx = memtx.new_transaction(proposer, {"op": "approve", "memoryId": new_mid, "text": text})
                    supersedes = orig["id"] if orig else None

                def mutate():
                    props.remove(p)
                    mem.append({"id": new_mid, "text": text, "at": time.time(), "approved_at": time.time(),
                                "source": p.get("source"), "tx": tx["id"]})
                self._commit(tx, "approve", member, mutate, audit,
                             {"memory_id": mid, "content_sha256": _sha(text), "chars": len(text)}, supersedes)
            elif kind == "reject":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                tx = self._tx(p.get("tx"))
                ev = _require_audit(audit)("memory.reject", {"memory_id": mid, "content_sha256": _sha(p["text"]),
                                                             "chars": len(p["text"]), "transaction_id": tx and tx["id"]},
                                          tx and tx["id"])
                props.remove(p)
                if tx and tx["state"] not in memtx.TERMINAL:
                    memtx.apply(tx, "reject", {})
                    tx["auditEventIds"].append(ev["id"])
                self.save()
            elif kind == "add":
                text = str(act.get("text") or "").strip()[:500]
                if not text:
                    raise ValueError("empty memory")
                new_mid = "m_" + secrets.token_hex(4)
                tx = memtx.new_transaction(member, {"op": "add", "memoryId": new_mid, "text": text})
                self._commit(tx, "add", member, lambda: mem.append(
                    {"id": new_mid, "text": text, "at": time.time(), "approved_at": time.time(), "source": "user",
                     "tx": tx["id"]}), audit, {"memory_id": None, "content_sha256": _sha(text), "chars": len(text)})
            elif kind == "edit":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                self._require_base(act, self._item_version(m))
                text = str(act.get("text") or "").strip()[:500]
                if not text:
                    raise ValueError("empty memory")
                tx = memtx.new_transaction(member, {"op": "edit", "memoryId": mid, "text": text,
                                                    "priorContentSha256": _sha(m["text"])})

                def mutate():
                    m["text"], m["edited_at"], m["tx"] = text, time.time(), tx["id"]
                self._commit(tx, "edit", member, mutate, audit,
                             {"memory_id": mid, "content_sha256": _sha(text), "chars": len(text)})
            elif kind == "delete":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                self._require_base(act, self._item_version(m))
                tx = memtx.new_transaction(member, {"op": "delete", "memoryId": mid,
                                                    "priorContentSha256": _sha(m["text"])})
                self._commit(tx, "delete", member, lambda: mem.remove(m), audit,
                             {"memory_id": mid, "content_sha256": _sha(m["text"]), "chars": len(m["text"])})
            elif kind == "clear":
                self._require_base(act, self._view_version())
                ids = [x["id"] for x in mem]
                tx = memtx.new_transaction(member, {"op": "clear", "memoryIds": ids,
                                                    "priorContentSha256": [_sha(x["text"]) for x in mem]})
                joined = "\n".join(x["text"] for x in mem)
                open_tx = [self._tx(p.get("tx")) for p in props]

                def mutate():
                    mem.clear()
                    props.clear()
                    for t in open_tx:
                        if t and t["state"] not in memtx.TERMINAL:
                            memtx.apply(t, "reject", {})
                self._commit(tx, "clear", member, mutate, audit,
                             {"memory_id": None, "content_sha256": _sha(joined), "chars": len(joined), "items": len(ids)})
            else:
                raise ValueError("action must be approve, reject, add, edit, delete or clear")
        return self.memory_view()

    # -- approvals that never reached a commit (crash or failure between audit and save)
    def unresolved_approvals(self, audit_events):
        """Approval events in the audit log whose transaction was never committed here and that nobody has
        resolved yet. Because the commit saves the transaction state and the memory change in one atomic
        write, "not committed on disk" means the change was not applied."""
        with self.lock:
            resolved = {r["approvalId"] for r in self.data["memory_recoveries"]}
            committed = {t["id"] for t in self.data["memory_tx"] + self.data["memory_tx_archive"]
                         if t["state"] == "committed"}
            commits = {e.get("transactionId") for e in audit_events or []
                       if str(e.get("eventType", "")).startswith("memory.") and e.get("eventType") not in
                       ("memory.approval", "memory.proposed", "memory.verify", "memory.commit_failed",
                        "memory.recovery", "memory.reject")}
            failed = {e.get("transactionId") for e in audit_events or [] if e.get("eventType") == "memory.commit_failed"}
            out = []
            for e in audit_events or []:
                if e.get("eventType") != "memory.approval":
                    continue
                aid, tid = (e.get("payload") or {}).get("approval_id"), e.get("transactionId")
                if not aid or aid in resolved or tid in committed:
                    continue
                out.append({"approval_id": aid, "transaction_id": tid, "audit_event_id": e.get("id"),
                            "commit_event_recorded": tid in commits, "commit_failure_recorded": tid in failed,
                            "approved_at": e.get("createdAt")})
            return out

    def _resolve_recovery(self, approval_id, audit_events, member, audit):
        """Close an approval that never reached a commit. Checks the change was not applied, records the
        decision, and never replays it: to apply the change the member approves it again (a new approval)."""
        record = _require_audit(audit)
        hit = next((u for u in self.unresolved_approvals(audit_events) if u["approval_id"] == approval_id), None)
        if not hit:
            raise KeyError("no unresolved approval with that id")
        tid = hit["transaction_id"]
        if any(m.get("tx") == tid for m in self.data["memory"]):
            raise memtx.TransactionError("recovery_state_inconsistent",
                                         "memory is bound to a transaction that is not committed; inspect before resolving")
        ev = record("memory.recovery", {"approval_id": approval_id, "transaction_id": tid, "outcome": "not_applied",
                                        "reapproval_required": True, "resolved_by": member}, tid)
        self.data["memory_recoveries"].append({"approvalId": approval_id, "transactionId": tid, "outcome": "not_applied",
                                               "resolvedBy": member, "resolvedAt": memtx.iso(time.time()),
                                               "auditEventId": ev["id"]})
        self.save()

    def transactions_view(self, audit_events=None):
        """Contract records for the member: transactions (without memory text), approvals, verifications."""
        with self.lock:
            txs = self.data["memory_tx"]
            return {"policy_version": memtx.POLICY_VERSION, "contract": "VXP-INT-001",
                    "transactions": [memtx.public(t) for t in reversed(txs)],
                    "approvals": json.loads(json.dumps(self.data["memory_approvals"])),
                    "verifications": json.loads(json.dumps(self.data["memory_verifications"][-100:])),
                    "recoveries": json.loads(json.dumps(self.data["memory_recoveries"])),
                    "unresolved_approvals": self.unresolved_approvals(audit_events),
                    "integrity": self.memory_integrity(audit_events)}

    def memory_integrity(self, audit_events=None):
        """Measured, not assumed: transaction hashes recomputed, every memory item traced to a committed
        transaction, and readback failures counted. Items saved before transactions existed are reported."""
        with self.lock:
            txs = self.data["memory_tx"]
            h = memtx.integrity(txs)
            by_id = {t["id"]: t for t in txs}
            untracked = [m["id"] for m in self.data["memory"] if not m.get("tx")]
            unbound = [m["id"] for m in self.data["memory"]
                       if m.get("tx") and (by_id.get(m["tx"]) or {}).get("state") != "committed"]
            changed = []   # stored text no longer matches what its transaction committed (edited outside the app)
            for m in self.data["memory"]:
                c = (by_id.get(m.get("tx")) or {}).get("content")
                if isinstance(c, dict) and "text" in c and memtx.content_sha256(dict(c, text=m.get("text"))) != by_id[m["tx"]]["contentSha256"]:
                    changed.append(m["id"])
            unaudited = []   # memory whose approved hash is not the one the audit log recorded
            if audit_events is not None:
                audited = self._approval_hashes(audit_events)
                unaudited = [m["id"] for m in self.data["memory"] if m.get("tx") in by_id
                             and by_id[m["tx"]]["contentSha256"] not in audited.get(m["tx"], set())]
            recovery = [t["id"] for t in txs if t["state"] in ("recovery_required", "recovery_verified")]
            orphans = [u["approval_id"] for u in self.unresolved_approvals(audit_events)] if audit_events is not None else []
            return {"ok": (h["ok"] and not unbound and not changed and not unaudited and not recovery and not orphans
                           and not self.load_error),
                    "memory_not_in_audit": unaudited,
                    "transactions": h["checked"], "redacted": h["redacted"], "hash_mismatch": h["mismatched"],
                    "memory_without_commit": unbound, "memory_content_mismatch": changed, "recovery_required": recovery,
                    "unresolved_approvals": orphans, "legacy_untracked": untracked, "load_error": self.load_error,
                    "withheld_from_models": self.withheld_memory()}

    # -- benchmarks: criteria are frozen at creation; records are append-only
    def benchmarks(self):
        with self.lock:
            return [dict(b, stats=bench_stats(b), records=b["records"][-50:]) for b in self.data["benchmarks"]]

    def bench_action(self, act):
        kind = act.get("action")
        with self.lock:
            bs = self.data["benchmarks"]
            if kind == "create":
                name = str(act.get("name") or "").strip()
                criteria = [str(c).strip() for c in as_list(act.get("criteria")) if str(c).strip()]
                if not name or not criteria:
                    raise ValueError("a benchmark needs a name and at least one criterion")
                n = int(act.get("baseline_n") or 10)
                if not 3 <= n <= 100:
                    raise ValueError("baseline size must be between 3 and 100")
                frozen = json.dumps({"name": name, "criteria": criteria, "baseline_n": n}, sort_keys=True)
                bs.append({"id": "b_" + secrets.token_hex(4), "name": name, "criteria": criteria,
                           "baseline_n": n, "rules_hash": hashlib.sha256(frozen.encode()).hexdigest()[:16],
                           "created": time.time(), "records": []})
            elif kind in ("record", "resolve"):
                b = next((x for x in bs if x["id"] == act.get("id")), None)
                if not b:
                    raise KeyError("no such benchmark")
                if kind == "record":
                    conf = float(act.get("confidence"))
                    if not 0 <= conf <= 1:
                        raise ValueError("confidence must be between 0 and 1")
                    item = str(act.get("item") or "").strip()
                    if not item:
                        raise ValueError("record needs an item")
                    outcome = act.get("outcome")
                    b["records"].append({"id": "r_" + secrets.token_hex(4), "item": item[:300],
                                         "prediction": str(act.get("prediction") or "")[:300],
                                         "confidence": conf,
                                         "outcome": None if outcome is None else bool(outcome),
                                         "at": time.time(),
                                         "resolved_at": None if outcome is None else time.time()})
                else:
                    r = next((x for x in b["records"] if x["id"] == act.get("record")), None)
                    if not r:
                        raise KeyError("no such record")
                    if r["outcome"] is not None:
                        raise ValueError("outcome already recorded; outcomes can't be changed")
                    r["outcome"], r["resolved_at"] = bool(act.get("outcome")), time.time()
            elif kind == "delete":
                b = next((x for x in bs if x["id"] == act.get("id")), None)
                if not b:
                    raise KeyError("no such benchmark")
                bs.remove(b)
            elif kind == "edit":
                raise ValueError("benchmark rules are frozen; create a new benchmark to change them")
            else:
                raise ValueError("action must be create, record, resolve or delete")
            self.save()
        return self.benchmarks()

    def export(self):
        with self.lock:
            return {"exported_at": time.time(), "memory": self.data["memory"],
                    "pending_proposals": self.data["proposals"], "benchmarks": self.data["benchmarks"],
                    "memory_transactions": self.data["memory_tx"], "memory_approvals": self.data["memory_approvals"],
                    "memory_verifications": self.data["memory_verifications"]}


def _metrics(rs):
    if not rs:
        return None
    n = len(rs)
    brier = sum((r["confidence"] - r["outcome"]) ** 2 for r in rs) / n
    acc = sum((r["confidence"] >= 0.5) == r["outcome"] for r in rs) / n
    mean_conf = sum(r["confidence"] for r in rs) / n
    freq = sum(r["outcome"] for r in rs) / n
    return {"n": n, "brier": round(brier, 4), "accuracy": round(acc, 4),
            "mean_confidence": round(mean_conf, 4), "hit_rate": round(freq, 4),
            "overconfidence": round(mean_conf - freq, 4)}


def bench_stats(b):
    """Baseline = the first baseline_n resolved records, fixed once reached. Current = the latest
    baseline_n resolved records after the baseline. Lower Brier is better."""
    done = sorted((r for r in b["records"] if r["outcome"] is not None), key=lambda r: r["resolved_at"] or r["at"])
    n = b["baseline_n"]
    base = done[:n]
    after = done[n:]
    cur = after[-n:]
    bins = []
    for lo in (0, 0.2, 0.4, 0.6, 0.8):
        hi = lo + 0.2
        inb = [r for r in done if lo <= r["confidence"] < hi or (hi >= 1 and r["confidence"] == 1)]
        if inb:
            bins.append({"range": f"{lo:.1f}–{hi:.1f}", "n": len(inb),
                         "mean_confidence": round(sum(r["confidence"] for r in inb) / len(inb), 3),
                         "hit_rate": round(sum(r["outcome"] for r in inb) / len(inb), 3)})
    out = {"resolved": len(done), "open": len(b["records"]) - len(done),
           "baseline_complete": len(base) == n, "baseline": _metrics(base) if len(base) == n else None,
           "baseline_progress": f"{len(base)}/{n}", "current": _metrics(cur) if len(cur) >= max(3, n // 2) else None,
           "calibration": bins, "change": None}
    if out["baseline"] and out["current"]:
        d = round(out["baseline"]["brier"] - out["current"]["brier"], 4)
        out["change"] = {"brier_improvement": d,
                         "verdict": "improved" if d > 0.01 else "regressed" if d < -0.01 else "no clear change"}
    return out


# ---------------------------------------------------------------- engine


# ---------------------------------------------------------------- orchestration client
class Orchestrator:
    """Runs a reasoning request on the orchestration service and streams its events."""

    def __init__(self, url, token):
        self.url = (url or "").rstrip("/")
        self.token = token or ""

    @property
    def configured(self):
        return bool(self.url and self.token)

    def health(self):
        if not self.url:
            return {"ok": False, "error": "ORCH_URL is not set"}
        try:
            with urllib.request.urlopen(self.url + "/healthz", timeout=5) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                return dict(json.loads(e.read() or b"{}"), ok=False)
            except Exception:
                return {"ok": False, "error": f"HTTP {e.code}"}
        except Exception as e:
            return {"ok": False, "error": f"unreachable: {e}"}

    def run(self, request, on_event, timeout):
        """POST the request, call on_event for each NDJSON event, return the final result."""
        if not self.configured:
            raise OrchestrationError("Reasoning isn't connected: set ORCH_URL and ORCH_TOKEN for the Console "
                                     "(the civ-intelligence-layer orchestration service).")
        req = urllib.request.Request(self.url + "/v1/vireax/run", data=json.dumps(request).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "Accept": "application/x-ndjson",
                                              "Authorization": "Bearer " + self.token})
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            detail = e.read()[:400].decode("utf-8", "replace")
            try:
                detail = json.loads(detail).get("error", {}).get("message") or detail
            except Exception:
                pass
            raise OrchestrationError(f"Orchestration returned HTTP {e.code}: {detail}")
        except Exception as e:
            raise OrchestrationError(f"Couldn't reach orchestration at {self.url}: {e}")
        result = None
        with resp:
            for line in resp:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "done":
                    result = ev.get("result")
                on_event(ev)
        if not isinstance(result, dict):
            raise OrchestrationError("Orchestration ended without a result.")
        return result


MEMORY_CHAR_CAP = 8000


def memory_block(memory):
    """System text that gives a plain chat the user's approved memory. Empty when there is none."""
    lines, used = [], 0
    for m in reversed(as_list(memory)):   # newest first, so the cap drops the oldest
        t = " ".join(str(m.get("text") or "").split())
        if not t or used + len(t) > MEMORY_CHAR_CAP:
            continue
        lines.append("- " + t)
        used += len(t)
    if not lines:
        return ""
    lines.reverse()
    return ("Persistent memory. The user approved each item below in VIREÁX Console; it is kept across "
            "sessions and sent with every chat. Use it when it is relevant, and don't mention it otherwise. "
            "If asked whether you have memory: yes, these approved items, which the user can view, edit and "
            "delete under Settings → Reasoner. Nothing else from earlier sessions is kept, and new memory is "
            "saved only when the user approves it (for example by typing /remember followed by the text). "
            "Never claim you saved or changed a memory yourself.\n" + "\n".join(lines))


def with_memory(req, memory):
    """Copy of an OpenAI-style chat request with approved memory added to its system message."""
    block = memory_block(memory)
    msgs = [dict(m) for m in as_list(req.get("messages")) if isinstance(m, dict)]
    if not block:
        return req, 0
    out = dict(req)
    if msgs and msgs[0].get("role") == "system" and isinstance(msgs[0].get("content"), str):
        msgs[0]["content"] = msgs[0]["content"].rstrip() + "\n\n" + block
    else:
        msgs.insert(0, {"role": "system", "content": block})
    out["messages"] = msgs
    return out, block.count("\n- ")


def build_request(messages, settings, memory, actor_id):
    """Console chat → c1.orchestration.vireax.v1 request. Returns (request, notes)."""
    convo = [{"role": m["role"], "content": str(m.get("content") or "")}
             for m in messages if m.get("role") in ("user", "assistant") and m.get("content")]
    instructions = "\n\n".join(str(m.get("content") or "") for m in messages if m.get("role") == "system").strip()
    data_class = settings.get("data_class", "internal")
    notes = []
    # Approved memory is the user's personal data. It is only sent when the run is declared personal
    # or restricted, so the router's data-class policy decides which models may see it.
    mem = []
    if memory:
        if DATA_CLASSES.index(data_class) >= DATA_CLASSES.index("personal"):
            mem = [{"ref": "console-memory:" + m["ref"], "text": m["text"], "data_classification": "personal"} for m in memory]
        else:
            notes.append(f"{len(memory)} approved memory item(s) not sent: memory is personal data and this run is "
                         f"declared {data_class}. Set the data class to personal under Settings → Reasoner to include it; "
                         "the router then only uses models its policy allows for personal data.")
    hints = {}
    for stage in STAGES:
        model = (settings.get("roles") or {}).get(stage) or settings.get("model") or ""
        if model:
            hints[stage] = model
    request = {
        "schema_version": ORCH_SCHEMA,
        "run_id": "console_" + secrets.token_hex(8),
        "actor_id": actor_id,
        "data_classification": data_class,
        "conversation": convo,
        "budget": {"max_cost_usd": float(settings.get("run_budget_usd", 0.5)),
                   "max_duration_ms": int(settings.get("run_timeout_s", 180)) * 1000},
        "options": {"always_full": bool(settings.get("always_full")), **({"role_models": hints} if hints else {})},
    }
    if mem:
        request["approved_memory"] = mem
    if instructions:
        request["user_instructions"] = instructions
    return request, notes


def _call(c):
    """Orchestration call record → the trace's call line."""
    if not isinstance(c, dict):
        return None
    inp, out = c.get("input_tokens"), c.get("output_tokens")
    known = isinstance(inp, int) and isinstance(out, int)
    return {"model": c.get("model_id") or "–", "input": inp if known else 0, "output": out if known else 0,
            "estimated": not known, "cost": c.get("charged_usd") or 0, "receipt": c.get("receipt_ref"),
            "outcome": c.get("outcome"), "role": c.get("stage")}


def stage_event(ev):
    """Orchestration stage event → the phone app's vx_event shape."""
    stage = ev.get("stage")
    out = {"stage": stage, "name": NAMES.get(stage, stage), "status": ev.get("status")}
    if ev.get("call"):
        out["call"] = _call(ev["call"])
    if "data" in ev:
        out["data"] = ev["data"]
    if "valid" in ev:
        out["parsed"] = bool(ev["valid"])
    if ev.get("error"):
        out["error"] = ev["error"]
    return out


def verify_event(result):
    v = result.get("verification") or {}
    return {"stage": "verify", "name": "Verification", "status": "done",
            "data": {"calculations": as_list(v.get("calculations")), "unchecked_claims": as_list(v.get("not_verified")),
                     "module_checks": module_checks(result), "level": v.get("level")}}


def module_checks(result):
    """Module checks run by the intelligence layer's gateway, trimmed for the phone."""
    out = []
    for m in as_list((result.get("verification") or {}).get("module_checks")):
        if not isinstance(m, dict):
            continue
        prov = m.get("module_provenance") or {}
        out.append({"tool": m.get("tool"), "purpose": m.get("purpose"), "claimed": m.get("claimed"),
                    "status": m.get("status"), "module_id": m.get("module_id"), "call_ref": m.get("call_ref"),
                    "module_version": prov.get("version"), "module_commit": (prov.get("commit") or "")[:12] or None,
                    "result": m.get("result"), "error": m.get("error")})
    return out


def trace_from(result, proposals, notes):
    """Final orchestration result → the trace the phone app stores with the reply."""
    calls = [x for x in (_call(c) for c in as_list(result.get("calls"))) if x]
    sep = result.get("separation")
    extra = " ".join(notes)
    return {
        "simple": bool(result.get("simple")),
        "task": result.get("task") or {},
        "ledger": [{"id": l.get("id"), "text": l.get("text"), "severity": l.get("severity"), "kind": l.get("kind"),
                    "status": l.get("status"), "reason": l.get("reason"), "test": l.get("test")}
                   for l in as_list(result.get("objection_ledger")) if isinstance(l, dict)],
        "verification": as_list((result.get("verification") or {}).get("calculations")),
        "module_checks": module_checks(result),
        "proposals": proposals,
        "calls": calls,
        "cost": round(float((result.get("cost_usd") or {}).get("charged") or 0), 6),
        "separation": " ".join(x for x in (sep, "Routed through the MKONE router; receipts: "
                                           + ", ".join(c["receipt"] for c in calls if c.get("receipt")) + ".", extra) if x),
        "run_id": result.get("run_id"),
        "verification_level": (result.get("verification") or {}).get("level"),
    }
