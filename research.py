"""VIREÁX Research Mode: research tasks, a run ledger, a claim-and-evidence ledger and reports.

Research Mode is read-only with respect to the user's repositories and computer: nothing here runs
commands or writes outside research.json. Model calls are never made from this module. Reasoning
runs go through the orchestration service and the MKONE router (see reasoner.py); this module only
records what came back.

Evidence standard (one rule set, applied in code):

  established     a confirmed source, or an executed check that passed
  supported       consistent with cited evidence (derivation, source, check or an outside report),
                  but not executably checked
  model_reviewed  models reviewed it and nothing outside the models checked it
  hypothesis      proposed and testable; the test that would settle it must be named
  speculation     no test identified yet
  unknown         an open question, recorded as such
  contradicted    an executed check or confirmed source went against it

Model agreement is never evidence by itself: three models agreeing is one kind of evidence
(model_review), and reviews from one model family count as one review.

Standard library only.
"""
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

STATUSES = ["established", "supported", "model_reviewed", "hypothesis", "speculation", "unknown", "contradicted"]
STATUS_NAMES = {"established": "Established", "supported": "Supported", "model_reviewed": "Model-reviewed only",
                "hypothesis": "Hypothesis", "speculation": "Speculation", "unknown": "Unknown",
                "contradicted": "Contradicted"}
EVIDENCE_KINDS = ["check", "source", "derivation", "model_review", "external_report"]
EVIDENCE_NAMES = {"check": "Executed check", "source": "Confirmed source", "derivation": "Derivation",
                  "model_review": "Model review", "external_report": "Outside report (not rerun)"}
OUTCOMES = ["pass", "fail", "inconclusive"]
TASK_STATES = ["open", "parked", "closed"]
RUN_KINDS = ["vireax-reason", "external", "manual"]

MAX_TASKS = 200
MAX_RUNS = 200
MAX_CLAIMS = 300
SEED_DIR = Path(__file__).resolve().parent / "research_seed"

FAMILY_RULES = [
    ("Claude", r"claude|anthropic"),
    ("GPT", r"gpt|openai|chatgpt|^o\d"),
    ("Gemini", r"gemini|gemma|google"),
    ("Mistral", r"mistral|mixtral|magistral|codestral"),
    ("Grok", r"grok|xai"),
    ("DeepSeek", r"deepseek"),
    ("Qwen", r"qwen"),
    ("Llama", r"llama"),
]


def family_of(model):
    """Model family for independence accounting. Unknown models count as their own family."""
    m = str(model or "").strip().lower()
    if not m or m == "–":
        return "unknown"
    for name, pat in FAMILY_RULES:
        if re.search(pat, m):
            return name
    return m.split("/")[0]


def _as_list(v):
    return v if isinstance(v, list) else []


def _text(v, limit, field):
    s = str(v or "").strip()
    if len(s) > limit:
        raise ValueError(f"{field} is longer than {limit} characters")
    return s


def _write_private(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def counting_evidence(claim):
    """Evidence that bears on the claim as currently worded. Evidence recorded for an earlier
    wording is kept for the record but no longer counts towards a status."""
    return [e for e in _as_list(claim.get("evidence")) if not e.get("stale")]


def _same_text(a, b):
    return " ".join(str(a or "").split()) == " ".join(str(b or "").split())


def allowed_status(claim, status):
    """None if the evidence supports this status, else the reason it doesn't."""
    if status not in STATUSES:
        return "status must be one of " + ", ".join(STATUSES)
    ev = counting_evidence(claim)
    hard = [e for e in ev if e.get("kind") in ("check", "source")]
    if status == "established":
        if not any(e.get("outcome") == "pass" for e in hard):
            return ("Established needs a confirmed source or an executed check that passed. "
                    "Add one, or use Supported.")
        if any(e.get("outcome") == "fail" for e in hard):
            return "A check or source went against this claim; resolve that before calling it Established."
    if status == "supported" and not any(e.get("kind") != "model_review" and e.get("outcome") != "fail" for e in ev):
        return ("Supported needs evidence from outside the models: a derivation, source, check or outside report. "
                "With only model reviews, use Model-reviewed only.")
    if status == "model_reviewed" and not any(e.get("kind") == "model_review" for e in ev):
        return "Model-reviewed only needs at least one model review in the evidence."
    if status == "hypothesis" and not str(claim.get("test") or "").strip():
        return "A hypothesis needs the test that would settle it."
    if status == "contradicted" and not any(e.get("outcome") == "fail" for e in hard):
        return "Contradicted needs an executed check or confirmed source that went against the claim."
    return None


def review_families(claim):
    """Distinct model families among a claim's model reviews."""
    return sorted({e.get("family") or family_of(e.get("model")) for e in counting_evidence(claim)
                   if e.get("kind") == "model_review"})


def independence_note(calls):
    """What the calls in one run can and can't count as."""
    used = [c for c in calls if c.get("outcome") not in ("denied", "failed")]
    fams = sorted({c.get("family") or family_of(c.get("model")) for c in used})
    if not used:
        return "No completed model calls."
    if len(fams) == 1:
        return (f"All {len(used)} call(s) used one model family ({fams[0]}): the roles are separate prompts, "
                "not independent checks. Agreement between them is one review, not several.")
    return (f"{len(used)} call(s) across {len(fams)} model families ({', '.join(fams)}). "
            "Different families are more independent, but still not evidence by themselves.")


class Store:
    """Research tasks with their runs and claims, in research.json."""

    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.RLock()
        try:
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            self.data = {}
        self.data.setdefault("tasks", [])

    def save(self):
        with self.lock:
            _write_private(self.path, self.data)

    # -- reading
    def _task(self, tid):
        t = next((x for x in self.data["tasks"] if x["id"] == tid), None)
        if not t:
            raise KeyError("no such research task")
        return t

    def summary(self):
        with self.lock:
            out = []
            for t in self.data["tasks"]:
                counts = {}
                live = [c for c in t["claims"] if not c.get("withdrawn")]
                for c in live:
                    counts[c["status"]] = counts.get(c["status"], 0) + 1
                out.append({"id": t["id"], "title": t["title"], "project": t["project"], "status": t["status"],
                            "updated": t["updated"], "claims": len(live), "runs": len(t["runs"]),
                            "withdrawn": len(t["claims"]) - len(live),
                            "by_status": counts, "next_test": t.get("next_test", "")})
            out.sort(key=lambda x: (x["status"] != "open", -x["updated"]))
            return out

    def task(self, tid):
        with self.lock:
            t = json.loads(json.dumps(self._task(tid)))
        for c in t["claims"]:
            c["review_families"] = review_families(c)
        return t

    def exists(self, tid):
        with self.lock:
            return any(x["id"] == tid for x in self.data["tasks"])

    def context_for(self, tid, cap=4000):
        """Instructions text that gives a reasoning run the task and its current claims."""
        with self.lock:
            t = self._task(tid)
            lines = [f"Research task: {t['title']}" + (f" (project {t['project']})" if t["project"] else ""),
                     *( [f"Question: {t['question']}"] if t["question"] else []),
                     *( [f"Source revision: {t['source_revision']}"] if t["source_revision"] else []),
                     "Evidence standard: Established needs a confirmed source or a passing executed check; "
                     "agreement between models is not evidence. Keep claim statuses exactly as listed unless "
                     "you show new evidence, and say which claims your answer would change."]
            for c in t["claims"]:
                if not c.get("withdrawn"):
                    lines.append(f"- [{STATUS_NAMES[c['status']]}] {c['text']}")
        text, used = [], 0
        for ln in lines:
            if used + len(ln) > cap:
                text.append("- (more claims not shown)")
                break
            text.append(ln)
            used += len(ln)
        return "\n".join(text)

    # -- changes: every one is an explicit action from the app or the API
    def act(self, a):
        kind = a.get("action")
        with self.lock:
            handler = getattr(self, "_" + str(kind), None) if kind in ACTIONS else None
            if not handler:
                raise ValueError("action must be one of " + ", ".join(ACTIONS))
            out = handler(a)
            self.save()
            return out

    def _create(self, a):
        if len(self.data["tasks"]) >= MAX_TASKS:
            raise ValueError(f"at most {MAX_TASKS} research tasks; delete or close some first")
        title = _text(a.get("title"), 200, "title")
        if not title:
            raise ValueError("a research task needs a title")
        now = time.time()
        t = {"id": "t_" + secrets.token_hex(4), "title": title, "project": _text(a.get("project"), 120, "project"),
             "question": _text(a.get("question"), 2000, "question"),
             "source_revision": _text(a.get("source_revision"), 200, "source revision"),
             "links": [str(x)[:500] for x in _as_list(a.get("links"))[:20]],
             "status": "open", "next_test": _text(a.get("next_test"), 1000, "next test"),
             "notes": _text(a.get("notes"), 4000, "notes"), "created": now, "updated": now, "runs": [], "claims": []}
        self.data["tasks"].append(t)
        return self.task(t["id"])

    def _update(self, a):
        t = self._task(a.get("id"))
        patch = {}
        for k, lim in (("title", 200), ("project", 120), ("question", 2000), ("source_revision", 200),
                       ("next_test", 1000), ("notes", 4000)):
            if k in a:
                patch[k] = _text(a[k], lim, k.replace("_", " "))
        if "links" in a:
            patch["links"] = [str(x)[:500] for x in _as_list(a["links"])[:20]]
        if "status" in a:
            if a["status"] not in TASK_STATES:
                raise ValueError("task status must be open, parked or closed")
            patch["status"] = a["status"]
        if "title" in patch and not patch["title"]:
            raise ValueError("a research task needs a title")
        t.update(patch)
        t["updated"] = time.time()
        return self.task(t["id"])

    def _delete(self, a):
        t = self._task(a.get("id"))
        self.data["tasks"].remove(t)
        return {"deleted": t["id"]}

    def _add_claim(self, a):
        t = self._task(a.get("id"))
        if len(t["claims"]) >= MAX_CLAIMS:
            raise ValueError(f"at most {MAX_CLAIMS} claims per task")
        text = _text(a.get("text"), 1000, "claim")
        if not text:
            raise ValueError("a claim needs text")
        c = {"id": "c_" + secrets.token_hex(4), "text": text, "status": "unknown",
             "test": _text(a.get("test"), 1000, "test"), "evidence": [], "history": [],
             "created": time.time(), "updated": time.time()}
        status = a.get("status") or "unknown"
        why = allowed_status(c, status)
        if why:
            raise ValueError(why)
        c["status"] = status
        c["history"].append({"at": time.time(), "status": status, "note": "created"})
        t["claims"].append(c)
        t["updated"] = time.time()
        return self.task(t["id"])

    def _claim(self, t, cid):
        c = next((x for x in t["claims"] if x["id"] == cid), None)
        if not c:
            raise KeyError("no such claim")
        if c.get("withdrawn"):
            raise ValueError("this claim was withdrawn; it stays on record and can't be changed. Add a new claim instead.")
        return c

    def _edit_claim(self, a):
        t = self._task(a.get("id"))
        c = self._claim(t, a.get("claim"))
        new = dict(c)
        if "text" in a:
            new["text"] = _text(a["text"], 1000, "claim")
            if not new["text"]:
                raise ValueError("a claim needs text")
        if "test" in a:
            new["test"] = _text(a["test"], 1000, "test")
        reworded = not _same_text(new["text"], c["text"])
        now = time.time()
        if reworded:
            # Evidence was gathered for the old wording. Keep it on record, stop it counting, and
            # start the claim again from what the new wording has: a named test or nothing.
            new["evidence"] = [dict(e, stale=True) for e in c["evidence"]]
            new["status"] = "hypothesis" if str(new["test"]).strip() else "unknown"
        else:
            why = allowed_status(new, new["status"])
            if why:
                raise ValueError(why)
        if reworded:
            c["history"].append({"at": now, "status": new["status"], "previous_text": c["text"],
                                 "note": f"reworded from {c['status']}: evidence for the earlier wording "
                                         "no longer counts"})
        if new["test"] != c["test"]:
            c["history"].append({"at": now, "status": new["status"], "previous_test": c["test"],
                                 "note": "test changed"})
        c.update(text=new["text"], test=new["test"], evidence=new["evidence"], status=new["status"])
        c["updated"] = t["updated"] = now
        return self.task(t["id"])

    def _set_status(self, a):
        t = self._task(a.get("id"))
        c = self._claim(t, a.get("claim"))
        why = allowed_status(c, a.get("status"))
        if why:
            raise ValueError(why)
        c["status"] = a["status"]
        c["history"].append({"at": time.time(), "status": a["status"], "note": _text(a.get("note"), 500, "note")})
        c["updated"] = t["updated"] = time.time()
        return self.task(t["id"])

    def _add_evidence(self, a):
        t = self._task(a.get("id"))
        c = self._claim(t, a.get("claim"))
        kind = a.get("kind")
        if kind not in EVIDENCE_KINDS:
            raise ValueError("evidence kind must be one of " + ", ".join(EVIDENCE_KINDS))
        outcome = a.get("outcome") or ("pass" if kind in ("check", "source") else "inconclusive")
        if outcome not in OUTCOMES:
            raise ValueError("outcome must be pass, fail or inconclusive")
        e = {"id": "e_" + secrets.token_hex(4), "kind": kind, "outcome": outcome,
             "ref": _text(a.get("ref"), 500, "reference"), "detail": _text(a.get("detail"), 2000, "detail"),
             "at": time.time(), "claim_text": c["text"]}
        if kind == "model_review":
            e["model"] = _text(a.get("model"), 120, "model")
            e["family"] = family_of(e["model"])
        if kind in ("check", "source") and not e["ref"]:
            raise ValueError("a check or source needs a reference: the script, test, link or document")
        c["evidence"].append(e)
        # Evidence never raises a status on its own; it can only force a downgrade that the rules require.
        if allowed_status(c, c["status"]):
            old = c["status"]
            c["status"] = "contradicted" if not allowed_status(c, "contradicted") else "unknown"
            c["history"].append({"at": time.time(), "status": c["status"],
                                 "note": f"moved from {old}: new evidence no longer supports it"})
        c["updated"] = t["updated"] = time.time()
        return self.task(t["id"])

    def _delete_claim(self, a):
        """A claim with no evidence is simply removed. A claim with evidence is withdrawn instead:
        it leaves the working set and the reasoning context but stays in the task and its report,
        so a claim that went against you can't disappear."""
        t = self._task(a.get("id"))
        c = self._claim(t, a.get("claim"))
        now = time.time()
        if not c["evidence"]:
            t["claims"].remove(c)
            t["updated"] = now
            return self.task(t["id"])
        reason = _text(a.get("note"), 500, "note")
        c["withdrawn"] = {"at": now, "status": c["status"], "reason": reason}
        c["history"].append({"at": now, "status": c["status"], "note": "withdrawn" + (f": {reason}" if reason else "")})
        c["updated"] = t["updated"] = now
        return self.task(t["id"])

    def _add_run(self, a):
        """Record work done outside the Console: another AI, a person, a lab run."""
        t = self._task(a.get("id"))
        kind = a.get("kind") or "external"
        if kind not in ("external", "manual"):
            raise ValueError("recorded runs are external or manual; reasoning runs are recorded automatically")
        summary = _text(a.get("summary"), 4000, "summary")
        if not summary:
            raise ValueError("a run needs a summary")
        model = _text(a.get("model"), 120, "model")
        calls = [{"model": model, "family": family_of(model), "role": "external", "outcome": "completed",
                  "cost": 0, "receipt": None}] if model else []
        self._push_run(t, {"id": "r_" + secrets.token_hex(4), "kind": kind, "at": time.time(),
                           "question": _text(a.get("question"), 2000, "question"), "summary": summary,
                           "calls": calls, "independence": independence_note(calls) if calls else
                           "Not a model run.", "verified": False,
                           "note": "Recorded by hand; nothing in it was checked by the Console."})
        return self.task(t["id"])

    def _push_run(self, t, run):
        t["runs"].append(run)
        t["runs"] = t["runs"][-MAX_RUNS:]
        t["updated"] = time.time()

    def _import(self, a):
        """Add tasks from a seed file or a JSON export. Tasks whose id already exists are left alone."""
        if a.get("seed"):
            name = str(a["seed"])
            if not re.fullmatch(r"[a-z0-9_-]{1,40}", name):
                raise ValueError("seed name must be letters, digits, - or _")
            path = SEED_DIR / f"{name}.json"
            if not path.is_file():
                raise KeyError(f"no seed named {name}")
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = a.get("data")
        tasks = _as_list((data or {}).get("tasks"))
        if not tasks:
            raise ValueError("nothing to import: expected {\"tasks\": [...]}")
        clean, skipped = [], []
        for raw in tasks:   # validate everything first, so a bad task adds nothing
            tid = str(raw.get("id") or "")
            if not re.fullmatch(r"t_[A-Za-z0-9_]{1,40}", tid):
                raise ValueError(f"task id {tid!r} must look like t_name")
            if any(x["id"] == tid for x in self.data["tasks"]) or any(x["id"] == tid for x in clean):
                skipped.append(tid)
                continue
            clean.append(self._clean_import(raw))
        if len(self.data["tasks"]) + len(clean) > MAX_TASKS:
            raise ValueError(f"at most {MAX_TASKS} research tasks")
        self.data["tasks"].extend(clean)
        return {"added": [t["id"] for t in clean], "skipped": skipped, "tasks": self.summary()}

    def _clean_import(self, raw):
        """Validate an imported task so it obeys the same rules as one built in the app."""
        now = time.time()
        t = {"id": raw["id"], "title": _text(raw.get("title"), 200, "title"),
             "project": _text(raw.get("project"), 120, "project"),
             "question": _text(raw.get("question"), 2000, "question"),
             "source_revision": _text(raw.get("source_revision"), 200, "source revision"),
             "links": [str(x)[:500] for x in _as_list(raw.get("links"))[:20]],
             "status": raw.get("status") if raw.get("status") in TASK_STATES else "open",
             "next_test": _text(raw.get("next_test"), 1000, "next test"),
             "notes": _text(raw.get("notes"), 4000, "notes"),
             "created": float(raw.get("created") or now), "updated": now, "runs": [], "claims": []}
        if not t["title"]:
            raise ValueError(f"task {t['id']} has no title")
        for r in _as_list(raw.get("runs"))[-MAX_RUNS:]:
            calls = [{"model": str(c.get("model") or ""), "family": family_of(c.get("model")),
                      "role": str(c.get("role") or ""), "outcome": str(c.get("outcome") or "completed"),
                      "cost": float(c.get("cost") or 0), "receipt": c.get("receipt")} for c in _as_list(r.get("calls"))]
            kind = r.get("kind") if r.get("kind") in RUN_KINDS else "external"
            t["runs"].append({"id": str(r.get("id") or "r_" + secrets.token_hex(4)), "kind": kind,
                              "at": float(r.get("at") or now), "question": _text(r.get("question"), 2000, "question"),
                              "summary": _text(r.get("summary"), 4000, "summary"), "calls": calls,
                              "independence": independence_note(calls) if calls else "Not a model run.",
                              "verified": False, "note": _text(r.get("note"), 500, "note")})
        for rc in _as_list(raw.get("claims"))[:MAX_CLAIMS]:
            c = {"id": str(rc.get("id") or "c_" + secrets.token_hex(4)), "text": _text(rc.get("text"), 1000, "claim"),
                 "status": "unknown", "test": _text(rc.get("test"), 1000, "test"), "evidence": [], "history": [],
                 "created": now, "updated": now}
            for re_ in _as_list(rc.get("evidence")):
                kind = re_.get("kind")
                if kind not in EVIDENCE_KINDS:
                    raise ValueError(f"claim {c['id']}: unknown evidence kind {kind!r}")
                e = {"id": str(re_.get("id") or "e_" + secrets.token_hex(4)), "kind": kind,
                     "outcome": re_.get("outcome") if re_.get("outcome") in OUTCOMES else "inconclusive",
                     "ref": _text(re_.get("ref"), 500, "reference"), "detail": _text(re_.get("detail"), 2000, "detail"),
                     "at": float(re_.get("at") or now)}
                if kind == "model_review":
                    e["model"] = _text(re_.get("model"), 120, "model")
                    e["family"] = family_of(e["model"])
                c["evidence"].append(e)
            status = rc.get("status") or "unknown"
            why = allowed_status(c, status)
            if why:
                raise ValueError(f"claim {c['id']} can't be {status}: {why}")
            c["status"] = status
            c["history"].append({"at": now, "status": status, "note": "imported"})
            t["claims"].append(c)
        return t

    # -- reasoning runs, recorded automatically when a chat names a research task
    def record_reason_run(self, tid, question, result):
        calls = []
        for c in _as_list(result.get("calls")):
            if not isinstance(c, dict):
                continue
            model = str(c.get("model_id") or "")
            calls.append({"model": model, "family": family_of(model), "role": str(c.get("stage") or ""),
                          "outcome": str(c.get("outcome") or ""), "cost": float(c.get("charged_usd") or 0),
                          "receipt": c.get("receipt_ref")})
        ver = result.get("verification") or {}
        checks = []
        for v in _as_list(ver.get("calculations")):
            if isinstance(v, dict):
                checks.append({"kind": "calculation", "label": str(v.get("label") or v.get("expression") or "")[:300],
                               "status": v.get("status"), "computed": v.get("computed"), "claimed": v.get("claimed")})
        for m in _as_list(ver.get("module_checks")):
            if isinstance(m, dict):
                checks.append({"kind": "module", "label": str(m.get("purpose") or m.get("tool") or "")[:300],
                               "status": m.get("status"), "receipt": m.get("call_ref")})
        run = {"id": "r_" + secrets.token_hex(4), "kind": "vireax-reason", "at": time.time(),
               "run_id": result.get("run_id"), "question": str(question or "")[:2000],
               "outcome": result.get("outcome"),
               "summary": str(result.get("answer") or "")[:4000],
               "calls": calls, "independence": independence_note(calls),
               "objections": [{"text": str(l.get("text") or "")[:500], "status": l.get("status"),
                               "severity": l.get("severity"), "test": l.get("test")}
                              for l in _as_list(result.get("objection_ledger")) if isinstance(l, dict)][:40],
               "checks": checks[:40],
               "unchecked": [str(x)[:300] for x in _as_list(ver.get("not_verified"))][:40],
               "cost": round(float((result.get("cost_usd") or {}).get("charged") or 0), 6),
               "verified": bool(checks),
               "note": "Routed through the MKONE router; receipts are on each call."}
        with self.lock:
            self._push_run(self._task(tid), run)
            self.save()
        return run

    # -- report
    def report(self, tid):
        t = self.task(tid)
        return render_report(t)


ACTIONS = ["create", "update", "delete", "add_claim", "edit_claim", "set_status", "add_evidence",
           "delete_claim", "add_run", "import"]


def _date(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts or 0))


def _cell(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def _evidence_line(c):
    parts = []
    for e in c["evidence"]:
        s = f"{EVIDENCE_NAMES[e['kind']]} ({e['outcome']}): {e['ref'] or e['detail'][:80]}"
        if e.get("stale"):
            s += " [for an earlier wording; not counted]"
        parts.append(s)
    return "; ".join(parts) or "none"


def render_report(t):
    """A research report in Markdown: conclusions by status, objections, checks, unknowns, next test."""
    out = [f"# {t['title']}", "",
           " · ".join(x for x in (t["project"] and f"Project: {t['project']}",
                                  t["source_revision"] and f"Source revision: {t['source_revision']}",
                                  f"Status: {t['status']}", f"Report generated {_date(time.time())}") if x), ""]
    if t["question"]:
        out += ["## Question", "", t["question"], ""]
    claims = [c for c in t["claims"] if not c.get("withdrawn")]
    withdrawn = [c for c in t["claims"] if c.get("withdrawn")]
    if claims:
        out += ["## Claims by status", "", "| Status | Claim | Evidence |", "| --- | --- | --- |"]
        for st in STATUSES:
            for c in (x for x in claims if x["status"] == st):
                ev = _evidence_line(c)
                fams = review_families(c)
                if fams:
                    ev += f" · model families reviewing: {', '.join(fams)}"
                out.append(f"| {STATUS_NAMES[st]} | {_cell(c['text'])} | {_cell(ev)} |")
        out.append("")
    checks = [(c, e) for c in claims for e in counting_evidence(c) if e["kind"] in ("check", "source")]
    if checks:
        out += ["## Verification results", ""]
        for c, e in checks:
            out.append(f"- **{e['outcome']}** — {EVIDENCE_NAMES[e['kind']]} `{e['ref']}`: {e['detail'] or c['text']}")
        out.append("")
    standing = [o for r in t["runs"] for o in r.get("objections", []) if o.get("status") != "answered"]
    if standing:
        out += ["## Standing objections", ""]
        for o in standing:
            out.append(f"- {o['text']}" + (f" (would settle it: {o['test']})" if o.get("test") else ""))
        out.append("")
    open_q = [c for c in claims if c["status"] in ("hypothesis", "speculation", "unknown")]
    if open_q:
        out += ["## Open questions and hypotheses", ""]
        for c in open_q:
            out.append(f"- {STATUS_NAMES[c['status']]}: {c['text']}" + (f" — test: {c['test']}" if c["test"] else ""))
        out.append("")
    if withdrawn:
        out += ["## Withdrawn claims", "",
                "Taken out of the working set but kept on record with the evidence they had.", "",
                "| Status when withdrawn | Claim | Evidence | Reason |", "| --- | --- | --- | --- |"]
        for c in withdrawn:
            w = c["withdrawn"]
            out.append(f"| {STATUS_NAMES.get(w.get('status'), w.get('status'))} | {_cell(c['text'])} | "
                       f"{_cell(_evidence_line(c))} | {_cell(w.get('reason') or '–')} |")
        out.append("")
    if t.get("next_test"):
        out += ["## Cheapest decisive next test", "", t["next_test"], ""]
    if t["runs"]:
        out += ["## Runs", "", "| Date | Kind | Models (families) | Independence | Cost |", "| --- | --- | --- | --- | --- |"]
        for r in t["runs"]:
            models = ", ".join(sorted({f"{c['model'] or '–'} ({c['family']})" for c in r["calls"]})) or "–"
            cost = f"${r.get('cost', 0):.4f}" if r["kind"] == "vireax-reason" else "–"
            out.append(f"| {_date(r['at'])} | {r['kind']} | {_cell(models)} | {_cell(r['independence'])} | {cost} |")
        out.append("")
    out += ["## Limits", "",
            "Model agreement is not evidence: reviews from one model family count as one review, and only "
            "confirmed sources or executed checks can make a claim Established. Outside reports were not "
            "rerun by the Console unless a check says so.", ""]
    return "\n".join(out)
