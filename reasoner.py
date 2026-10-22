"""VIREÁX reasoning engine.

Runs the task protocol in vireax_spec.md with the six agent roles as separate
model calls behind the Console gateway, so every call goes through the same
keys, budgets and token ledger as ordinary chats.

  1-2  Intake         classify the task, establish claim, objective, criteria
  3    Independent    Mirror, Critic, Evidence (+ Decision / Training when the
                      task needs them) run in parallel; none sees another's output
  4    Verification   calculations are recomputed here in code; a model's own
                      claim of a result is never treated as verification
  5-6  Objections     the Critic's objections are kept in a ledger and each one
                      is ruled upheld / answered / unresolved with a test
  7-9  Synthesis      the reply, in the spec's format for complex analysis
  10   Memory         proposals only; nothing is saved until the user approves it

Evaluation is measured in code, not by a model: benchmarks have frozen
criteria, a recorded baseline, and Brier score / accuracy / calibration.

Standard library only. The engine never calls a provider itself: serve.py
passes in a `call(model, messages, max_tokens)` function.
"""
import ast
import concurrent.futures as cf
import hashlib
import json
import math
import operator
import os
import re
import secrets
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL_ID = "vireax-reason"
ROLES = ["mirror", "critic", "evidence", "decision", "training"]
ROLE_NAMES = {"intake": "Intake", "mirror": "Mirror", "critic": "Critic", "evidence": "Evidence",
              "decision": "Decision", "training": "Training", "verify": "Verification",
              "synthesis": "Synthesis", "answer": "Answer"}
DEFAULT_TOKENS = {"intake": 600, "mirror": 1200, "critic": 1600, "evidence": 1600,
                  "decision": 1400, "training": 1200, "synthesis": 3000, "answer": 1500}


class Blocked(Exception):
    """A call was refused by a budget, the stop switch or a disabled provider."""


class CallError(Exception):
    """A provider or VIREÁX returned an error."""


def load_spec():
    try:
        return (HERE / "vireax_spec.md").read_text(encoding="utf-8").strip()
    except OSError:
        return "VIREÁX — Personal Reasoning and Self-Improvement Agent. Optimise for truthfulness, " \
               "not agreement. Never invent sources, tool results or calculations."


# ---------------------------------------------------------------- prompts
INTAKE = """You are the intake step of the VIREÁX task protocol (steps 1 and 2). Do not answer the user.
Read the conversation and return only a JSON object:
{"task_type": "claim" | "decision" | "question" | "learning" | "evaluation" | "conversation",
 "complexity": "simple" | "complex",
 "claim": "the user's main claim or question, in one sentence",
 "objective": "what the user is trying to achieve",
 "criteria": ["how a good answer to this will be judged"],
 "constraints": ["constraints the user stated"],
 "roles": ["any of: critic, evidence, decision, training"]}
"complex" means there is a claim to test, a decision with trade-offs, factual or mathematical content
that matters to the conclusion, or the user asks for analysis or training. Greetings, small talk,
quick lookups and clarifying questions are "simple". Pick roles the task actually needs:
decision only when there are options to choose between, training only when the user wants to practise
or improve a skill. Mirror always runs on complex tasks and is not listed."""

ROLE_PROMPTS = {
    "mirror": """You are the Mirror role. Reconstruct the user's position faithfully before anyone evaluates it.
Do not evaluate, agree, disagree or add arguments of your own. Return only a JSON object:
{"claim": "the user's claim in their own terms",
 "reasoning": ["the steps of their argument, in their order"],
 "goals": ["what they want"],
 "assumptions": [{"text": "...", "stated": true if the user said it, false if it is implicit}],
 "ambiguities": ["points you could not pin down from what they said"]}""",

    "critic": """You are the Critic role. Search for invalid inferences, counterexamples and alternative explanations.
Do not disagree merely to appear rigorous: if the claim is sound, say so and list few or no objections.
Rank by how much each objection would change the conclusion. Return only a JSON object:
{"objections": [{"id": "O1", "text": "the objection",
   "kind": "invalid_inference" | "counterexample" | "alternative_explanation" | "missing_evidence" | "scope",
   "severity": "material" | "minor",
   "why_it_matters": "what it would change",
   "would_resolve": "the observation, test or source that would settle it"}],
 "strongest": "id of the strongest objection, or null",
 "survives": true | false | "unclear"}""",

    "evidence": """You are the Evidence role. Audit the factual and mathematical content.
Classify each claim that matters to the conclusion as observation, verified_fact, deduction, hypothesis,
speculation or unknown. Use verified_fact only for well-established, uncontroversial facts and give the
basis; if you cannot check something, set needs_check to true. Never invent sources, studies or numbers.
List every calculation the conclusion depends on as a plain expression the engine can compute
(numbers, + - * / ** % ( ), sqrt log log10 exp abs min max round, pi, e) together with the result
the user or the argument claims for it. Return only a JSON object:
{"claims": [{"text": "...", "status": "observation" | "verified_fact" | "deduction" | "hypothesis" | "speculation" | "unknown",
   "basis": "why it has that status", "needs_check": true | false}],
 "calculations": [{"label": "what it computes", "expression": "2*(3+4)", "claimed": "14"}],
 "sources": [{"source": "a source the user cited", "used_for": "...", "concern": "any problem with it, or null"}]}""",

    "decision": """You are the Decision role. Compare the options open to the user.
Include the option of doing nothing or waiting when it is realistic. Return only a JSON object:
{"options": [{"name": "...", "benefits": ["..."], "costs": ["..."], "risks": ["..."],
   "reversal_condition": "what would make this the wrong choice, and how to undo it"}],
 "key_tradeoff": "...",
 "missing_information": ["what the user would need to know to choose well"],
 "what_would_change_the_choice": "..."}""",

    "training": """You are the Training role. Identify the reasoning skill this conversation exercises and design
2 or 3 targeted exercises, each with criteria fixed in advance and a transfer test in a different domain.
Return only a JSON object:
{"skill": "...",
 "exercises": [{"prompt": "...", "answer_criteria": ["..."], "transfer_test": "..."}]}""",
}

SYNTHESIS = """You are the Synthesis step of the VIREÁX task protocol (steps 5 to 10). You receive the task definition and
independent analyses from the roles, plus verification results computed in code.

Rules:
- Verification results computed by the engine are authoritative for arithmetic. Report a mismatch plainly.
- Anything marked needs_check was NOT verified. Do not present it as checked. Say what would check it.
- Agreement between roles is not evidence: they are separate calls, described under "Separation".
- Rule on every Critic objection: "upheld" (it stands and changes the conclusion), "answered" (the
  argument or evidence meets it; say how) or "unresolved" (evidence is insufficient). Keep material
  disagreements unresolved unless evidence settles them, and give a test that would settle each.
- If the user's claim survives scrutiny, say so. If it fails, name the specific failure and a correction.
- Write to the user directly, in the language they used.

For complex analysis use exactly these headings, in this order (## level), keeping each tight:
Question and objective / Your claim as understood / Established evidence / Reasoning and assumptions /
Strongest counterargument / Verification or test results / Remaining uncertainty / Recommendation and next action
Add an "Exercises" heading after them only when the Training role ran.

After the reply, on its own, add one fenced ```json block, and nothing after it:
{"ledger": [{"id": "O1", "status": "upheld" | "answered" | "unresolved", "reason": "...", "test": "..."}],
 "memory_proposals": [{"text": "a durable fact or preference worth keeping for future sessions", "why": "..."}]}
Propose memory only when it would clearly help future sessions (the user's goals, standing preferences,
an open question they are tracking). Usually propose none. Proposals are never saved without the user's approval."""

ANSWER = """Answer directly. This is a simple task: adapt the format, no protocol headings, no ceremony.
Still never invent sources, results or verification, and say plainly when something is uncertain."""


# ---------------------------------------------------------------- helpers
def parse_json(text):
    """Pull one JSON object out of a model reply. Returns (obj or None)."""
    if not text:
        return None
    t = text.strip()
    for cand in (t, *re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", t, re.S)):
        try:
            v = json.loads(cand)
            if isinstance(v, dict):
                return v
        except ValueError:
            pass
    a, b = t.find("{"), t.rfind("}")
    if 0 <= a < b:
        try:
            v = json.loads(t[a:b + 1])
            return v if isinstance(v, dict) else None
        except ValueError:
            return None
    return None


def split_synthesis(text):
    """Separate the user-facing reply from the trailing ```json block."""
    blocks = list(re.finditer(r"```json\s*(\{.*?\})\s*```\s*$", text or "", re.S))
    if not blocks:
        return (text or "").strip(), None
    m = blocks[-1]
    try:
        meta = json.loads(m.group(1))
    except ValueError:
        meta = None
    return text[:m.start()].rstrip(), meta if isinstance(meta, dict) else None


def as_list(v):
    return v if isinstance(v, list) else []


# ---------------------------------------------------------------- calculator
_BIN = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow}
_UN = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {"sqrt": math.sqrt, "log": math.log, "log10": math.log10, "log2": math.log2, "exp": math.exp,
          "abs": abs, "min": min, "max": max, "round": round, "floor": math.floor, "ceil": math.ceil}
_CONST = {"pi": math.pi, "e": math.e}


def calculate(expr):
    """Evaluate an arithmetic expression safely. Raises ValueError on anything else."""
    expr = str(expr).replace("^", "**").replace("×", "*").replace("÷", "/").replace("−", "-")
    expr = re.sub(r"(?<=\d),(?=\d{3}\b)", "", expr)   # 1,000 -> 1000
    if len(expr) > 300:
        raise ValueError("expression too long")
    tree = ast.parse(expr, mode="eval")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.Name) and n.id in _CONST:
            return _CONST[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 1000 or abs(a) > 1e100):
                raise ValueError("exponent too large")
            return _BIN[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            return _UN[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and not n.keywords:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        raise ValueError(f"not allowed: {ast.dump(n)[:40]}")

    v = ev(tree)
    if isinstance(v, float) and not math.isfinite(v):
        raise ValueError("result is not finite")
    return v


def number(s):
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        return float(s)
    m = re.search(r"-?\d[\d,]*\.?\d*(?:[eE]-?\d+)?", str(s or ""))
    if not m:
        return None
    v = float(m.group(0).replace(",", ""))
    return v / 100 if "%" in str(s) else v


def verify_calculations(calcs):
    out = []
    for c in as_list(calcs)[:20]:
        if not isinstance(c, dict) or not c.get("expression"):
            continue
        row = {"label": str(c.get("label") or ""), "expression": str(c["expression"]),
               "claimed": c.get("claimed")}
        try:
            v = calculate(row["expression"])
            row["computed"] = round(v, 10) if isinstance(v, float) else v
            claimed = number(row["claimed"])
            if claimed is None:
                row["status"] = "computed"
            else:
                tol = max(1e-9, abs(v) * 0.005)          # 0.5%: allows for rounding in the claim
                row["status"] = "match" if abs(claimed - v) <= tol else "mismatch"
        except Exception as e:                            # noqa: BLE001 — report, don't fail the run
            row["status"] = "error"
            row["error"] = str(e)[:120]
        out.append(row)
    return out


# ---------------------------------------------------------------- persistent store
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
        d["settings"].setdefault("model", "")
        d["settings"].setdefault("roles", {r: "" for r in ROLES + ["intake", "synthesis"]})
        d["settings"].setdefault("always_full", False)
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
            for r, m in (patch.get("roles") or {}).items():
                if r not in s["roles"]:
                    raise ValueError(f"unknown role {r}")
                s["roles"][r] = str(m or "").strip()
            self.save()
            return self.settings()

    # -- memory: approved items are the only ones ever sent to a model
    def approved_memory(self):
        with self.lock:
            return [m["text"] for m in self.data["memory"]]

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
                if any(p["text"] == text for p in self.data["proposals"]) or text in self.approved_memory():
                    continue
                p = {"id": "p_" + secrets.token_hex(4), "text": text,
                     "why": str(it.get("why") or "")[:300], "source": source, "at": time.time()}
                self.data["proposals"].append(p)
                made.append(p)
            self.data["proposals"] = self.data["proposals"][-50:]
            self.save()
        return made

    def memory_action(self, act):
        """Every change here is an explicit user action from the app. Returns the new view."""
        kind, mid = act.get("action"), act.get("id")
        with self.lock:
            props, mem = self.data["proposals"], self.data["memory"]
            if kind == "approve":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                text = str(act.get("text") or p["text"]).strip()   # user may edit before approving
                props.remove(p)
                mem.append({"id": "m_" + secrets.token_hex(4), "text": text, "at": time.time(),
                            "approved_at": time.time(), "source": p.get("source")})
            elif kind == "reject":
                p = next((x for x in props if x["id"] == mid), None)
                if not p:
                    raise KeyError("no such proposal")
                props.remove(p)
            elif kind == "add":
                text = str(act.get("text") or "").strip()
                if not text:
                    raise ValueError("empty memory")
                mem.append({"id": "m_" + secrets.token_hex(4), "text": text[:500], "at": time.time(),
                            "approved_at": time.time(), "source": "user"})
            elif kind == "edit":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                text = str(act.get("text") or "").strip()
                if not text:
                    raise ValueError("empty memory")
                m["text"], m["edited_at"] = text[:500], time.time()
            elif kind == "delete":
                m = next((x for x in mem if x["id"] == mid), None)
                if not m:
                    raise KeyError("no such memory")
                mem.remove(m)
            elif kind == "clear":
                mem.clear()
                props.clear()
            else:
                raise ValueError("action must be approve, reject, add, edit, delete or clear")
            self.save()
        return self.memory_view()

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
class Engine:
    def __init__(self, call, store, default_model):
        self.call = call                    # call(model, messages, max_tokens) -> (text, info)
        self.store = store
        self.default_model = default_model  # () -> model id to use when none is configured

    def model_for(self, role):
        s = self.store.settings()
        return s["roles"].get(role) or s["model"] or self.default_model()

    def _context(self, conversation, user_system):
        mem = self.store.approved_memory()
        parts = []
        if user_system:
            parts.append("User's standing instructions (the VIREÁX specification takes precedence):\n" + user_system)
        if mem:
            parts.append("Approved context (memory the user approved):\n" + "\n".join("- " + m for m in mem))
        convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in conversation)
        parts.append("Conversation (the last USER message is the task):\n" + convo)
        return "\n\n".join(parts)

    def _role_call(self, role, system, user, calls):
        model = self.model_for(role)
        t0 = time.time()
        text, info = self.call(model, [{"role": "system", "content": system}, {"role": "user", "content": user}],
                               DEFAULT_TOKENS.get(role, 1200))
        info = dict(info or {}, role=role, model=info.get("model") if info and info.get("model") else model,
                    ms=int((time.time() - t0) * 1000))
        calls.append(info)
        return text, info

    def run(self, conversation, user_system="", emit=lambda e: None):
        """Run the protocol. `emit` receives progress events. Returns the result dict."""
        spec = load_spec()
        conversation = [m for m in conversation if m.get("role") in ("user", "assistant") and m.get("content")]
        if not conversation or conversation[-1]["role"] != "user":
            raise ValueError("the conversation must end with a user message")
        ctx = self._context(conversation, user_system)
        calls, trace = [], {"stages": []}

        def stage(name, status, **kw):
            ev = {"stage": name, "name": ROLE_NAMES.get(name, name), "status": status}
            ev.update(kw)
            trace["stages"].append(ev)
            emit(ev)

        # Steps 1-2: intake
        settings = self.store.settings()
        stage("intake", "running")
        text, info = self._role_call("intake", spec + "\n\n---\n\n" + INTAKE, ctx, calls)
        task = parse_json(text) or {}
        task.setdefault("complexity", "complex")
        task["roles"] = [r for r in as_list(task.get("roles")) if r in ROLES]
        stage("intake", "done", data=task, call=info, parsed=bool(parse_json(text)))

        simple = task.get("complexity") == "simple" and not settings["always_full"]
        if simple:
            stage("answer", "running")
            text, info = self._role_call("answer", spec + "\n\n---\n\n" + ANSWER, ctx, calls)
            stage("answer", "done", call=info)
            return self._finish(text.strip(), task, trace, calls, [], [], [], simple=True)

        # Step 3: independent analyses, in parallel, none sees another's output
        roles = ["mirror"] + [r for r in ("critic", "evidence", "decision", "training")
                              if r in task["roles"] or r in ("critic", "evidence")]
        frame = ("Task definition from intake (shared framing, not a conclusion):\n"
                 + json.dumps({k: task.get(k) for k in ("task_type", "claim", "objective", "criteria", "constraints")},
                              ensure_ascii=False) + "\n\n" + ctx)
        results = {}
        for r in roles:
            stage(r, "running")
        with cf.ThreadPoolExecutor(max_workers=len(roles)) as pool:
            futs = {pool.submit(self._role_call, r, spec + "\n\n---\n\n" + ROLE_PROMPTS[r], frame, calls): r
                    for r in roles}
            errors = {}
            for f in cf.as_completed(futs):
                r = futs[f]
                try:
                    text, info = f.result()
                    obj = parse_json(text)
                    results[r] = obj if obj is not None else {"unstructured": text.strip()}
                    stage(r, "done", data=results[r], call=info, parsed=obj is not None)
                except Blocked:
                    raise
                except Exception as e:     # noqa: BLE001 — one role failing shouldn't sink the run
                    errors[r] = str(e)
                    stage(r, "error", error=str(e)[:300])
        if "mirror" not in results and "critic" not in results:
            raise CallError("Both Mirror and Critic failed: " + "; ".join(f"{k}: {v}" for k, v in errors.items()))

        # Step 4: verification computed in code
        stage("verify", "running")
        verification = verify_calculations((results.get("evidence") or {}).get("calculations"))
        unchecked = [c.get("text") for c in as_list((results.get("evidence") or {}).get("claims"))
                     if isinstance(c, dict) and c.get("needs_check")]
        stage("verify", "done", data={"calculations": verification, "unchecked_claims": unchecked})

        # Step 5: objection ledger, opened from the Critic's output
        objections = [o for o in as_list((results.get("critic") or {}).get("objections")) if isinstance(o, dict)]
        for i, o in enumerate(objections, 1):
            o.setdefault("id", f"O{i}")

        # Steps 6-10: synthesis
        models = sorted({c.get("model") or "" for c in calls})
        separation = (f"The roles ran as {len(roles)} separate calls"
                      + (f" to one model ({models[0]})" if len(models) == 1 else f" across models: {', '.join(models)}")
                      + ". Each saw only the conversation and the task definition, not each other's output. "
                      + ("They are separate prompts to the same model, not independent minds."
                         if len(models) == 1 else "Some roles used different models."))
        packet = {"task": task, "separation": separation,
                  "analyses": {r: results.get(r) for r in roles},
                  "failed_roles": errors,
                  "verification": {"calculations": verification, "not_verified": unchecked,
                                   "note": "No web or external source check is available in this engine; "
                                           "only arithmetic was checked, by computing it."}}
        stage("synthesis", "running")
        text, info = self._role_call("synthesis", spec + "\n\n---\n\n" + SYNTHESIS,
                                     ctx + "\n\n---\nAnalyses (JSON):\n" + json.dumps(packet, ensure_ascii=False),
                                     calls)
        answer, meta = split_synthesis(text)
        meta = meta or {}
        rulings = {str(l.get("id")): l for l in as_list(meta.get("ledger")) if isinstance(l, dict)}
        ledger = []
        for o in objections:
            rl = rulings.get(str(o["id"]), {})
            status = rl.get("status") if rl.get("status") in ("upheld", "answered", "unresolved") else "unresolved"
            ledger.append({"id": o["id"], "text": o.get("text"), "severity": o.get("severity"),
                           "kind": o.get("kind"), "status": status,
                           "reason": rl.get("reason") or ("not ruled on by synthesis" if not rl else ""),
                           "test": rl.get("test") or o.get("would_resolve")})
        stage("synthesis", "done", call=info, parsed=bool(meta))
        return self._finish(answer, task, trace, calls, ledger, verification, meta.get("memory_proposals"),
                            separation=separation)

    def _finish(self, answer, task, trace, calls, ledger, verification, proposals, simple=False, separation=None):
        made = self.store.propose(proposals, source=(task.get("claim") or "")[:120])
        cost = sum(float(c.get("cost") or 0) for c in calls)
        return {"answer": answer or "(no reply)", "simple": simple, "task": task, "ledger": ledger,
                "verification": verification, "proposals": made, "calls": calls,
                "cost": round(cost, 6), "separation": separation, "stages": trace["stages"]}
