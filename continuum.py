"""VIREÁX Continuum Observer: an append-only, signed, state-linked event ledger.

Ported from MirrorME's Continuum Observer (CV1admin/MirrorME-9614ba48 PR #81) so VIREÁX keeps
one ledger in one place, using Research Mode's status vocabulary.

Every entry records one event and the observer-state transition it came with:

  * the state is the Research Mode data: state_after is the digest of research.json after the
    event, and each entry's state_before must equal the previous entry's state_after;
  * content supplied by a person is kept only as a digest; summaries are written only for
    events the Console generates itself (action names, ids, statuses — no free text);
  * entries are hash-chained and signed with HMAC-SHA256 using a key kept on this server,
    so a valid chain shows the entries were written by this Console and not changed since;
  * the ledger is append-only and refuses writes when full rather than dropping history.

What a valid chain does not show: that any recorded content is true, that an event happened
outside the Console, or anything about consciousness or subjective experience.

Standard library only.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path

import research

KINDS = ["observation", "inference", "simulation", "decision", "record"]
KIND_NAMES = {"observation": "Observation", "inference": "Inference", "simulation": "Simulation",
              "decision": "Decision", "record": "Record"}
GENESIS = "genesis"
MAX_ENTRIES = 100_000
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def sha(text):
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


HASHED = ["sequence", "event_id", "source", "kind", "status", "confidence", "observed_at", "summary",
          "content_hash", "state_before_hash", "state_after_hash", "previous_entry_hash"]


class Ledger:
    def __init__(self, path, key_path, state_fn, max_entries=MAX_ENTRIES):
        """state_fn() returns the digest of the observed state (the Research Mode data)."""
        self.path = Path(path)
        self.key_path = Path(key_path)
        self.state_fn = state_fn
        self.max_entries = max_entries
        self.lock = threading.RLock()
        self.key = self._load_key()
        self.entries = []
        self.load_error = None
        if self.path.exists():
            try:
                with open(self.path, encoding="utf-8") as f:
                    self.entries = [json.loads(line) for line in f if line.strip()]
            except Exception as e:   # keep the file untouched; refuse writes until someone looks
                self.load_error = f"couldn't read {self.path.name}: {e}"

    def _load_key(self):
        try:
            return bytes.fromhex(self.key_path.read_text(encoding="utf-8").strip())
        except Exception:
            key = secrets.token_bytes(32)
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(key.hex())
            return key

    def _sign(self, entry_hash):
        return "hmac-sha256:" + hmac.new(self.key, entry_hash.encode(), hashlib.sha256).hexdigest()

    @property
    def head(self):
        return self.entries[-1]["entry_hash"] if self.entries else GENESIS

    def append(self, *, source, kind, status, content="", summary="", confidence=None, event_id=None):
        """Add one event. content is hashed and dropped; summary is kept as written (Console text only)."""
        if kind not in KINDS:
            raise ValueError("kind must be one of " + ", ".join(KINDS))
        if status not in research.STATUSES:
            raise ValueError("status must be one of " + ", ".join(research.STATUSES))
        source = str(source or "").strip()
        if not source or len(source) > 200:
            raise ValueError("source must be 1–200 characters")
        if confidence is not None:
            confidence = float(confidence)
            if not 0 <= confidence <= 1:
                raise ValueError("confidence must be between 0 and 1")
        if not isinstance(content, str) or len(content) > 100_000:
            raise ValueError("content must be text up to 100,000 characters")
        with self.lock:
            if self.load_error:
                raise RuntimeError("the continuum ledger isn't writable: " + self.load_error)
            if len(self.entries) >= self.max_entries:
                raise OverflowError("continuum ledger is full; export it and start a new one before continuing")
            event_id = event_id or "ev_" + secrets.token_hex(8)
            if any(e["event_id"] == event_id for e in self.entries[-1000:]):
                raise ValueError(f"duplicate event id {event_id}")
            entry = {
                "sequence": len(self.entries),
                "event_id": event_id,
                "source": source,
                "kind": kind,
                "status": status,
                "confidence": confidence,
                "observed_at": now_iso(),
                "summary": str(summary or "")[:300],
                "content_hash": sha(content) if content else None,
                "state_before_hash": self.entries[-1]["state_after_hash"] if self.entries else None,
                "state_after_hash": self.state_fn(),
                "previous_entry_hash": self.head,
            }
            entry["entry_hash"] = sha(canonical({k: entry[k] for k in HASHED}))
            entry["signature"] = self._sign(entry["entry_hash"])
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as f:
                f.write(canonical(entry) + "\n")
            self.entries.append(entry)
            return dict(entry)

    def report(self, expected_head=None):
        """Check the whole chain. Never says anything about truth or experience."""
        with self.lock:
            problems = []
            prev_hash, prev_state, seen = GENESIS, None, set()
            for i, e in enumerate(self.entries):
                where = f"entry {i}"
                try:
                    if e.get("sequence") != i:
                        problems.append(f"{where}: sequence is {e.get('sequence')}")
                    if e.get("previous_entry_hash") != prev_hash:
                        problems.append(f"{where}: doesn't link to the entry before it")
                    if e.get("state_before_hash") != prev_state:
                        problems.append(f"{where}: state doesn't continue from the entry before it")
                    if e.get("event_id") in seen:
                        problems.append(f"{where}: duplicate event id")
                    if e.get("kind") not in KINDS or e.get("status") not in research.STATUSES:
                        problems.append(f"{where}: unknown kind or status")
                    if e.get("entry_hash") != sha(canonical({k: e.get(k) for k in HASHED})):
                        problems.append(f"{where}: contents changed after it was written")
                    if not hmac.compare_digest(str(e.get("signature")), self._sign(str(e.get("entry_hash")))):
                        problems.append(f"{where}: signature doesn't match this Console's key")
                except Exception as ex:
                    problems.append(f"{where}: unreadable ({ex})")
                prev_hash, prev_state = e.get("entry_hash"), e.get("state_after_hash")
                seen.add(e.get("event_id"))
                if len(problems) > 20:
                    problems.append("stopped after 20 problems")
                    break
            current = self.state_fn()
            state_matches = (not self.entries) or self.entries[-1]["state_after_hash"] == current
            if expected_head is not None and prev_hash != expected_head:
                problems.append("the chain head isn't the one you expected")
            counts = {}
            for e in self.entries:
                counts[e.get("kind")] = counts.get(e.get("kind"), 0) + 1
            return {
                "valid": not problems and not self.load_error,
                "entries": len(self.entries),
                "head": prev_hash,
                "problems": ([self.load_error] if self.load_error else []) + problems,
                "research_state_matches": state_matches,
                "research_state": current,
                "by_kind": counts,
                "capacity": self.max_entries,
                "signed_by": "this Console's key (continuum.key)",
                "truth_assessed": False,
                "subjective_experience_assessed": False,
            }

    def recent(self, limit=50):
        with self.lock:
            return [dict(e) for e in reversed(self.entries[-max(1, min(int(limit), 500)):])]

    def export(self):
        with self.lock:
            return "".join(canonical(e) + "\n" for e in self.entries)


def research_event(action, result):
    """Kind, status and a Console-written summary for a Research Mode action. No free text."""
    a = action.get("action")
    tid = action.get("id") or ""
    if a == "set_status":
        return "decision", action.get("status"), f"{tid} {action.get('claim')}: status set to {action.get('status')}"
    if a == "add_evidence":
        claim = next((c for c in (result or {}).get("claims", []) if c.get("id") == action.get("claim")), {})
        return ("observation" if action.get("kind") in ("check", "source") else "inference",
                claim.get("status", "unknown"),
                f"{tid} {action.get('claim')}: {action.get('kind')} evidence ({action.get('outcome') or 'default outcome'})"
                f"; claim now {claim.get('status', '?')}")
    if a == "add_claim":
        return "record", action.get("status") or "unknown", f"{tid}: claim added ({action.get('status') or 'unknown'})"
    if a == "import":
        return "record", "unknown", "imported " + ", ".join((result or {}).get("added", [])[:10]) if (result or {}).get("added") \
            else "import added nothing"
    if a == "add_run":
        return "record", "unknown", f"{tid}: outside run recorded"
    if a in ("create", "update", "delete", "edit_claim", "delete_claim"):
        target = (result or {}).get("id") or (result or {}).get("deleted") or tid
        return "record", "unknown", f"{target}: {a.replace('_', ' ')}" + (f" {action.get('claim')}" if action.get("claim") else "")
    return "record", "unknown", str(a)
