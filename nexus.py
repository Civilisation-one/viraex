"""VIREÁX Nexus — tamper-evident audit for the Console (standard library only).

Implements the VXP-INT-001 AuditEvent contract from civ-intelligence-layer
(contracts/schemas/audit-event.schema.json, contracts/src/audit.ts) so events written here hash
identically to the TypeScript AuditLedger and can be verified by either side.

What it guarantees
- Every event is SHA-256 chained to the previous one over canonical JSON (sorted keys, JS number
  formatting), appended with fsync, and followed by an atomically replaced checkpoint (sequence + head hash).
- On start the whole log is re-verified against the checkpoint. A broken chain, edited event, missing
  checkpoint, partial final line or truncated tail puts the log in a failed state and every later append
  is refused: the Console then refuses the actions that need audit (fail closed).
- Payloads carry hashes, counts, ids and receipts — never chat text, memory text or keys.

What it does not guarantee
- A checkpoint stored next to the log can be rewritten together with it. Put AUDIT_CHECKPOINT on
  independently protected storage (another disk, a synced folder) to make truncation detectable.
- Single process only. Two Consoles writing one log is unsupported.
"""
import hashlib
import json
import math
import os
import threading
import time
from decimal import Decimal
from pathlib import Path

CONTRACT = "VXP-INT-001"
SCHEMA_VERSION = "1.0"
SERVICE_ID = "vireax-console"
GENESIS_HASH = "0" * 64

# Integration status vocabulary (Nexus acceptance gates). UNAVAILABLE and SKIPPED are never PASS.
PASS, FAIL, SKIPPED, UNAVAILABLE, ERROR = "PASS", "FAIL", "SKIPPED", "UNAVAILABLE", "ERROR"


class AuditError(Exception):
    """The audit log can't take the event. The caller must refuse the action it was for."""

    def __init__(self, code, message=""):
        super().__init__(message or code)
        self.code = code


# ---------------------------------------------------------------- canonical JSON (matches audit.ts)
def _js_number(x):
    """Format a number exactly as JavaScript's JSON.stringify does."""
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, int):
        return str(x)
    if not math.isfinite(x):
        raise AuditError("audit_non_json_value", "NaN and Infinity are not JSON")
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    t = Decimal(repr(abs(x))).normalize().as_tuple()   # repr gives the shortest round-trip digits, as JS does
    digits = "".join(map(str, t.digits))
    k, n = len(digits), len(digits) + t.exponent       # ECMAScript Number::toString, k digits, point after n
    if k <= n <= 21:
        s = digits + "0" * (n - k)
    elif 0 < n <= 21:
        s = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        s = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        s = (digits if k == 1 else digits[0] + "." + digits[1:]) + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + s


def canonical_json(value):
    if value is None or isinstance(value, (bool, str)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (int, float)):
        return _js_number(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(canonical_json(v) for v in value) + "]"
    if isinstance(value, dict):
        for k in value:
            if not isinstance(k, str):
                raise AuditError("audit_non_json_value", "object keys must be strings")
        # JS sorts keys by UTF-16 code units; sort the same way so non-BMP keys order identically.
        keys = sorted(value, key=lambda s: s.encode("utf-16-be"))
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical_json(value[k]) for k in keys) + "}"
    raise AuditError("audit_non_json_value", f"{type(value).__name__} is not JSON")


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def content_hash(text):
    """Hash of user content (a question, an answer, a memory item) so the audit can prove what was
    involved without storing it."""
    return sha256(str(text or ""))


def utc_now():
    t = time.time()
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t % 1 * 1000):03d}Z"


def event_hash(event):
    base = {k: v for k, v in event.items() if k != "hash"}
    return sha256(canonical_json(base))


def verify_events(events, expected_head=None):
    """Same checks, same reason codes as AuditLedger.verify in audit.ts."""
    previous = GENESIS_HASH
    for i, e in enumerate(events):
        if not isinstance(e, dict) or e.get("sequence") != i + 1:
            return {"valid": False, "reasonCode": "audit_sequence_invalid"}
        if e.get("previousHash") != previous:
            return {"valid": False, "reasonCode": "audit_chain_broken"}
        if e.get("schemaVersion") != SCHEMA_VERSION:
            return {"valid": False, "reasonCode": "audit_schema_version_unknown"}
        if event_hash(e) != e.get("hash"):
            return {"valid": False, "reasonCode": "audit_hash_mismatch"}
        previous = e["hash"]
    head = {"sequence": len(events), "hash": previous}
    if expected_head and (head["sequence"] != expected_head.get("sequence") or head["hash"] != expected_head.get("hash")):
        return {"valid": False, "reasonCode": "audit_head_mismatch", "head": head}
    return {"valid": True, "head": head}


# ---------------------------------------------------------------- durable log
class AuditLog:
    def __init__(self, log_path, checkpoint_path=None, service_id=SERVICE_ID, clock=utc_now):
        self.log_path = Path(log_path)
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path else self.log_path.with_suffix(".head.json")
        self.service_id = service_id
        self.clock = clock
        self.lock = threading.Lock()
        self.events = []
        self.failure = None          # reason code once the log is untrustworthy; appends then refuse
        self.write_error = None      # last append that failed (disk full, permissions …)
        self._seen_runs = set()
        self._load()

    # -- loading and verification
    def _read_checkpoint(self):
        try:
            v = json.loads(self.checkpoint_path.read_text("utf-8"))
        except FileNotFoundError:
            return None
        except ValueError:
            raise AuditError("audit_checkpoint_invalid")
        if not (isinstance(v, dict) and isinstance(v.get("sequence"), int) and v["sequence"] >= 0
                and isinstance(v.get("hash"), str) and len(v["hash"]) == 64):
            raise AuditError("audit_checkpoint_invalid")
        return v

    def _read_events(self):
        try:
            raw = self.log_path.read_text("utf-8")
        except FileNotFoundError:
            return []
        if raw and not raw.endswith("\n"):
            raise AuditError("audit_partial_final_record")
        out = []
        for line in raw.split("\n"):
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                raise AuditError("audit_invalid_jsonl_record")
        return out

    def _load(self):
        try:
            events = self._read_events()
            checkpoint = self._read_checkpoint()
            if events and not checkpoint:
                raise AuditError("audit_checkpoint_missing")
            if not events and checkpoint and checkpoint["sequence"] > 0:
                raise AuditError("audit_head_mismatch", "the checkpoint names events the log no longer has")
            v = verify_events(events, checkpoint)
            if not v["valid"]:
                raise AuditError(v["reasonCode"])
            self.events = events
            self._seen_runs = {e.get("transactionId") for e in events
                               if e.get("eventType") == "nexus.run.requested" and e.get("transactionId")}
        except AuditError as e:
            self.failure = e.code
        except OSError as e:
            self.failure = "audit_unreadable"
            self.write_error = str(e)

    def verify(self):
        """Re-read the files from disk and verify them; the in-memory chain is not trusted for this."""
        with self.lock:
            try:
                events = self._read_events()
                checkpoint = self._read_checkpoint()
                if events and not checkpoint:
                    return {"valid": False, "reasonCode": "audit_checkpoint_missing"}
                v = verify_events(events, checkpoint)
                if v["valid"] and self.events and v["head"]["hash"] != self.events[-1]["hash"]:
                    return {"valid": False, "reasonCode": "audit_head_mismatch", "head": v["head"]}
                return v
            except AuditError as e:
                return {"valid": False, "reasonCode": e.code}
            except OSError:
                return {"valid": False, "reasonCode": "audit_unreadable"}

    # -- writing
    def head(self):
        with self.lock:
            return {"sequence": len(self.events), "hash": self.events[-1]["hash"] if self.events else GENESIS_HASH}

    def append(self, event_type, payload, actor_id=None, transaction_id=None):
        """Write one event durably and return it. Raises AuditError if it can't; the caller must not
        go ahead with the action the event is for."""
        if not isinstance(payload, dict):
            raise AuditError("audit_payload_invalid")
        with self.lock:
            if self.failure:
                raise AuditError(self.failure, "the audit log failed verification; actions that need audit are refused")
            seq = len(self.events) + 1
            event = {"id": f"{self.service_id}:{seq}", "schemaVersion": SCHEMA_VERSION, "createdAt": self.clock(),
                     "sequence": seq, "serviceId": self.service_id, "eventType": str(event_type), "payload": payload,
                     "previousHash": self.events[-1]["hash"] if self.events else GENESIS_HASH}
            if actor_id:
                event["actorId"] = str(actor_id)
            if transaction_id:
                event["transactionId"] = str(transaction_id)
            event["hash"] = event_hash(event)       # raises for non-JSON payloads before anything is written
            line = canonical_json(event) + "\n"
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                fd = os.open(self.log_path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                try:
                    os.write(fd, line.encode("utf-8"))
                    os.fsync(fd)
                finally:
                    os.close(fd)
            except OSError as e:
                self.write_error = str(e)
                # A partial line may be on disk; the chain can't be trusted until someone looks.
                self.failure = "audit_write_failed"
                raise AuditError("audit_write_failed", str(e))
            try:
                self._write_checkpoint({"sequence": seq, "hash": event["hash"]})
            except OSError as e:
                self.write_error = str(e)
                self.failure = "audit_checkpoint_write_failed"
                raise AuditError("audit_checkpoint_write_failed", str(e))
            self.events.append(event)
            return dict(event)

    def _write_checkpoint(self, head):
        self.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.checkpoint_path.with_name(self.checkpoint_path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, (json.dumps(head) + "\n").encode())
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, self.checkpoint_path)

    # -- run correlation
    def claim_run(self, run_id):
        """Reserve a run id; False if it was already used (a retried or duplicated request)."""
        with self.lock:
            if run_id in self._seen_runs:
                return False
            self._seen_runs.add(run_id)
            return True

    def release_run(self, run_id):
        with self.lock:
            self._seen_runs.discard(run_id)

    def tail(self, limit=50, run_id=None):
        with self.lock:
            ev = [e for e in self.events if not run_id or e.get("transactionId") == run_id]
            return [dict(e) for e in ev[-max(1, min(int(limit), 500)):]]

    def status(self):
        with self.lock:
            colocated = self.checkpoint_path.parent.resolve() == self.log_path.parent.resolve()
            return {"status": FAIL if self.failure else PASS, "reason": self.failure, "write_error": self.write_error,
                    "events": len(self.events), "head": self.events[-1]["hash"] if self.events else GENESIS_HASH,
                    "contract": CONTRACT, "schema_version": SCHEMA_VERSION,
                    "checkpoint_colocated": colocated,
                    "note": ("The checkpoint is stored next to the log, so deleting the newest events together with "
                             "the checkpoint would not be detected. Set AUDIT_CHECKPOINT to separate storage.")
                    if colocated else None}


# ---------------------------------------------------------------- run summaries (no content, only proofs)
def run_summary(result):
    """What the audit keeps about a finished reasoning run: ids, receipts, counts and hashes."""
    result = result if isinstance(result, dict) else {}
    calls = []
    for c in result.get("calls") or []:
        if isinstance(c, dict):
            calls.append({k: c.get(k) for k in ("stage", "model_id", "receipt_ref", "outcome", "error_code",
                                                 "input_tokens", "output_tokens", "charged_usd") if k in c})
    rulings = {}
    for o in result.get("objection_ledger") or []:
        if isinstance(o, dict):
            r = str(o.get("status") or "unruled")
            rulings[r] = rulings.get(r, 0) + 1
    ver = result.get("verification") if isinstance(result.get("verification"), dict) else {}
    calcs = [c for c in ver.get("calculations") or [] if isinstance(c, dict)]
    checks = [c for c in ver.get("module_checks") or [] if isinstance(c, dict)]
    check_states = {}
    for c in checks:
        s = str(c.get("status") or "unknown")
        check_states[s] = check_states.get(s, 0) + 1
    models = sorted({c["model_id"] for c in calls if c.get("model_id")})
    return {
        "orchestration_run_id": result.get("run_id"),
        "outcome": result.get("outcome"),
        "authority": result.get("authority"),
        "execution_performed": bool(result.get("execution_performed")),
        "answer_sha256": content_hash(result["answer"]) if result.get("answer") else None,
        "calls": calls,
        "models": models,
        "independence": "single_model" if len(models) == 1 else "multi_model" if models else "no_calls",
        "objections": rulings,
        "verification_level": ver.get("level"),
        "calculations": {"total": len(calcs), "mismatched": sum(1 for c in calcs if c.get("status") == "mismatch")},
        "module_checks": check_states,
        "not_verified": len(ver.get("not_verified") or []),
        "memory_proposals": len(result.get("memory_proposals") or []),
        "error": (result.get("error") or {}).get("code") if isinstance(result.get("error"), dict) else None,
        "cost_usd": (result.get("cost_usd") or {}).get("charged") if isinstance(result.get("cost_usd"), dict) else None,
    }


# ---------------------------------------------------------------- integration status
def component(status, detail=None, **extra):
    return dict({"status": status, "detail": detail}, **extra)


def integration_status(audit, orchestrator, router, research_store, reason_settings, memory_integrity=None):
    """Live state of each Nexus connection, measured now. Nothing here is inferred from configuration alone."""
    comps = {"audit": audit.status()}
    v = audit.verify()
    if not v["valid"]:
        comps["audit"]["status"] = FAIL
        comps["audit"]["reason"] = v.get("reasonCode")

    if not orchestrator.url:
        comps["orchestration"] = component(UNAVAILABLE, "ORCH_URL is not set")
    elif not orchestrator.token:
        comps["orchestration"] = component(UNAVAILABLE, "ORCH_TOKEN is not set")
    else:
        h = orchestrator.health()
        comps["orchestration"] = component(PASS if h.get("ok") else UNAVAILABLE,
                                           None if h.get("ok") else h.get("error") or "health check failed",
                                           health={k: h.get(k) for k in ("ok", "router", "modules") if k in h})
    try:
        rh = router.health()
        ready = rh.get("models_ready")
        if not rh.get("ok"):
            comps["router"] = component(UNAVAILABLE, rh.get("error") or "health check failed")
        elif ready == 0:
            # Up, but every call would be refused: that is not a working connection.
            comps["router"] = component(UNAVAILABLE, "router is up but has no models ready (no provider keys or local model)",
                                        models_ready=0)
        else:
            comps["router"] = component(PASS, None, models_ready=ready,
                                        policy_version=rh.get("policy_version"))
    except Exception as e:
        comps["router"] = component(ERROR, f"{type(e).__name__}: {e}")
    try:
        n = len(research_store.summary())
        comps["research"] = component(PASS, f"{n} task(s)")
    except Exception as e:
        comps["research"] = component(ERROR, f"{type(e).__name__}: {e}")
    dc = (reason_settings or {}).get("data_class", "internal")
    comps["memory_policy"] = component(PASS, "approved memory is sent only for personal or restricted runs; "
                                             f"current run data class is {dc}", data_class=dc)
    if memory_integrity is not None:
        try:
            mi = memory_integrity()
            legacy = len(mi.get("legacy_untracked") or [])
            detail = (f"{mi['transactions']} transaction(s) re-hashed; every stored memory traces to a committed, "
                      "approved transaction" if mi["ok"] else
                      "integrity check failed: see hash_mismatch, memory_without_commit and recovery_required")
            if legacy:
                detail += (f"; {legacy} item(s) saved before transactions existed are untracked and withheld from "
                           "models until you re-save them")
            comps["memory_transactions"] = component(PASS if mi["ok"] else FAIL, detail, **mi)
        except Exception as e:
            comps["memory_transactions"] = component(ERROR, f"{type(e).__name__}: {e}")
    # Components named in the Nexus architecture with no verified interface yet. Stated, not assumed.
    for name, why in (("verification_registry", "Civilisation-one/verification is not wired to the Console yet"),
                      ("mirrorme", "the canonical MirrorME repository and its memory API are not decided"),
                      ("source_verification", "web/source verification is not implemented in the intelligence layer")):
        comps[name] = component(SKIPPED, why)
    ready = all(comps[k]["status"] == PASS for k in ("audit", "orchestration", "router"))
    return {"contract": CONTRACT, "service": SERVICE_ID, "vertical_slice": PASS if ready else FAIL,
            "components": comps, "checked_at": utc_now()}
