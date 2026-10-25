"""VIREÁX 0/13 Super Observer (VSO-001, spec v0.1.0).

One global, logical observer whose authority is limited to verification and
explicitly permitted coordination. It can evaluate evidence, preserve
conflicts, route reports and propose state changes. It cannot promote a claim
without a recorded verification basis, bypass a policy, or change another
component's state on its own.

Standard library only. Nothing here talks to the network or other components:
verifiers and executors are passed in, so every decision is replayable from
its inputs and the versioned policy.
"""

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime

EVIDENCE_LABELS = ("ESTABLISHED", "SUPPORTED", "HYPOTHESIS", "SPECULATION", "UNKNOWN", "REFUTED")
PROVENANCE_KINDS = ("OBSERVATION", "DERIVATION", "INFERENCE", "SIMULATION", "PREFERENCE", "GOAL")
COORDINATION_ACTIONS = ("REQUEST_VERIFICATION", "REQUEST_RECONCILIATION", "ROUTE_REPORT", "PROPOSE_STATE_CHANGE")
OUTCOMES = ("PASS", "FAIL", "INCONCLUSIVE")

# Labels that assert support, and the provenance that can ground them. A model's
# inference alone is not verification, so INFERENCE/PREFERENCE/GOAL never count.
SUPPORTING = {"ESTABLISHED", "SUPPORTED"}
GROUNDING_PROVENANCE = {"OBSERVATION", "DERIVATION", "SIMULATION"}

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$")
GENESIS = "0" * 64


class ObserverError(ValueError):
    """Raised when input is rejected. The affected operation stops."""


# ---------------------------------------------------------------- encoding

def canonical(obj):
    """Canonical encoding for hashes: JSON, sorted keys, no spaces, UTF-8, no NaN."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def _check_id(value, what):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise ObserverError(f"{what} must be 1-128 characters of letters, digits, . _ : - (got {value!r})")
    return value


def _check_ts(value, what="timestamp"):
    if not isinstance(value, str) or not TS_RE.match(value):
        raise ObserverError(f"{what} must be ISO 8601 with a time zone (got {value!r})")
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ObserverError(f"{what} is not a real date and time (got {value!r})")
    return value


def _check_text(value, what, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ObserverError(f"{what} must be a non-empty string")
    return value


def _check_ids(values, what):
    if not isinstance(values, (list, tuple)):
        raise ObserverError(f"{what} must be a list of ids")
    return tuple(_check_id(v, what) for v in values)


# ---------------------------------------------------------------- evidence

@dataclass(frozen=True)
class EvidenceRecord:
    id: str
    claim: str
    label: str
    provenance: str
    source_ids: tuple
    scope: str
    created_at: str
    content_hash: str
    method: str = None

    def body(self):
        """The hashed content: everything except the hash itself."""
        return {"id": self.id, "claim": self.claim, "label": self.label, "provenance": self.provenance,
                "sourceIds": list(self.source_ids), "method": self.method, "scope": self.scope,
                "createdAt": self.created_at}

    def to_dict(self):
        return dict(self.body(), contentHash=self.content_hash)

    @classmethod
    def create(cls, id, claim, label, provenance, source_ids, scope, created_at, method=None):
        rec = cls(id=id, claim=claim, label=label, provenance=provenance, source_ids=tuple(source_ids),
                  scope=scope, created_at=created_at, content_hash="", method=method)
        return cls.from_dict(dict(rec.body(), contentHash=sha256(rec.body())))

    @classmethod
    def from_dict(cls, d):
        """Runtime validation. Anything malformed is rejected, never repaired."""
        if not isinstance(d, dict):
            raise ObserverError("evidence record must be an object")
        allowed = {"id", "claim", "label", "provenance", "sourceIds", "method", "scope", "createdAt", "contentHash"}
        extra = set(d) - allowed
        if extra:
            raise ObserverError(f"unknown evidence fields: {sorted(extra)}")
        if d.get("label") not in EVIDENCE_LABELS:
            raise ObserverError(f"invalid evidence label {d.get('label')!r}")
        if d.get("provenance") not in PROVENANCE_KINDS:
            raise ObserverError(f"missing or invalid provenance {d.get('provenance')!r}")
        method = d.get("method")
        if method is not None:
            _check_text(method, "method")
        rec = cls(id=_check_id(d.get("id"), "id"), claim=_check_text(d.get("claim"), "claim"),
                  label=d["label"], provenance=d["provenance"],
                  source_ids=_check_ids(d.get("sourceIds", []), "sourceIds"),
                  scope=_check_text(d.get("scope"), "scope"),
                  created_at=_check_ts(d.get("createdAt"), "createdAt"),
                  content_hash=d.get("contentHash") or "", method=method)
        if rec.content_hash != sha256(rec.body()):
            raise ObserverError(f"content hash does not match record {rec.id}")
        return rec


@dataclass(frozen=True)
class VerificationResult:
    request_id: str
    outcome: str
    checks: tuple
    evidence_ids: tuple
    limitations: tuple
    method: str = None

    def to_dict(self):
        return {"requestId": self.request_id, "outcome": self.outcome, "checks": list(self.checks),
                "evidenceIds": list(self.evidence_ids), "limitations": list(self.limitations),
                "method": self.method}


@dataclass(frozen=True)
class CoordinationRequest:
    id: str
    action: str
    requested_by: str
    target: str
    evidence_ids: tuple
    policy_id: str
    reason: str

    @classmethod
    def from_dict(cls, d):
        if not isinstance(d, dict):
            raise ObserverError("coordination request must be an object")
        if d.get("action") not in COORDINATION_ACTIONS:
            raise ObserverError(f"invalid coordination action {d.get('action')!r}")
        return cls(id=_check_id(d.get("id"), "id"), action=d["action"],
                   requested_by=_check_id(d.get("requestedBy"), "requestedBy"),
                   target=_check_id(d.get("target"), "target"),
                   evidence_ids=_check_ids(d.get("evidenceIds", []), "evidenceIds"),
                   policy_id=_check_id(d.get("policyId"), "policyId"),
                   reason=_check_text(d.get("reason"), "reason"))

    def to_dict(self):
        return {"id": self.id, "action": self.action, "requestedBy": self.requested_by, "target": self.target,
                "evidenceIds": list(self.evidence_ids), "policyId": self.policy_id, "reason": self.reason}


# ---------------------------------------------------------------- pixels

class PixelRegistry:
    """512 reality-pixels on an 8x8x8 grid, i = 64x + 8y + z.

    An implementation convention, not a claim about physical space. A pixel id
    does not imply that an observer exists there. Neighbour topology has no
    default: callers must name one before anything routes between pixels.
    """

    SIZE = 8
    COUNT = SIZE ** 3
    OBSERVERS_PER_PIXEL = 12  # model assumption, pending their exact assignment
    TOPOLOGIES = {"face": 1, "edge": 2, "corner": 3}  # max coordinates that may differ

    @staticmethod
    def _int(v, what):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ObserverError(f"{what} must be an integer (got {v!r})")
        return v

    @classmethod
    def encode(cls, x, y, z):
        for name, v in (("x", x), ("y", y), ("z", z)):
            cls._int(v, name)
            if not 0 <= v < cls.SIZE:
                raise ObserverError(f"{name}={v} is outside 0..{cls.SIZE - 1}")
        return 64 * x + 8 * y + z

    @classmethod
    def decode(cls, i):
        cls._int(i, "index")
        if not 0 <= i < cls.COUNT:
            raise ObserverError(f"index {i} is outside 0..{cls.COUNT - 1}")
        return i // 64, (i // 8) % 8, i % 8

    @classmethod
    def indices(cls):
        return range(cls.COUNT)

    @classmethod
    def neighbours(cls, i, topology):
        """Neighbours of pixel i. topology: 'face' (6), 'edge' (18) or 'corner' (26) adjacency, no wrap."""
        if topology not in cls.TOPOLOGIES:
            raise ObserverError(f"neighbour topology must be one of {sorted(cls.TOPOLOGIES)} (got {topology!r})")
        limit = cls.TOPOLOGIES[topology]
        x, y, z = cls.decode(i)
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    changed = (dx != 0) + (dy != 0) + (dz != 0)
                    if changed == 0 or changed > limit:
                        continue
                    nx, ny, nz = x + dx, y + dy, z + dz
                    if all(0 <= c < cls.SIZE for c in (nx, ny, nz)):
                        out.append(cls.encode(nx, ny, nz))
        return sorted(out)


# ---------------------------------------------------------------- policy

@dataclass(frozen=True)
class Rule:
    requester: str          # component id, or "*"
    action: str
    target: str             # component id, or "*"
    requires_approval: str = None   # approval kind that must be present at execution time


@dataclass(frozen=True)
class Policy:
    """Versioned allow-list. Anything not listed is refused."""
    id: str
    version: str
    rules: tuple = ()
    # Targets that always need a named approval, whatever the rules say.
    protected: tuple = (("mirrorme.memory", "user-memory-approval"),
                        ("civilisationone.publish", "publication-authorisation"))

    def decide(self, req, approvals=frozenset()):
        """Return (allowed, reason). Called at execution time, not at request creation."""
        if req.policy_id != self.id:
            return False, f"request names policy {req.policy_id}, active policy is {self.id}"
        for target, needed in self.protected:
            if req.target == target and needed not in approvals:
                return False, f"{target} needs {needed}"
        for r in self.rules:
            if (r.requester in ("*", req.requested_by) and r.action == req.action
                    and r.target in ("*", req.target)):
                if r.requires_approval and r.requires_approval not in approvals:
                    return False, f"rule needs {r.requires_approval}"
                return True, "allowed by rule"
        return False, "no rule allows this request"

    def fingerprint(self):
        return sha256({"id": self.id, "version": self.version,
                       "rules": [r.__dict__ for r in self.rules], "protected": [list(p) for p in self.protected]})


# ---------------------------------------------------------------- audit

class AuditLog:
    """Append-only, hash-chained audit log.

    Chaining detects edits, deletions and reordering. It does not stop someone
    with write access from rewriting the whole chain; anchor the head hash
    somewhere else (for example a signed receipt) if that matters.
    """

    def __init__(self, path=None):
        self.path = path
        self._records = []
        self._lock = threading.Lock()
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    self._records = [json.loads(line) for line in f if line.strip()]
            except FileNotFoundError:
                pass
            ok, why = self.verify(self._records)
            if not ok:
                raise ObserverError(f"audit log at {path} failed validation: {why}")

    @staticmethod
    def _hash(rec):
        return sha256({k: rec[k] for k in ("sequence", "eventId", "previousHash", "eventType", "timestamp", "data")})

    def append(self, event_id, event_type, timestamp, data):
        with self._lock:
            prev = self._records[-1]["eventHash"] if self._records else GENESIS
            rec = {"sequence": len(self._records), "eventId": event_id, "previousHash": prev,
                   "eventType": event_type, "timestamp": timestamp, "data": data}
            rec["eventHash"] = self._hash(rec)
            if self.path:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(canonical(rec).decode("utf-8") + "\n")
            self._records.append(rec)
            return dict(rec)

    def records(self):
        return [dict(r) for r in self._records]

    def head(self):
        return self._records[-1]["eventHash"] if self._records else GENESIS

    @classmethod
    def verify(cls, records):
        prev = GENESIS
        for n, rec in enumerate(records):
            if rec.get("sequence") != n:
                return False, f"record {n} has sequence {rec.get('sequence')}"
            if rec.get("previousHash") != prev:
                return False, f"record {n} does not follow record {n - 1}"
            try:
                if rec.get("eventHash") != cls._hash(rec):
                    return False, f"record {n} was modified"
            except (KeyError, TypeError, ValueError):
                return False, f"record {n} is malformed"
            prev = rec["eventHash"]
        return True, "ok"


# ---------------------------------------------------------------- observer

@dataclass
class Conflict:
    claim_key: str
    record_ids: list = field(default_factory=list)
    status: str = "OPEN"


def claim_key(claim, scope):
    """Claims are compared within a scope, ignoring case and spacing."""
    return sha256({"claim": " ".join(claim.lower().split()), "scope": " ".join(scope.lower().split())})


class SuperObserver:
    """The single global observer: receive, validate, verify, reconcile, coordinate, audit."""

    def __init__(self, policy, audit=None, clock=None, components=()):
        if not isinstance(policy, Policy):
            raise ObserverError("a versioned Policy is required")
        self.policy = policy
        self.audit = audit or AuditLog()
        self.clock = clock or (lambda: datetime.now().astimezone().isoformat(timespec="seconds"))
        self.components = set(components)
        self.records = {}
        self.by_claim = {}
        self.conflicts = {}
        self.verifiers = {}
        self._seq = 0
        self._lock = threading.RLock()

    # -- helpers
    def _event_id(self, kind):
        self._seq += 1
        return f"{kind}-{self._seq:06d}"

    def _log(self, kind, data):
        return self.audit.append(self._event_id(kind), kind, _check_ts(self.clock()),
                                 dict(data, policy=self.policy.id, policyVersion=self.policy.version))

    def register_component(self, component_id):
        _check_id(component_id, "component")
        self.components.add(component_id)

    def register_verifier(self, name, fn):
        """fn(record, related_records) -> VerificationResult-like dict or VerificationResult."""
        self.verifiers[_check_id(name, "verifier")] = fn

    # -- 01 receive + 02 validate
    def receive(self, source_id, payload):
        with self._lock:
            try:
                if source_id not in self.components:
                    raise ObserverError(f"unknown source {source_id!r}")
                rec = EvidenceRecord.from_dict(payload)
                if rec.id in self.records and self.records[rec.id].content_hash != rec.content_hash:
                    raise ObserverError(f"record id {rec.id} already holds different content")
                missing = [s for s in rec.source_ids if s not in self.records and s != source_id]
                if rec.label in SUPPORTING and not rec.source_ids:
                    raise ObserverError(f"{rec.label} claim arrived without any source")
            except ObserverError as e:
                self._log("REJECTED", {"source": source_id, "reason": str(e),
                                       "id": payload.get("id") if isinstance(payload, dict) else None})
                raise
            self.records[rec.id] = rec
            key = claim_key(rec.claim, rec.scope)
            self.by_claim.setdefault(key, [])
            if rec.id not in self.by_claim[key]:
                self.by_claim[key].append(rec.id)
            self._log("RECEIVED", {"source": source_id, "record": rec.id, "label": rec.label,
                                   "contentHash": rec.content_hash, "unresolvedSources": missing})
            self._reconcile(key)
            return rec

    # -- 03 verify
    def verify(self, record_id, verifier, request_id):
        """Run a verifier. Errors and malformed results become INCONCLUSIVE, never PASS."""
        with self._lock:
            rec = self.records.get(record_id)
            if rec is None:
                raise ObserverError(f"unknown record {record_id}")
            fn = self.verifiers.get(verifier)
            if fn is None:
                raise ObserverError(f"unknown verifier {verifier}")
            related = [self.records[i] for i in rec.source_ids if i in self.records]
            try:
                raw = fn(rec, related)
                if isinstance(raw, VerificationResult):
                    raw = raw.to_dict()
                if not isinstance(raw, dict) or raw.get("outcome") not in OUTCOMES:
                    raise ObserverError("verifier returned no valid outcome")
                result = VerificationResult(
                    request_id=request_id, outcome=raw["outcome"],
                    checks=tuple(raw.get("checks") or ()), evidence_ids=_check_ids(raw.get("evidenceIds") or [], "evidenceIds"),
                    limitations=tuple(raw.get("limitations") or ()), method=raw.get("method"))
                if result.outcome == "PASS" and not result.checks:
                    result = VerificationResult(request_id, "INCONCLUSIVE", (), result.evidence_ids,
                                                result.limitations + ("PASS reported with no checks",), result.method)
            except Exception as e:  # noqa: BLE001 - any verifier failure must not pass
                result = VerificationResult(request_id, "INCONCLUSIVE", (), (), (f"verifier error: {e}",))
            self._log("VERIFIED", {"record": record_id, "verifier": verifier, "result": result.to_dict()})
            return result

    # -- promotion
    def recommend_label(self, record_id, new_label, result, scope=None):
        """Recommend a label change. Returns the new record; the old one is kept.

        Support labels need a PASS with recorded checks, a method, and evidence
        that includes an observation, derivation or simulation. REFUTED needs a
        FAIL on the same terms. Model inference alone never qualifies.
        """
        with self._lock:
            rec = self.records.get(record_id)
            if rec is None:
                raise ObserverError(f"unknown record {record_id}")
            if new_label not in EVIDENCE_LABELS:
                raise ObserverError(f"invalid evidence label {new_label!r}")
            reasons = []
            if new_label in SUPPORTING or new_label == "REFUTED":
                want = "FAIL" if new_label == "REFUTED" else "PASS"
                if not isinstance(result, VerificationResult) or result.outcome != want:
                    reasons.append(f"{new_label} needs a {want} verification result")
                else:
                    if not result.method:
                        reasons.append("no verification method recorded")
                    if not result.checks:
                        reasons.append("no checks recorded")
                    basis = [self.records[i] for i in result.evidence_ids if i in self.records]
                    if not any(b.provenance in GROUNDING_PROVENANCE for b in basis):
                        reasons.append("no observation, derivation or simulation among the evidence")
                    if new_label == "ESTABLISHED" and result.limitations:
                        reasons.append("verification still lists limitations; at most SUPPORTED")
            if reasons:
                self._log("PROMOTION_REFUSED", {"record": record_id, "to": new_label, "reasons": reasons})
                raise ObserverError("; ".join(reasons))
            new = EvidenceRecord.create(
                id=f"{rec.id}.r{self._seq + 1}", claim=rec.claim, label=new_label, provenance=rec.provenance,
                source_ids=list(rec.source_ids) + [i for i in (result.evidence_ids if result else ()) if i not in rec.source_ids],
                scope=scope or rec.scope, created_at=_check_ts(self.clock()),
                method=result.method if result else rec.method)
            self.records[new.id] = new
            key = claim_key(new.claim, new.scope)
            self.by_claim.setdefault(key, []).append(new.id)
            self._log("LABEL_RECOMMENDED", {"from": record_id, "record": new.id, "fromLabel": rec.label,
                                            "toLabel": new_label, "evidence": list(result.evidence_ids) if result else [],
                                            "method": new.method, "scope": new.scope})
            self._reconcile(key)
            return new

    # -- 04 reconcile
    def _reconcile(self, key):
        labels = {self.records[i].label for i in self.by_claim[key]}
        if labels & SUPPORTING and "REFUTED" in labels:
            c = self.conflicts.setdefault(key, Conflict(key))
            new_ids = [i for i in self.by_claim[key] if i not in c.record_ids]
            if new_ids:
                c.record_ids.extend(new_ids)
                self._log("CONFLICT", {"claimKey": key, "records": list(c.record_ids)})

    def open_conflicts(self):
        return [c for c in self.conflicts.values() if c.status == "OPEN"]

    # -- 05 coordinate
    def coordinate(self, payload, executor=None, approvals=frozenset()):
        """Check the policy now, then route. PROPOSE_STATE_CHANGE only returns a proposal."""
        with self._lock:
            try:
                req = CoordinationRequest.from_dict(payload)
                if req.requested_by not in self.components:
                    raise ObserverError(f"unknown requester {req.requested_by!r}")
                missing = [e for e in req.evidence_ids if e not in self.records]
                if missing:
                    raise ObserverError(f"unknown evidence {missing}")
            except ObserverError as e:
                self._log("REJECTED", {"reason": str(e), "request": payload.get("id") if isinstance(payload, dict) else None})
                raise
            allowed, why = self.policy.decide(req, frozenset(approvals))
            entry = {"request": req.to_dict(), "allowed": allowed, "reason": why,
                     "approvals": sorted(approvals), "policyHash": self.policy.fingerprint()}
            if not allowed:
                self._log("COORDINATION_DENIED", entry)
                return {"status": "DENIED", "reason": why}
            if req.action == "PROPOSE_STATE_CHANGE":
                self._log("STATE_CHANGE_PROPOSED", entry)
                return {"status": "PROPOSED", "target": req.target, "evidenceIds": list(req.evidence_ids)}
            if executor is None:
                self._log("COORDINATION_FAILED", dict(entry, error="no executor"))
                return {"status": "FAILED", "reason": "no executor for this target"}
            try:
                out = executor(req)
            except Exception as e:  # noqa: BLE001
                self._log("COORDINATION_FAILED", dict(entry, error=str(e)))
                return {"status": "FAILED", "reason": str(e)}
            self._log("COORDINATED", entry)
            return {"status": "DONE", "result": out}
