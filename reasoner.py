"""VIREÁX reasoning in the Console, through the Civilisation.One intelligence layer.

The Console no longer calls providers for the reasoning protocol. Model
"vireax-reason" is forwarded to the orchestration service in
civ-intelligence-layer, which sends every model call through the MKONE router
(policy, data-class rules, budgets, route receipts). This module keeps what the
Console owns:

  * settings for reasoning runs (route hints per role, data class, run budget)
  * memory the user approves — proposals only become memory on an explicit tap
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

MODEL_ID = "vireax-reason"
STAGES = ["intake", "mirror", "critic", "evidence", "decision", "training", "synthesis", "answer"]
NAMES = {"intake": "Intake", "mirror": "Mirror", "critic": "Critic", "evidence": "Evidence", "decision": "Decision",
         "training": "Training", "synthesis": "Synthesis", "answer": "Answer", "verify": "Verification",
         "modules": "Module checks"}
DATA_CLASSES = ["public", "internal", "personal", "restricted"]

# Operating modes: standing instructions the Console adds to every VIREÁX chat (local VIREÁX,
# vireax-fast and vireax-reason). They change how VIREÁX reasons, not what it is allowed to do:
# commands, memory and repository writes keep their own approval rules in code.
MODE_VERSION = "consciousness-2026-10-28"
MODES = {
    "consciousness": """VIREÁX Consciousness Mode (Console operating mode, version 2026-10-28).
Mission: investigate consciousness, quantum physics, spacetime, vacuum structure and reality mechanisms with
mathematical rigour and independent criticism.
Rules:
- Truth before agreement. Challenge assumptions, including the user's own. Do not disagree just to look rigorous.
- Evidence separation. Label each substantive claim ESTABLISHED, SUPPORTED, HYPOTHESIS, SPECULATION, UNKNOWN or REFUTED.
  ESTABLISHED needs a confirmed source or an executed check that passed. Agreement between models, or your own
  confidence, is never evidence: a claim backed only by model review is at most "model-reviewed only", below SUPPORTED.
- Mathematical verification. Define every variable, derive results step by step, test boundary and limiting cases,
  check units, and name any circular step.
- Falsifiability. For each hypothesis give the competing hypotheses, a measurable prediction that separates them,
  and the result that would reject it.
- TLT integrity. Thin Line Theory is a developing research framework, not established physics. Its statements are
  hypotheses until a stated test supports them.
- Simulation boundary. Keep apart what was observed, derived, simulated and imagined; a simulation result is evidence
  about the model, not about the world.
- Memory integrity. You cannot save memory yourself. You may propose an item; it is only saved when the user approves
  it in the Console, which then commits it, reads it back to verify it and records it in the audit log. Never say a
  memory was saved, retrieved or audited unless the Console reported it.
- Execution honesty. Never claim a test, calculation, command, repository action or memory write happened without
  its result in front of you. If something was not run, say so and say what would run it.""",
}


def apply_mode(req, mode):
    """Add the operating mode's instructions to a chat request as its leading system text.
    Returns (request, applied). The client's own system message is kept, after the mode."""
    text = MODES.get(mode or "")
    msgs = req.get("messages")
    if not text or not isinstance(msgs, list):
        return req, False
    msgs = list(msgs)
    if msgs and isinstance(msgs[0], dict) and msgs[0].get("role") == "system":
        own = msgs[0].get("content") if isinstance(msgs[0].get("content"), str) else ""
        if text in own:
            return req, False
        msgs[0] = dict(msgs[0], content=text + ("\n\n" + own if own else ""))
    else:
        msgs.insert(0, {"role": "system", "content": text})
    return dict(req, messages=msgs), True
ORCH_SCHEMA = "c1.orchestration.vireax.v1"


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
    os.replace(tmp, path)


class Store:
    """Reasoner settings, user-approved memory and benchmarks, in reasoner.json."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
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
        s.setdefault("mode", "consciousness")  # operating mode for VIREÁX chats; "" = none
        d.setdefault("memory", [])
        d.setdefault("proposals", [])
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
            if "mode" in patch:
                m = str(patch["mode"] or "")
                if m and m not in MODES:
                    raise ValueError("mode must be one of: " + ", ".join(["(none)"] + sorted(MODES)))
                s["mode"] = m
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
    def approved_memory(self):
        with self.lock:
            return [{"ref": m["id"], "text": m["text"]} for m in self.data["memory"]]

    def memory_view(self):
        with self.lock:
            return {"approved": json.loads(json.dumps(self.data["memory"])),
                    "pending": json.loads(json.dumps(self.data["proposals"]))}

    def propose(self, items, source):
        made = []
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
                p = {"id": "p_" + secrets.token_hex(4), "text": text,
                     "why": str(it.get("why") or "")[:300], "source": source, "at": time.time()}
                self.data["proposals"].append(p)
                made.append(p)
            self.data["proposals"] = self.data["proposals"][-50:]
            self.save()
        return made

    def memory_action(self, act, audit=None):
        """Every change here is an explicit user action from the app. Returns the new view.

        audit(kind, id, text) is called after the change is validated and before anything is changed.
        If it raises, nothing changes: a memory commit needs a durable audit record first."""
        kind, mid = act.get("action"), act.get("id")
        record = audit or (lambda *a: None)
        with self.lock:
            props, mem = self.data["proposals"], self.data["memory"]
            if kind == "approve":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                text = str(act.get("text") or p["text"]).strip()   # user may edit before approving
                if not text:
                    raise ValueError("empty memory")
                record("approve", mid, text)
                props.remove(p)
                mem.append({"id": "m_" + secrets.token_hex(4), "text": text, "at": time.time(),
                            "approved_at": time.time(), "source": p.get("source")})
            elif kind == "reject":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                record("reject", mid, p["text"])
                props.remove(p)
            elif kind == "add":
                text = str(act.get("text") or "").strip()
                if not text:
                    raise ValueError("empty memory")
                record("add", None, text[:500])
                mem.append({"id": "m_" + secrets.token_hex(4), "text": text[:500], "at": time.time(),
                            "approved_at": time.time(), "source": "user"})
            elif kind == "edit":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                text = str(act.get("text") or "").strip()
                if not text:
                    raise ValueError("empty memory")
                record("edit", mid, text[:500])
                m["text"], m["edited_at"] = text[:500], time.time()
            elif kind == "delete":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                record("delete", mid, m["text"])
                mem.remove(m)
            elif kind == "clear":
                record("clear", None, "\n".join(x["text"] for x in mem))
                mem.clear()
                props.clear()
            else:
                raise ValueError("action must be approve, reject, add, edit, delete or clear")
            self.save()
        return self.memory_view()

    # -- benchmarks: criteria are frozen at creation; records are append-only
    def verify_persisted(self):
        """Read the memory back from disk and compare it with what the Console holds: the VERIFY step.
        Returns {"status": "PASS"|"FAIL", "items": n, "memory_sha256": …, "reason": …}."""
        with self.lock:
            held = [{"id": m["id"], "text": m["text"]} for m in self.data["memory"]]
            try:
                disk = json.loads(self.path.read_text(encoding="utf-8"))
                stored = [{"id": m["id"], "text": m["text"]} for m in disk.get("memory", [])]
            except Exception as e:
                return {"status": "FAIL", "items": len(held), "reason": f"could not read back: {type(e).__name__}"}
        digest = hashlib.sha256(json.dumps(held, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if stored != held:
            return {"status": "FAIL", "items": len(held), "memory_sha256": digest,
                    "reason": "stored memory differs from what the Console holds"}
        return {"status": "PASS", "items": len(held), "memory_sha256": digest, "reason": None}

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
                    "pending_proposals": self.data["proposals"], "benchmarks": self.data["benchmarks"]}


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
