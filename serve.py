#!/usr/bin/env python3
"""VIREÁX Console server.

Serves the phone chat app and acts as a small AI gateway:
  * chats with model "vireax" (or any model no provider claims) go to VIREÁX
  * chats with a provider's model go through the MKONE router (civ-intelligence-layer) with that
    model as a route hint; with "router_only" switched off they go straight to the provider,
    using the API key stored here (Anthropic, OpenAI, Google Gemini, Mistral, xAI, DeepSeek)
  * every response is metered into a token + cost ledger
  * budgets (per provider and overall, daily and monthly) and a per-request
    cap are enforced before a request is sent; a stop switch pauses everything

Standard library only. Run it on the machine that hosts VIREÁX:

  VIREAX_URL=http://127.0.0.1:8000 python3 serve.py

Environment
  VIREAX_URL     VIREÁX base URL                       (default http://127.0.0.1:8000)
  VIREAX_KEY     bearer token added to VIREÁX requests (optional)
  BIND / PORT    listen address and port               (default 0.0.0.0 / 8080)
  DATA_DIR       where console.json and usage.json live (default: this folder)
  ORCH_URL       civ-intelligence-layer orchestration service, e.g. http://127.0.0.1:8710
  ORCH_TOKEN     its bearer token. Model "vireax-reason" runs there, through the MKONE router
  ADMIN_TOKEN    console token; if unset one is generated on first start,
                 saved in console.json and printed below

Every chat, settings change and reset needs the console token
(header "X-Console-Token: <token>", or "Authorization: Bearer <token>" on the
/usage and /budget endpoints). Enter it once in the app under Settings.

Endpoints
  GET  /config                     settings, masked keys, prices, live spend
  POST /config                     change settings / keys / budgets / prices
  POST /providers/<name>/test      check a provider key (lists models, no tokens spent)
  GET  /usage                      token + cost ledger
  POST /usage/ingest               record calls VIREÁX/GIR made elsewhere
  POST /usage/reset                zero the ledger
  GET  /budget/check?provider=x&cost=0.02   ask before spending (for GIR)
  /api/*                           chat gateway (OpenAI-style request body);
                                   model "vireax-reason" runs the reasoning protocol on the
                                   orchestration service (ORCH_URL), routed by the MKONE router
  GET/POST /reason/config          reasoner models per role
  GET/POST /reason/memory          approved memory + pending proposals (approve/reject/edit/delete)
  GET  /reason/memory/transactions VXP-INT-001 memory transactions, approvals and readback verifications
  GET  /reason/export              memory and benchmarks as JSON
  GET/POST /reason/bench           benchmarks with frozen rules, baseline and calibration
  GET  /research                   research tasks (Research Mode)
  GET  /research/task?id=…         one task: claims, evidence, runs
  GET  /research/report?id=…       the task's report as Markdown
  POST /research                   create/update tasks, claims, evidence and runs; import a seed
"""
import datetime as dt
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import reasoner
import research
import tools
import fast
import nexus
import memtx

# Windows: console/log output may default to a legacy code page that can't print "Á" or "→".
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

HERE = Path(__file__).resolve().parent
UPSTREAM = os.environ.get("VIREAX_URL", "http://127.0.0.1:8000").rstrip("/")
UPSTREAM_KEY = os.environ.get("VIREAX_KEY", "")
# When VIREÁX is a local Ollama model, the Console talks to Ollama's native API so it can turn off
# silent "thinking" (qwen3 and similar spend most of a reply on it) and keep the model in memory.
OLLAMA_THINK = os.environ.get("OLLAMA_THINK", "false").strip().lower() in ("1", "true", "yes", "on")
OLLAMA_KEEP_ALIVE = os.environ.get("OLLAMA_KEEP_ALIVE", "60m")
OLLAMA_NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "0") or 0)   # 0 = the model's own setting
OLLAMA_WARM_MODEL = os.environ.get("OLLAMA_WARM_MODEL", "vireax")
BIND = os.environ.get("BIND", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
DATA = Path(os.environ.get("DATA_DIR", HERE))
CONFIG_FILE = DATA / "console.json"
USAGE_FILE = Path(os.environ.get("USAGE_FILE", DATA / "usage.json"))
REASONER_FILE = DATA / "reasoner.json"
RESEARCH_FILE = DATA / "research.json"
AUDIT_FILE = Path(os.environ.get("AUDIT_FILE", DATA / "audit.jsonl"))
AUDIT_CHECKPOINT = os.environ.get("AUDIT_CHECKPOINT") or None   # put on separate storage to detect truncation

PROVIDERS = ["anthropic", "openai", "google", "mistral", "xai", "deepseek"]
NAMES = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google Gemini",
         "mistral": "Mistral", "xai": "xAI", "deepseek": "DeepSeek"}
PROVIDER_API = {   # default endpoints; each can be overridden in settings
    "anthropic": "https://api.anthropic.com/v1",
    "openai": "https://api.openai.com/v1",
    "google": "https://generativelanguage.googleapis.com/v1beta/openai",
    "mistral": "https://api.mistral.ai/v1",
    "xai": "https://api.x.ai/v1",
    "deepseek": "https://api.deepseek.com/v1",
}
USAGE_IN_STREAM = {"openai", "google", "xai", "deepseek"}   # accept stream_options.include_usage

DEFAULT_PRICES = [  # USD per million tokens, checked 15 Oct 2026
    {"id": "claude-opus-5-5", "p": "anthropic", "name": "Claude Opus 5.5", "in": 4, "out": 20},
    {"id": "claude-sonnet-5-5", "p": "anthropic", "name": "Claude Sonnet 5.5", "in": 2, "out": 10},
    {"id": "claude-haiku-5-5", "p": "anthropic", "name": "Claude Haiku 5.5", "in": 0.10, "out": 0.50,
     "over": {"at": 100000, "in": 0.50, "out": 2.50}},
    {"id": "claude-fable-5-1", "p": "anthropic", "name": "Claude Fable 5.1", "in": 10, "out": 50},
    {"id": "gpt-6-astra", "p": "openai", "name": "GPT-6 Astra", "in": 10, "out": 50},
    {"id": "gpt-6.1-sol", "p": "openai", "name": "GPT-6.1 Sol", "in": 2, "out": 10},
    {"id": "gpt-6-luna", "p": "openai", "name": "GPT-6 Luna", "in": 0.10, "out": 0.50},
    {"id": "gemini-3.1-pro", "p": "google", "name": "Gemini 3.1 Pro", "in": 2, "out": 12},
    {"id": "gemini-3.7-flash", "p": "google", "name": "Gemini 3.7 Flash", "in": 0.75, "out": 3.75},
    {"id": "mistral-medium-3.5", "p": "mistral", "name": "Mistral Medium 3.5", "in": 1.50, "out": 7.50},
    {"id": "mistral-large-3", "p": "mistral", "name": "Mistral Large 3", "in": 0.50, "out": 1.50},
    {"id": "grok-4.7", "p": "xai", "name": "Grok 4.7", "in": 2, "out": 6,
     "over": {"at": 200000, "in": 4, "out": 12}},
    {"id": "deepseek-v4-pro", "p": "deepseek", "name": "DeepSeek V4 Pro", "in": 1.32, "out": 3.96},
    {"id": "deepseek-v4-flash", "p": "deepseek", "name": "DeepSeek V4 Flash", "in": 0.091, "out": 0.182},
]

MODEL_RULES = [
    ("anthropic", r"claude|anthropic"),
    ("openai", r"gpt|chatgpt|^o\d|openai|davinci|text-embedding"),
    ("google", r"gemini|gemma|palm|bison|google"),
    ("mistral", r"mistral|mixtral|codestral|magistral|ministral|pixtral|devstral"),
    ("xai", r"grok|xai"),
    ("deepseek", r"deepseek"),
]
ALIASES = {"claude": "anthropic", "gemini": "google", "vertex": "google", "x.ai": "xai",
           "grok": "xai", "gpt": "openai", "azure-openai": "openai"}


def provider_for(hint, model):
    for value in (hint, model):
        if not value:
            continue
        v = str(value).lower().strip()
        if v in PROVIDERS:
            return v
        if v in ALIASES:
            return ALIASES[v]
        for name, pat in MODEL_RULES:
            if re.search(pat, v):
                return name
    return "other"


def write_private(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def today():
    return dt.date.today().isoformat()


# ---------------------------------------------------------------- settings
class Config:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.data = {}
        d = self.data
        d.setdefault("global", {})
        g = d["global"]
        for k, v in {"paused": False, "daily_limit": None, "monthly_limit": None,
                     "request_limit": None, "max_output": 4096, "router_only": True}.items():
            g.setdefault(k, v)
        d.setdefault("providers", {})
        for p in PROVIDERS:
            row = d["providers"].setdefault(p, {})
            for k, v in {"enabled": True, "key": "", "base": PROVIDER_API[p],
                         "daily_limit": None, "monthly_limit": None}.items():
                row.setdefault(k, v)
        d.setdefault("prices", json.loads(json.dumps(DEFAULT_PRICES)))
        if not d.get("admin_token"):
            d["admin_token"] = secrets.token_urlsafe(18)
        self.save()

    @property
    def token(self):
        return os.environ.get("ADMIN_TOKEN") or os.environ.get("USAGE_TOKEN") or self.data["admin_token"]

    def save(self):
        with self.lock:
            write_private(self.path, self.data)

    def provider(self, p):
        return self.data["providers"].get(p)

    def public(self):
        with self.lock:
            d = json.loads(json.dumps(self.data))
        d.pop("admin_token", None)
        for p, row in d["providers"].items():
            key = row.pop("key", "")
            row["has_key"] = bool(key)
            row["key_hint"] = ("…" + key[-4:]) if len(key) >= 8 else ("set" if key else "")
            row["default_base"] = PROVIDER_API.get(p)
            row["name"] = NAMES.get(p, p)
        return d

    def update(self, patch):
        def limit(v):
            if v in (None, ""):
                return None
            v = float(v)
            if v < 0:
                raise ValueError("limits can't be negative")
            return v

        with self.lock:
            g = self.data["global"]
            for k, v in (patch.get("global") or {}).items():
                if k in ("paused", "router_only"):
                    g[k] = bool(v)
                elif k in ("daily_limit", "monthly_limit", "request_limit"):
                    g[k] = limit(v)
                elif k == "max_output":
                    g[k] = max(1, int(v))
            for p, changes in (patch.get("providers") or {}).items():
                if p not in self.data["providers"]:
                    raise ValueError(f"unknown provider {p}")
                row = self.data["providers"][p]
                for k, v in changes.items():
                    if k == "key":
                        row["key"] = str(v or "").strip()
                    elif k == "enabled":
                        row["enabled"] = bool(v)
                    elif k == "base":
                        v = str(v or "").strip().rstrip("/")
                        if v and not re.match(r"^https?://", v):
                            raise ValueError("endpoint must start with http:// or https://")
                        row["base"] = v or PROVIDER_API[p]
                    elif k in ("daily_limit", "monthly_limit"):
                        row[k] = limit(v)
            if "prices" in patch:
                prices = patch["prices"]
                if prices == "defaults":
                    prices = json.loads(json.dumps(DEFAULT_PRICES))
                clean = []
                for m in prices:
                    item = {"id": str(m["id"]).strip(), "p": provider_for(m.get("p"), m["id"]),
                            "name": str(m.get("name") or m["id"]), "in": float(m["in"]), "out": float(m["out"])}
                    if isinstance(m.get("over"), dict):
                        item["over"] = {k: float(m["over"][k]) for k in ("at", "in", "out")}
                    clean.append(item)
                self.data["prices"] = clean
            self.save()

    def price_for(self, provider, model):
        prices = self.data["prices"]
        m = (model or "").lower()
        exact = [x for x in prices if x["id"].lower() == m]
        if exact:
            return exact[0]
        pref = sorted((x for x in prices if m.startswith(x["id"].lower()) or x["id"].lower().startswith(m) and m),
                      key=lambda x: -len(x["id"]))
        if pref:
            return pref[0]
        same = [x for x in prices if x["p"] == provider]
        return max(same, key=lambda x: x["out"]) if same else None   # unknown model: assume the dearest

    def cost(self, provider, model, inp, out):
        price = self.price_for(provider, model)
        if not price:
            return 0.0
        rate = price["over"] if price.get("over") and inp > price["over"]["at"] else price
        return inp * rate["in"] / 1e6 + out * rate["out"] / 1e6


CONFIG = Config(CONFIG_FILE)


# ---------------------------------------------------------------- ledger
class Ledger:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.data = self._load()

    @staticmethod
    def _row():
        return {"input": 0, "output": 0, "cached": 0, "requests": 0, "estimated": 0,
                "cost": 0.0, "last_model": None, "last_at": None}

    def _blank(self):
        return {"since": time.time(), "updated": None, "days": {},
                "providers": {p: self._row() for p in PROVIDERS}}

    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            d.setdefault("days", {})
            for p in PROVIDERS:
                d["providers"].setdefault(p, self._row())
            for r in d["providers"].values():
                r.setdefault("cost", 0.0)
            return d
        except Exception:
            return self._blank()

    def _save(self):
        write_private(self.path, self.data)

    def add(self, provider, model, inp, out, cached=0, estimated=False):
        inp, out = int(inp or 0), int(out or 0)
        cost = CONFIG.cost(provider, model, inp, out)
        with self.lock:
            row = self.data["providers"].setdefault(provider, self._row())
            row["input"] += inp
            row["output"] += out
            row["cached"] += int(cached or 0)
            row["requests"] += 1
            row["cost"] += cost
            if estimated:
                row["estimated"] += inp + out
            row["last_model"] = model
            row["last_at"] = time.time()
            day = self.data["days"].setdefault(today(), {})
            d = day.setdefault(provider, {"input": 0, "output": 0, "cost": 0.0, "requests": 0})
            d["input"] += inp
            d["output"] += out
            d["cost"] += cost
            d["requests"] += 1
            self.data["updated"] = row["last_at"]
            self._save()
        return cost

    def reset(self):
        with self.lock:
            self.data = self._blank()
            self._save()

    def spend(self):
        """Cost so far today and this month, per provider and in total."""
        t = today()
        month = t[:7]
        with self.lock:
            days = json.loads(json.dumps(self.data["days"]))
        out = {"today": {"total": 0.0}, "month": {"total": 0.0}, "date": t}
        for day, provs in days.items():
            for p, r in provs.items():
                if day == t:
                    out["today"][p] = out["today"].get(p, 0.0) + r["cost"]
                    out["today"]["total"] += r["cost"]
                if day.startswith(month):
                    out["month"][p] = out["month"].get(p, 0.0) + r["cost"]
                    out["month"]["total"] += r["cost"]
        return out

    def snapshot(self):
        with self.lock:
            d = json.loads(json.dumps(self.data))
        d.pop("days", None)
        rows = d["providers"].values()
        d["total"] = {k: sum(r.get(k, 0) for r in rows)
                      for k in ("input", "output", "cached", "requests", "estimated", "cost")}
        d["total"]["tokens"] = d["total"]["input"] + d["total"]["output"]
        d["spend"] = self.spend()
        return d


LEDGER = Ledger(USAGE_FILE)


def usd(v):
    return f"${v:.2f}" if v >= 1 or v == 0 else f"${v:.4f}".rstrip("0").rstrip(".") if v < 0.01 else f"${v:.3f}"


def budget_block(provider, est_cost):
    """Return a reason string if this spend isn't allowed, else None."""
    g = CONFIG.data["global"]
    if g["paused"]:
        return "All AI spending is paused. Turn it back on under Settings → Spending."
    s = LEDGER.spend()
    if g["request_limit"] is not None and est_cost > g["request_limit"]:
        return (f"This request could cost up to {usd(est_cost)}, over your per-request cap of "
                f"{usd(g['request_limit'])}. Shorten the conversation, lower the max reply, or raise the cap.")
    for period, key in (("today", "daily_limit"), ("month", "monthly_limit")):
        lim = g[key]
        if lim is not None and s[period]["total"] + est_cost > lim:
            word = "daily" if period == "today" else "monthly"
            spent = s[period]["total"]
            if spent >= lim:
                return f"The {word} budget for all providers is used up ({usd(spent)} of {usd(lim)}). Raise it under Settings → Spending."
            return (f"This request could cost up to {usd(est_cost)}, but only {usd(lim - spent)} is left of the "
                    f"{word} budget for all providers. Raise it under Settings → Spending.")
    row = CONFIG.provider(provider)
    if row:
        name = NAMES[provider]
        if not row["enabled"]:
            return f"{name} is switched off under Settings → Providers."
        for period, key in (("today", "daily_limit"), ("month", "monthly_limit")):
            lim = row[key]
            spent = s[period].get(provider, 0.0)
            if lim is not None and spent + est_cost > lim:
                word = "daily" if period == "today" else "monthly"
                if spent >= lim:
                    return f"The {word} {name} budget is used up ({usd(spent)} of {usd(lim)}). Raise it under Settings → Providers."
                return (f"This request could cost up to {usd(est_cost)}, but only {usd(lim - spent)} is left of the "
                        f"{word} {name} budget. Raise it under Settings → Providers.")
    return None


# ---------------------------------------------------------------- usage parsing
def usage_of(obj):
    """Return (input, output, cached) found in one response object or stream event, else None."""
    if not isinstance(obj, dict):
        return None
    candidates = [obj.get("usage"), obj.get("usageMetadata"), obj.get("usage_metadata")]
    for k in ("message", "response"):
        if isinstance(obj.get(k), dict):
            candidates += [obj[k].get("usage"), obj[k].get("usageMetadata")]
    candidates.append(obj)
    for u in candidates:
        if not isinstance(u, dict):
            continue
        inp = (u.get("prompt_tokens") or u.get("input_tokens") or u.get("promptTokenCount")
               or u.get("prompt_eval_count"))
        out = (u.get("completion_tokens") or u.get("output_tokens") or u.get("candidatesTokenCount")
               or u.get("eval_count"))
        if inp is None and out is None:
            continue
        out = (out or 0) + (u.get("thoughtsTokenCount") or 0)
        cached = (u.get("cache_read_input_tokens") or u.get("cachedContentTokenCount")
                  or (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
        cache_write = u.get("cache_creation_input_tokens") or 0
        if "input_tokens" in u and ("cache_read_input_tokens" in u or cache_write):
            inp = (inp or 0) + cached + cache_write
        return int(inp or 0), int(out or 0), int(cached or 0)
    return None


def text_of(obj):
    if not isinstance(obj, dict):
        return ""
    c = (obj.get("choices") or [{}])[0] if isinstance(obj.get("choices"), list) and obj.get("choices") else {}
    parts = [
        (c.get("delta") or {}).get("content"), (c.get("message") or {}).get("content"), c.get("text"),
        (obj.get("delta") or {}).get("text"),
        obj.get("message", {}).get("content") if isinstance(obj.get("message"), dict) else None,
        obj.get("response"), obj.get("reply"), obj.get("output") if isinstance(obj.get("output"), str) else None,
    ]
    for cand in obj.get("candidates") or []:
        for p in ((cand.get("content") or {}).get("parts") or []):
            parts.append(p.get("text"))
    if isinstance(obj.get("content"), list):
        parts += [b.get("text") for b in obj["content"] if isinstance(b, dict)]
    return "".join(p for p in parts if isinstance(p, str))


def estimate_tokens(req):
    return len(json.dumps(req.get("messages") or req.get("contents") or req.get("prompt") or "")) // 4 \
        + len(str(req.get("system") or "")) // 4


class Meter:
    def __init__(self, req_json, provider_hint):
        self.req = req_json if isinstance(req_json, dict) else {}
        self.model = self.req.get("model")
        self.hint = provider_hint
        self.inp = self.out = self.cached = 0
        self.seen = False
        self.text = []

    def feed(self, obj):
        if not isinstance(obj, dict):
            return
        self.model = obj.get("model") or (obj.get("message") or {}).get("model") or obj.get("modelVersion") or self.model
        self.hint = obj.get("provider") or self.hint
        u = usage_of(obj)
        if u:
            self.seen = True
            self.inp, self.out, self.cached = max(self.inp, u[0]), max(self.out, u[1]), max(self.cached, u[2])
        self.text.append(text_of(obj))

    def commit(self):
        prov = provider_for(self.hint, self.model)
        if self.seen:
            return LEDGER.add(prov, self.model, self.inp, self.out, self.cached)
        est_in, est_out = estimate_tokens(self.req), len("".join(self.text)) // 4
        if est_in or est_out:
            self.inp, self.out = est_in, est_out
            return LEDGER.add(prov, self.model, est_in, est_out, estimated=True)
        return 0.0


# ---------------------------------------------------------------- provider calls
def to_anthropic(req, max_out):
    system = "\n\n".join(m["content"] for m in req.get("messages", []) if m.get("role") == "system")
    msgs = []
    for m in req.get("messages", []):
        if m.get("role") not in ("user", "assistant"):
            continue
        if msgs and msgs[-1]["role"] == m["role"]:
            msgs[-1]["content"] += "\n\n" + m["content"]
        else:
            msgs.append({"role": m["role"], "content": m["content"]})
    body = {"model": req["model"], "messages": msgs, "max_tokens": max_out, "stream": bool(req.get("stream"))}
    if system:
        body["system"] = system
    if req.get("temperature") is not None:
        body["temperature"] = req["temperature"]
    return body


def provider_request(provider, req, max_out):
    row = CONFIG.provider(provider)
    base, key = row["base"].rstrip("/"), row["key"]
    if provider == "anthropic":
        body = to_anthropic(req, max_out)
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        return base + "/messages", body, headers
    body = {k: v for k, v in req.items() if v is not None}
    body.setdefault("max_tokens", max_out)
    if body.get("stream") and provider in USAGE_IN_STREAM:
        body.setdefault("stream_options", {"include_usage": True})
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    return base + "/chat/completions", body, headers


def test_provider(provider):
    row = CONFIG.provider(provider)
    if not row or not row["key"]:
        return {"ok": False, "message": "No key saved for this provider."}
    base = row["base"].rstrip("/")
    if provider == "anthropic":
        url, headers = base + "/models", {"x-api-key": row["key"], "anthropic-version": "2023-06-01"}
    else:
        url, headers = base + "/models", {"Authorization": "Bearer " + row["key"]}
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
            data = json.loads(r.read() or b"{}")
        ids = [m.get("id") or m.get("name") for m in (data.get("data") or data.get("models") or [])]
        return {"ok": True, "message": f"Key works · {len(ids)} models · {int((time.time() - t0) * 1000)} ms",
                "models": [i for i in ids if i][:60]}
    except urllib.error.HTTPError as e:
        hint = {401: "key rejected", 403: "key lacks permission", 429: "rate limited"}.get(e.code, e.reason)
        return {"ok": False, "message": f"HTTP {e.code}: {hint}"}
    except Exception as e:
        return {"ok": False, "message": f"Couldn't reach {base}: {e}"}


# ---------------------------------------------------------------- reasoning (via civ-intelligence-layer)
ACTOR_ID = os.environ.get("VIREAX_ACTOR_ID", "console-owner")
REASON_STORE = reasoner.Store(REASONER_FILE, member_id=ACTOR_ID)
RESEARCH = research.Store(RESEARCH_FILE)
ORCH = reasoner.Orchestrator(os.environ.get("ORCH_URL", ""), os.environ.get("ORCH_TOKEN", ""))
ROUTER = fast.RouterClient(os.environ.get("ROUTER_URL", "http://127.0.0.1:8700"), os.environ.get("ROUTER_TOKEN", ""))
AUDIT = nexus.AuditLog(AUDIT_FILE, AUDIT_CHECKPOINT)
REASON_STORE.audit_source = lambda: list(AUDIT.events)   # memory is sent to models only if the audit log approved it
RUN_ID_RE = re.compile(r"^[\w.:\-]{1,100}$")


def audit_try(event_type, payload, transaction_id=None):
    """Best-effort audit for refusals and failures: the refusal stands whether or not it is recorded."""
    try:
        return AUDIT.append(event_type, payload, actor_id=ACTOR_ID, transaction_id=transaction_id)
    except nexus.AuditError as e:
        sys.stderr.write(f"audit: {event_type} not recorded ({e.code})\n")
        return None


def audit_memory(event_type, payload, transaction_id=None):
    """Memory changes are commits: no durable audit record, no change (raises nexus.AuditError).
    Payloads carry hashes, ids and counts only; memory text never reaches the audit log."""
    return AUDIT.append(event_type, payload, actor_id=ACTOR_ID, transaction_id=transaction_id)


# ---------------------------------------------------------------- static assets
ICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="112" fill="#0c1013"/>
<path d="M136 152 L256 376 L376 152" fill="none" stroke="#7cc4e4" stroke-width="44" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="256" cy="152" r="26" fill="#e3e9ed"/>
</svg>"""

MANIFEST = {
    "name": "VIREÁX Console", "short_name": "VIREÁX", "start_url": "/", "scope": "/",
    "display": "standalone", "background_color": "#0c1013", "theme_color": "#0c1013",
    "icons": [{"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}],
}

HOP_BY_HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer",
              "upgrade", "proxy-authorization", "proxy-authenticate", "content-length",
              "content-encoding"}


# ---------------------------------------------------------------- local Ollama upstream
PENDING = tools.Pending()


def tool_roots():
    return tools.clean_roots(REASON_STORE.settings().get("tool_roots") or tools.default_roots())


def _shown(cmd):
    c = " ".join(str(cmd).split()).replace("`", "'")
    return c if len(c) <= 160 else c[:157] + "…"

_ollama_state = {"is": None, "checked": 0.0}


def upstream_is_ollama():
    """True when VIREAX_URL is an Ollama server. Checked once, rechecked a minute after a failure."""
    mode = os.environ.get("VIREAX_BACKEND", "auto").strip().lower()
    if mode in ("ollama", "openai"):
        return mode == "ollama"
    st = _ollama_state
    if st["is"] is not None and (st["is"] or time.time() - st["checked"] < 60):
        return st["is"]
    try:
        with urllib.request.urlopen(UPSTREAM + "/api/version", timeout=3) as r:
            st["is"] = "version" in json.loads(r.read(4096) or b"{}")
    except Exception:
        st["is"] = False
    st["checked"] = time.time()
    return st["is"]


_model_system = {}


def ollama_model_system(model):
    """The model's own SYSTEM prompt from its Modelfile, cached for 10 minutes ("" if none)."""
    hit = _model_system.get(model)
    if hit and time.time() - hit[1] < 600:
        return hit[0]
    text = ""
    try:
        r = urllib.request.Request(UPSTREAM + "/api/show", data=json.dumps({"model": model}).encode(),
                                   headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(r, timeout=10) as resp:
            text = str(json.loads(resp.read() or b"{}").get("system") or "").strip()
    except Exception:
        return hit[0] if hit else ""
    _model_system[model] = (text, time.time())
    return text


def keep_model_system(msgs, model):
    """Ollama drops the Modelfile's SYSTEM prompt when a request has its own system message,
    so put the model's prompt first in that message to keep VIREÁX's persona."""
    if not msgs or msgs[0].get("role") != "system":
        return msgs
    own = ollama_model_system(model)
    if own and own not in (msgs[0].get("content") or ""):
        msgs[0]["content"] = own + "\n\n" + (msgs[0].get("content") or "")
    return msgs


def drop_echoed_replies(msgs, system):
    """Remove earlier assistant replies that only repeat the model's own SYSTEM prompt.

    A small model that once answers with a line of its prompt (VIREÁX's closing seal) copies
    that reply on every later turn if it stays in the history. Such a reply holds nothing the
    model doesn't already have, so it's left out of what is sent."""
    norm = lambda s: " ".join(str(s or "").split())
    sys_text = norm(system)
    if not sys_text:
        return msgs
    keep = []
    for m in msgs:
        if m.get("role") == "assistant" and isinstance(m.get("content"), str) and not m.get("tool_calls"):
            paras = [norm(p) for p in re.split(r"\n\s*\n", m["content"])]
            echoed = [p for p in paras if p and p in sys_text]
            rest = " ".join(p for p in paras if p and p not in sys_text)
            if echoed and len(rest) < 40:
                continue
        keep.append(m)
    msgs[:] = keep
    return msgs


def ollama_body(req, stream):
    """Native /api/chat body for an OpenAI-style request."""
    opts = {}
    if req.get("temperature") is not None:
        opts["temperature"] = float(req["temperature"])
    if req.get("max_tokens"):
        opts["num_predict"] = int(req["max_tokens"])
    if OLLAMA_NUM_CTX:
        opts["num_ctx"] = OLLAMA_NUM_CTX
    msgs = [{"role": m.get("role", "user"), "content": m.get("content") if isinstance(m.get("content"), str)
             else text_of({"content": m.get("content")})} for m in (req.get("messages") or []) if isinstance(m, dict)]
    body = {"model": req.get("model") or OLLAMA_WARM_MODEL, "messages": msgs, "stream": bool(stream),
            "think": OLLAMA_THINK, "keep_alive": OLLAMA_KEEP_ALIVE}
    if opts:
        body["options"] = opts
    return body


def warm_ollama():
    """Load the VIREÁX model at start-up so the first message doesn't wait for it."""
    if not OLLAMA_WARM_MODEL or not upstream_is_ollama():
        return
    body = {"model": OLLAMA_WARM_MODEL, "messages": [], "keep_alive": OLLAMA_KEEP_ALIVE}
    if OLLAMA_NUM_CTX:
        body["options"] = {"num_ctx": OLLAMA_NUM_CTX}
    t0 = time.time()
    try:
        r = urllib.request.Request(UPSTREAM + "/api/chat", data=json.dumps(body).encode(),
                                   headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(r, timeout=600).read()
        print(f"  ollama:        {OLLAMA_WARM_MODEL} loaded in {time.time() - t0:.0f}s, kept for {OLLAMA_KEEP_ALIVE}, "
              f"thinking {'on' if OLLAMA_THINK else 'off'}")
    except Exception as e:
        print(f"  ollama:        couldn't preload {OLLAMA_WARM_MODEL}: {e}")


class Handler(BaseHTTPRequestHandler):
    server_version = "VireaxConsole/2.0"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s  %s\n" % (self.address_string(), fmt % args))

    # -- helpers
    def _send(self, code, body, ctype, extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json")

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def _authed(self, allow_bearer=False):
        tok = self.headers.get("X-Console-Token", "")
        if not tok and allow_bearer:
            auth = self.headers.get("Authorization", "")
            tok = auth[7:] if auth.startswith("Bearer ") else ""
        return bool(tok) and secrets.compare_digest(tok, CONFIG.token)

    def _deny(self):
        self._json(401, {"error": "Console token missing or wrong. Enter it under Settings → Chat "
                                  "(it's printed in the server's terminal when it starts)."})

    # -- routes
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        path = url.path
        if path in ("/", "/index.html"):
            return self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/manifest.json":
            return self._send(200, json.dumps(MANIFEST), "application/manifest+json")
        if path == "/icon.svg":
            return self._send(200, ICON, "image/svg+xml")
        if path == "/config":
            d = CONFIG.public()
            d["spend"] = LEDGER.spend()
            d["authed"] = self._authed()
            return self._json(200, d)
        if path == "/usage":
            return self._json(200, LEDGER.snapshot())
        if path == "/budget/check":
            q = urllib.parse.parse_qs(url.query)
            prov = provider_for((q.get("provider") or [""])[0], (q.get("model") or [""])[0])
            try:
                cost = float((q.get("cost") or ["0"])[0])
            except ValueError:
                cost = 0.0
            reason = budget_block(prov, cost)
            return self._json(200, {"allowed": reason is None, "reason": reason, "provider": prov})
        if path.startswith("/nexus/"):
            if not self._authed():
                return self._deny()
            q = urllib.parse.parse_qs(url.query)
            if path == "/nexus/status":
                return self._json(200, nexus.integration_status(AUDIT, ORCH, ROUTER, RESEARCH, REASON_STORE.settings(),
                                                                      lambda: REASON_STORE.memory_integrity(list(AUDIT.events))))
            if path == "/nexus/audit":
                try:
                    limit = int((q.get("limit") or ["50"])[0])
                except ValueError:
                    limit = 50
                return self._json(200, {"status": AUDIT.status(), "verify": AUDIT.verify(),
                                        "events": AUDIT.tail(limit, (q.get("run") or [None])[0])})
            return self._json(404, {"error": "unknown Nexus endpoint"})
        if path == "/reason/config":
            if not self._authed():
                return self._deny()
            return self._json(200, {"settings": REASON_STORE.settings(), "roles": reasoner.STAGES,
                                    "tool_roots": tool_roots(), "tool_shell": tools.SHELL_NAME,
                                    "router": {"url": ROUTER.url or None, "configured": ROUTER.configured,
                                               "health": ROUTER.health()},
                                    "data_classes": reasoner.DATA_CLASSES,
                                    "orchestration": {"url": ORCH.url or None, "configured": ORCH.configured,
                                                      "health": ORCH.health()}})
        if path == "/reason/memory":
            if not self._authed():
                return self._deny()
            return self._json(200, REASON_STORE.memory_view())
        if path == "/reason/memory/transactions":
            if not self._authed():
                return self._deny()
            return self._json(200, REASON_STORE.transactions_view(list(AUDIT.events)))
        if path == "/reason/bench":
            if not self._authed():
                return self._deny()
            return self._json(200, {"benchmarks": REASON_STORE.benchmarks()})
        if path == "/reason/export":
            if not self._authed():
                return self._deny()
            return self._send(200, json.dumps(REASON_STORE.export(), indent=1, ensure_ascii=False),
                              "application/json; charset=utf-8",
                              {"Content-Disposition": 'attachment; filename="vireax-memory.json"'})
        if path.startswith("/research"):
            if not self._authed():
                return self._deny()
            q = urllib.parse.parse_qs(url.query)
            tid = (q.get("id") or [""])[0]
            try:
                if path == "/research":
                    return self._json(200, {"tasks": RESEARCH.summary(), "statuses": research.STATUSES,
                                            "status_names": research.STATUS_NAMES,
                                            "evidence_kinds": research.EVIDENCE_KINDS,
                                            "evidence_names": research.EVIDENCE_NAMES,
                                            "seeds": sorted(x.stem for x in research.SEED_DIR.glob("*.json"))})
                if path == "/research/task":
                    return self._json(200, RESEARCH.task(tid))
                if path == "/research/report":
                    text = RESEARCH.report(tid)
                    extra = ({"Content-Disposition": f'attachment; filename="{tid}-report.md"'}
                             if (q.get("download") or [""])[0] == "1" else None)
                    return self._send(200, text.encode("utf-8"), "text/markdown; charset=utf-8", extra)
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'")})
        if path == "/healthz":
            return self._json(200, {"ok": True, "upstream": UPSTREAM})
        if path.startswith("/api/"):
            if not self._authed():
                return self._deny()
            return self._proxy_upstream("GET", None, {})
        self._send(404, "Not found", "text/plain")

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/config":
            if not self._authed():
                return self._deny()
            try:
                CONFIG.update(json.loads(self._body() or b"{}"))
            except Exception as e:
                return self._json(400, {"error": f"Couldn't save: {e}"})
            d = CONFIG.public()
            d["spend"] = LEDGER.spend()
            d["authed"] = True
            return self._json(200, d)
        m = re.fullmatch(r"/providers/(\w+)/test", path)
        if m:
            if not self._authed():
                return self._deny()
            return self._json(200, test_provider(m.group(1)))
        if path == "/usage/ingest":
            if not self._authed(allow_bearer=True):
                return self._deny()
            try:
                items = json.loads(self._body() or b"null")
                items = items if isinstance(items, list) else [items]
                cost = 0.0
                for it in items:
                    prov = provider_for(it.get("provider"), it.get("model"))
                    cost += LEDGER.add(prov, it.get("model"), it.get("input_tokens", 0),
                                       it.get("output_tokens", 0), it.get("cached_tokens", 0))
                return self._json(200, {"recorded": len(items), "cost": round(cost, 6)})
            except Exception as e:
                return self._json(400, {"error": f"Expected JSON object or list: {e}"})
        if path in ("/reason/config", "/reason/memory", "/reason/bench"):
            if not self._authed():
                return self._deny()
            try:
                act = json.loads(self._body() or b"{}")
                if path == "/reason/config":
                    return self._json(200, {"settings": REASON_STORE.update_settings(act)})
                if path == "/reason/memory":
                    if act.get("action") == "resolve_recovery":   # the server supplies the audit log, never the client
                        act = {"action": "resolve_recovery", "approval_id": act.get("approval_id"),
                               "audit_events": list(AUDIT.events)}
                    else:
                        act.pop("audit_events", None)
                    return self._json(200, REASON_STORE.memory_action(act, audit=audit_memory, member_id=ACTOR_ID))
                return self._json(200, {"benchmarks": REASON_STORE.bench_action(act)})
            except memtx.TransactionError as e:
                return self._json(409, {"error": f"Not saved: the memory transaction was refused ({e.code}).",
                                        "transaction": e.code})
            except nexus.AuditError as e:
                return self._json(503, {"error": f"Not saved: the audit log couldn't record this change ({e.code}). "
                                                 "Memory changes need an audit record. Check GET /nexus/audit.",
                                        "audit": e.code})
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'")})
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": str(e)})
        if path == "/research":
            if not self._authed():
                return self._deny()
            try:
                return self._json(200, RESEARCH.act(json.loads(self._body() or b"{}")))
            except KeyError as e:
                return self._json(404, {"error": str(e).strip("'")})
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": str(e)})
        if path == "/usage/reset":
            if not self._authed(allow_bearer=True):
                return self._deny()
            LEDGER.reset()
            return self._json(200, LEDGER.snapshot())
        if path.startswith("/api/"):
            if not self._authed():
                return self._deny()
            return self._gateway()
        self._send(404, "Not found", "text/plain")

    # -- chat gateway
    def _gateway(self):
        act = re.match(r"^/api/(?:v1/)?actions/([A-Za-z0-9_]+)$", self.path.split("?")[0])
        if act:
            return self._resolve_action(act.group(1))
        body = self._body()
        try:
            req = json.loads(body) if body else {}
        except Exception:
            req = {}
        model = str(req.get("model") or "")
        if model.lower() == reasoner.MODEL_ID:
            return self._reason(req)
        if model.lower() == fast.MODEL_ID:
            return self._fast(req)
        provider = provider_for(None, model)
        row = CONFIG.provider(provider) if provider != "other" else None
        direct = bool(row and row["key"])
        max_out = int(req.get("max_tokens") or CONFIG.data["global"]["max_output"])

        est_cost = CONFIG.cost(provider, model, estimate_tokens(req), max_out) if provider != "other" else 0.0
        reason = budget_block(provider, est_cost)
        if reason:
            return self._json(429, {"error": reason})
        if provider != "other" and CONFIG.data["global"].get("router_only", True):
            # Civilisation.One rule: provider calls go through the MKONE router, not straight to the provider.
            return self._routed_provider(req, provider, model, est_cost, max_out)
        if not direct:   # VIREÁX, or a provider model with no key stored here
            n = 0
            if REASON_STORE.settings().get("memory_in_chat", True) and isinstance(req.get("messages"), list):
                req, n = reasoner.with_memory(req, REASON_STORE.approved_memory())
                body = json.dumps(req, ensure_ascii=False).encode()
            if upstream_is_ollama():
                st = REASON_STORE.settings()
                roots = tool_roots() if st.get("tools_enabled", True) else []
                if roots:
                    return self._ollama_agent(req, roots, {"X-VX-Memory": str(n)})
                return self._ollama_chat(req, {"X-VX-Memory": str(n)})
            return self._proxy_upstream("POST", body, req, {"X-VX-Memory": str(n)})

        url, out_body, headers = provider_request(provider, req, max_out)
        meter = Meter(req, provider)
        r = urllib.request.Request(url, data=json.dumps(out_body).encode(), headers=headers, method="POST")
        try:
            resp = urllib.request.urlopen(r, timeout=300)
        except urllib.error.HTTPError as e:
            detail = e.read()[:600].decode("utf-8", "replace")
            try:
                j = json.loads(detail)
                detail = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else j.get("error") or detail
            except Exception:
                pass
            return self._json(e.code, {"error": f"{NAMES[provider]} returned HTTP {e.code}: {detail}"})
        except Exception as e:
            return self._json(502, {"error": f"Couldn't reach {NAMES[provider]}: {e}"})

        ctype = resp.headers.get("Content-Type", "")
        try:
            if "event-stream" in ctype:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                self.send_header("X-Provider", provider)
                self.end_headers()
                for line in resp:
                    s = line.decode("utf-8", "replace").strip()
                    if not s.startswith("data:"):
                        if provider != "anthropic":
                            self.wfile.write(line)
                            self.wfile.flush()
                        continue
                    payload = s[5:].strip()
                    obj = None
                    if payload.startswith("{"):
                        try:
                            obj = json.loads(payload)
                            meter.feed(obj)
                        except Exception:
                            obj = None
                    if provider == "anthropic":
                        if obj and obj.get("type") == "content_block_delta":
                            txt = (obj.get("delta") or {}).get("text")
                            if txt:
                                chunk = {"choices": [{"delta": {"content": txt}}]}
                                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                                self.wfile.flush()
                        elif obj and obj.get("type") == "error":
                            msg = (obj.get("error") or {}).get("message", "stream error")
                            self.wfile.write(f"data: {json.dumps({'error': msg})}\n\n".encode())
                    else:
                        self.wfile.write(line)
                        self.wfile.flush()
                if provider == "anthropic":
                    self.wfile.write(b"data: [DONE]\n\n")
                    self.wfile.flush()
            else:
                data = resp.read()
                try:
                    obj = json.loads(data)
                    meter.feed(obj)
                except Exception:
                    obj = None
                if provider == "anthropic" and isinstance(obj, dict):
                    obj = {"model": obj.get("model"), "provider": provider,
                           "choices": [{"message": {"role": "assistant", "content": text_of(obj)}}],
                           "usage": obj.get("usage")}
                    data = json.dumps(obj).encode()
                self._send(200, data, "application/json", {"X-Provider": provider})
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            resp.close()
            try:
                meter.commit()
            except Exception as e:
                sys.stderr.write(f"usage ledger error: {e}\n")

    def _reason(self, req):
        """Forward to the orchestration service; every model call there goes through the router."""
        msgs = req.get("messages") or []
        settings = REASON_STORE.settings()
        stream = bool(req.get("stream"))
        budget = float(settings.get("run_budget_usd", 0.5))
        # The Console's own spending controls still apply: refuse a run that could exceed them.
        # The client may name the run (vx_request_id) so a retried request can't run and spend twice.
        client_id = str(req.get("vx_request_id") or "")
        if client_id and not RUN_ID_RE.match(client_id):
            return self._json(400, {"error": "vx_request_id may use letters, digits and . : _ - (1–100 characters)"})
        reason = budget_block("other", budget)   # global limits; the router enforces per-provider ones
        if reason:
            audit_try("nexus.run.denied", {"reason": "budget", "detail": reason[:300]}, client_id or None)
            return self._json(429, {"error": reason}) if not stream else self._sse_start() or self._sse_end({"error": reason})
        task_id = str(req.get("vx_research") or "")
        if task_id and not RESEARCH.exists(task_id):
            audit_try("nexus.run.denied", {"reason": "research_task_missing", "research_task": task_id[:100]}, client_id or None)
            return self._json(404, {"error": "That research task no longer exists. Pick another under Settings → Research."})
        try:
            request, notes = reasoner.build_request(msgs, settings, REASON_STORE.approved_memory(), ACTOR_ID)
        except Exception as e:
            audit_try("nexus.run.denied", {"reason": "invalid_request", "detail": str(e)[:300]}, client_id or None)
            return self._json(400, {"error": f"Couldn't build the reasoning request: {e}"})
        if client_id:
            request["run_id"] = "console_" + client_id
        run_id = request["run_id"]
        if not AUDIT.claim_run(run_id):
            return self._json(409, {"error": f"Run {client_id or run_id} was already submitted. Its record is under "
                                             f"GET /nexus/audit?run={run_id}.", "run_id": run_id})
        # No run without a durable record that it was asked for: refuse if the audit log can't take it.
        question = next((m.get("content") for m in reversed(msgs) if m.get("role") == "user"), "")
        try:
            requested = AUDIT.append("nexus.run.requested", {
                "data_class": request.get("data_classification"),
                "question_sha256": nexus.content_hash(question),
                "messages": len(request.get("conversation") or []),
                "approved_memory_refs": [m["ref"] for m in request.get("approved_memory") or []],
                "research_task": task_id or None,
                "budget": request.get("budget"),
                "role_models": (request.get("options") or {}).get("role_models") or {},
            }, actor_id=ACTOR_ID, transaction_id=run_id)
        except nexus.AuditError as e:
            AUDIT.release_run(run_id)
            return self._json(503, {"error": f"Not run: the audit log couldn't record the request ({e.code}). "
                                             "Check GET /nexus/audit.", "audit": e.code})
        if task_id:
            # Research Mode is read-only: the task's question and current claims go in as context; nothing runs.
            ctx = RESEARCH.context_for(task_id)
            request["user_instructions"] = (request.get("user_instructions", "") + "\n\n" + ctx).strip()
        if stream:
            self._sse_start()

        seen = {}

        def emit(ev):
            if not (stream and ev.get("type") == "stage"):
                return
            out = reasoner.stage_event(ev)
            # Orchestration reports a role's call and its validated output separately; the app keeps one event per stage.
            if out["status"] == "done":
                out = dict(seen.get(out["stage"], {}), **out)
                seen[out["stage"]] = out
            self.wfile.write(f"data: {json.dumps({'vx_event': out}, ensure_ascii=False)}\n\n".encode())
            self.wfile.flush()

        try:
            result = ORCH.run(request, emit, timeout=int(settings.get("run_timeout_s", 180)) + 30)
        except (BrokenPipeError, ConnectionResetError):
            audit_try("nexus.run.failed", {"reason": "client_disconnected"}, run_id)
            return
        except reasoner.OrchestrationError as e:
            audit_try("nexus.run.failed", {"reason": "orchestration_error", "detail": str(e)[:300]}, run_id)
            return self._sse_end({"error": str(e)}) if stream else self._json(502, {"error": str(e)})
        except Exception as e:   # malformed stream, timeout inside the reader …
            audit_try("nexus.run.failed", {"reason": "error", "detail": f"{type(e).__name__}: {e}"[:300]}, run_id)
            msg = f"Reasoning run failed: {type(e).__name__}: {e}"
            return self._sse_end({"error": msg}) if stream else self._json(502, {"error": msg})

        # Record each routed call in the Console's ledger so its budgets see the spend.
        for c in reasoner.as_list(result.get("calls")):
            model = str(c.get("model_id") or "")
            if not model or c.get("outcome") == "denied":
                continue
            inp, out = c.get("input_tokens"), c.get("output_tokens")
            known = isinstance(inp, int) and isinstance(out, int)
            try:
                LEDGER.add(provider_for(None, model), model.split("/")[-1], inp if known else 0, out if known else 0,
                           estimated=not known)
            except Exception as e:
                sys.stderr.write(f"ledger error: {e}\n")

        if result.get("outcome") != "completed" or not result.get("answer"):
            err = result.get("error") or {}
            msg = f"Reasoning run {result.get('outcome', 'failed')}: {err.get('message') or err.get('code') or 'no answer'}"
            if err.get("code") == "NO_ELIGIBLE_MODEL":
                msg += " — the router has no model it may use for this request. Check the router's provider keys and policy."
            audit_try("nexus.run.failed", dict(nexus.run_summary(result), reason="not_completed"), run_id)
            return self._sse_end({"error": msg}) if stream else self._json(502, {"error": msg, "result": result})

        proposals = REASON_STORE.propose(result.get("memory_proposals"), source=(result.get("task") or {}).get("claim", "")[:120],
                                         audit=audit_memory)
        trace = reasoner.trace_from(result, proposals, notes)
        done = audit_try("nexus.run.completed", nexus.run_summary(result), run_id)
        # The answer is advisory and already paid for, so it is returned either way; the trace says
        # plainly whether its completion record exists.
        trace["audit"] = {"run_id": run_id, "requested": requested["id"],
                          "completed": done["id"] if done else None,
                          "head": done["hash"] if done else None,
                          "status": nexus.PASS if done else nexus.FAIL}
        if task_id:
            try:
                run = RESEARCH.record_reason_run(task_id, question, result)
                trace["research"] = {"task": task_id, "run": run["id"]}
            except KeyError:
                trace["research"] = {"task": task_id, "error": "task was deleted during the run; not recorded"}
        if not stream:
            return self._json(200, {"model": reasoner.MODEL_ID, "provider": "vireax-reason",
                                    "choices": [{"message": {"role": "assistant", "content": result["answer"]}}],
                                    "vireax_trace": dict(trace, stages=[reasoner.verify_event(result)])})
        try:
            self.wfile.write(f"data: {json.dumps({'vx_event': reasoner.verify_event(result)}, ensure_ascii=False)}\n\n".encode())
            text = result["answer"]
            for i in range(0, len(text), 240):
                chunk = {"choices": [{"delta": {"content": text[i:i + 240]}}]}
                self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode())
            self._sse_end({"vx_event": dict(trace, stage="done", status="done")})
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _sse_start(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("X-Provider", "vireax-reason")
        self.end_headers()

    def _sse_end(self, obj):
        try:
            self.wfile.write(f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    # -- fast VIREÁX: one routed call through the MKONE router
    def _fast(self, req):
        stream = bool(req.get("stream"))
        settings = REASON_STORE.settings()

        def fail(code, msg):
            if stream:
                self._sse_open({})
                return self._sse_end({"error": msg})
            return self._json(code, {"error": msg})

        if not ROUTER.configured:
            return fail(503, "Fast VIREÁX needs the MKONE router. Start civ-intelligence-layer "
                             "(scripts\\start-windows.ps1), then restart the Console so it picks up ROUTER_TOKEN.")
        budget = float(settings.get("fast_budget_usd", 0.10))
        reason = budget_block("other", budget)   # the Console's global limits; the router enforces its own
        if reason:
            return fail(429, reason)
        max_out = int(req.get("max_tokens") or CONFIG.data["global"]["max_output"])
        try:
            request, n_mem, notes = fast.build_request(req.get("messages"), REASON_STORE.approved_memory()
                                                       if settings.get("memory_in_chat", True) else [],
                                                       settings, ACTOR_ID, max_out)
        except ValueError as e:
            return fail(400, str(e))
        return self._router_reply(request, stream, n_mem, notes)

    def _router_reply(self, request, stream, n_mem, notes):
        """Send one c1.router.v1 request, meter it, and answer in the chat format the app reads."""
        def fail(code, msg):
            if stream:
                self._sse_open({})
                return self._sse_end({"error": msg})
            return self._json(code, {"error": msg})

        try:
            out = ROUTER.route(request)
        except fast.RouterError as e:
            return fail(502, str(e))
        rec = out.get("receipt") or {}
        model = rec.get("selected_model_id") or ""
        usage = rec.get("usage") or {}
        inp, outp = usage.get("input_tokens"), usage.get("output_tokens")
        if model and isinstance(inp, int) and isinstance(outp, int):
            try:
                LEDGER.add(provider_for(None, model), model.split("/")[-1], inp, outp)
            except Exception as e:
                sys.stderr.write(f"ledger error: {e}\n")
        text = ((out.get("output") or {}).get("text") or "") if out.get("outcome") == "completed" else ""
        if not text:
            return fail(502, fast.explain_failure(out))
        hdrs = {"X-VX-Memory": str(n_mem), "X-VX-Model": model, "X-VX-Receipt": str(rec.get("receipt_ref") or "")}
        if notes:
            hdrs["X-VX-Note"] = "; ".join(notes)
        if not stream:
            return self._json(200, {"model": model, "provider": "mkone-router",
                                    "choices": [{"message": {"role": "assistant", "content": text}}],
                                    "usage": {"prompt_tokens": inp, "completion_tokens": outp},
                                    "receipt": rec.get("receipt_ref")})
        self._sse_open(hdrs)
        try:
            for i in range(0, len(text), 240):
                self._sse_text(text[i:i + 240])
        except (BrokenPipeError, ConnectionResetError):
            return
        self._sse_end({"choices": [{"delta": {}, "finish_reason": "stop"}],
                       "usage": {"prompt_tokens": inp, "completion_tokens": outp}})

    # -- a provider's model, sent through the MKONE router instead of straight to the provider
    def _routed_provider(self, req, provider, model, est_cost, max_out):
        stream = bool(req.get("stream"))
        if not ROUTER.configured:
            msg = (f"{NAMES[provider]} chats go through the MKONE router (civ-intelligence-layer), and the Console "
                   "isn't connected to it. Start the router and set ROUTER_TOKEN, or turn off "
                   "\"Send provider chats through the MKONE router\" under Settings → Providers.")
            if stream:
                self._sse_open({})
                return self._sse_end({"error": msg})
            return self._json(503, {"error": msg})
        cap = CONFIG.data["global"].get("request_limit")
        max_cost = max(0.05, est_cost * 2)
        if cap:
            max_cost = min(max_cost, float(cap))
        settings = REASON_STORE.settings()
        try:
            request = fast.build_direct_request(req.get("messages"), ACTOR_ID, max_out, provider, model,
                                                settings.get("data_class", "internal"), max_cost)
        except ValueError as e:
            if stream:
                self._sse_open({})
                return self._sse_end({"error": str(e)})
            return self._json(400, {"error": str(e)})
        return self._router_reply(request, stream, 0, ["routed through the MKONE router"])

    # -- VIREÁX with the run_command tool (local Ollama)
    def _ollama_agent(self, req, roots, extra_headers):
        body = ollama_body(req, True)
        msgs = body["messages"]
        extra = tools.system_text(roots)
        if msgs and msgs[0].get("role") == "system":
            msgs[0]["content"] = (msgs[0]["content"] or "").rstrip() + "\n\n" + extra
        else:
            msgs.insert(0, {"role": "system", "content": extra})
        keep_model_system(msgs, body["model"])
        drop_echoed_replies(msgs, ollama_model_system(body["model"]))
        state ={"model": body["model"], "messages": msgs, "options": body.get("options"), "roots": roots}
        self._sse_open(extra_headers)
        self._agent_loop(state)

    def _resolve_action(self, aid):
        try:
            data = json.loads(self._body() or b"{}")
        except Exception:
            data = {}
        decision = data.get("decision")
        if decision not in ("run", "deny"):
            return self._json(400, {"error": "decision must be run or deny"})
        state = PENDING.take(aid)
        if not state:
            return self._json(404, {"error": "This action expired or was already handled. Ask VIREÁX again."})
        call = state.pop("call")
        self._sse_open({})
        if decision == "run":
            res = tools.run(call["command"], call["cwd"])
            sys.stderr.write(f"approved command (exit {res['exit']}): {call['command']!r} in {call['cwd']}\n")
            self._sse_text(f"`▸ {_shown(call['command'])}` · approved · exit {res['exit']}\n\n")
            state["messages"].append({"role": "tool", "tool_name": "run_command",
                                      "content": tools.tool_message(call["command"], res)})
        else:
            self._sse_text(f"`▸ {_shown(call['command'])}` · declined\n\n")
            state["messages"].append({"role": "tool", "tool_name": "run_command",
                                      "content": "The user declined to run this command. Don't run it another way; "
                                                 "say what you would have needed it for, or continue without it."})
        self._agent_loop(state)

    def _sse_open(self, extra_headers):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()

    def _sse_obj(self, obj):
        self.wfile.write(f"data: {json.dumps(obj, ensure_ascii=False)}\n\n".encode())
        self.wfile.flush()

    def _sse_text(self, txt):
        self._sse_obj({"choices": [{"delta": {"content": txt}}]})

    def _agent_loop(self, state):
        """Model turns with the tool until the model answers, a change needs approval, or MAX_STEPS."""
        msgs, roots, model = state["messages"], state["roots"], state["model"]
        use_tools, inp_total, out_total = not state.get("no_tools"), 0, 0
        try:
            for step in range(tools.MAX_STEPS):
                body = {"model": model, "messages": msgs, "stream": True, "think": OLLAMA_THINK,
                        "keep_alive": OLLAMA_KEEP_ALIVE}
                if use_tools:
                    body["tools"] = [tools.TOOL_SPEC]
                if state.get("options"):
                    body["options"] = state["options"]
                r = urllib.request.Request(UPSTREAM + "/api/chat", data=json.dumps(body).encode(),
                                           headers={"Content-Type": "application/json"}, method="POST")
                try:
                    resp = urllib.request.urlopen(r, timeout=600)
                except urllib.error.HTTPError as e:
                    detail = e.read()[:600].decode("utf-8", "replace")
                    try:
                        detail = json.loads(detail).get("error") or detail
                    except Exception:
                        pass
                    if use_tools and "tool" in str(detail).lower():
                        use_tools, state["no_tools"] = False, True
                        self._sse_text(f"*({model} can't use tools in Ollama, so it can't run commands. "
                                       "Answering without them.)*\n\n")
                        continue
                    return self._sse_obj({"error": f"Ollama returned HTTP {e.code}: {detail}"})
                except Exception as e:
                    return self._sse_obj({"error": f"VIREÁX (Ollama) isn't answering at {UPSTREAM}: {e}"})
                text, calls = "", []
                with resp:
                    for line in resp:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        if obj.get("error"):
                            return self._sse_obj({"error": obj["error"]})
                        m = obj.get("message") or {}
                        if m.get("content"):
                            text += m["content"]
                            self._sse_text(m["content"])
                        if m.get("tool_calls"):
                            calls += m["tool_calls"]
                        if obj.get("done"):
                            u = usage_of(obj)
                            if u:
                                inp_total, out_total = inp_total + u[0], out_total + u[1]
                            break
                turn = {"role": "assistant", "content": text}
                if calls:
                    turn["tool_calls"] = calls
                msgs.append(turn)
                if not calls:
                    return
                if text and not text.endswith("\n"):
                    self._sse_text("\n\n")
                for call in calls:
                    fn = call.get("function") or {}
                    args = fn.get("arguments") or {}
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except Exception:
                            args = {"command": args}
                    if fn.get("name") != "run_command":
                        msgs.append({"role": "tool", "tool_name": str(fn.get("name")),
                                     "content": "Unknown tool. The only tool is run_command."})
                        continue
                    cmd = str(args.get("command") or "").strip()
                    asked = args.get("cwd")
                    cwd = tools.resolve_cwd(asked, roots)
                    if cwd is None:
                        p = os.path.expanduser(str(asked or ""))
                        if not asked or not os.path.isdir(p):
                            msgs.append({"role": "tool", "tool_name": "run_command",
                                         "content": f"No such folder: {asked}. Project folders: {', '.join(roots)}"})
                            continue
                    ok, why = tools.classify(cmd, cwd, roots)
                    if ok:
                        res = tools.run(cmd, cwd)
                        self._sse_text(f"`▸ {_shown(cmd)}` · exit {res['exit']}\n\n")
                        msgs.append({"role": "tool", "tool_name": "run_command",
                                     "content": tools.tool_message(cmd, res)})
                        continue
                    where = cwd or str(Path(os.path.expanduser(str(asked))).resolve())
                    aid = PENDING.add({"model": model, "messages": msgs, "options": state.get("options"),
                                       "roots": roots, "no_tools": not use_tools,
                                       "call": {"command": cmd, "cwd": where}})
                    self._sse_obj({"vx_action": {"id": aid, "command": cmd, "cwd": where, "why": why,
                                                 "reason": str(args.get("reason") or "")[:300]}})
                    return
            self._sse_text(f"\n\n*(Stopped after {tools.MAX_STEPS} steps. Ask me to continue.)*")
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            try:
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ValueError):
                pass
            if inp_total or out_total:
                try:
                    LEDGER.add("other", model, inp_total, out_total)
                except Exception as e:
                    sys.stderr.write(f"usage ledger error: {e}\n")

    def _ollama_chat(self, req, extra_headers):
        """Chat with a local Ollama model through its native API, answered in OpenAI format."""
        stream = bool(req.get("stream"))
        body = ollama_body(req, stream)
        keep_model_system(body["messages"], body["model"])
        drop_echoed_replies(body["messages"], ollama_model_system(body["model"]))
        r = urllib.request.Request(UPSTREAM + "/api/chat", data=json.dumps(body).encode(),
                                   headers={"Content-Type": "application/json"}, method="POST")
        try:
            resp = urllib.request.urlopen(r, timeout=600)
        except urllib.error.HTTPError as e:
            detail = e.read()[:600].decode("utf-8", "replace")
            try:
                detail = json.loads(detail).get("error") or detail
            except Exception:
                pass
            return self._json(e.code, {"error": f"Ollama returned HTTP {e.code}: {detail}"})
        except Exception as e:
            return self._json(502, {"error": f"VIREÁX (Ollama) isn't answering at {UPSTREAM}: {e}"})
        meter = Meter(req, "other")
        model = body["model"]
        try:
            if stream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                for k, v in extra_headers.items():
                    self.send_header(k, v)
                self.end_headers()
                for line in resp:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    if obj.get("error"):
                        self.wfile.write(f"data: {json.dumps({'error': obj['error']})}\n\n".encode())
                        break
                    txt = (obj.get("message") or {}).get("content") or ""
                    if txt:
                        chunk = {"model": model, "choices": [{"delta": {"content": txt}}]}
                        self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode())
                        self.wfile.flush()
                    if obj.get("done"):
                        meter.feed(obj)
                        u = usage_of(obj)
                        if u:
                            fin = {"model": model, "choices": [{"delta": {}, "finish_reason": obj.get("done_reason") or "stop"}],
                                   "usage": {"prompt_tokens": u[0], "completion_tokens": u[1]}}
                            self.wfile.write(f"data: {json.dumps(fin)}\n\n".encode())
                        break
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            else:
                obj = json.loads(resp.read() or b"{}")
                meter.feed(obj)
                u = usage_of(obj) or (0, 0, 0)
                out = {"model": model, "provider": "ollama",
                       "choices": [{"message": {"role": "assistant", "content": (obj.get("message") or {}).get("content") or ""},
                                    "finish_reason": obj.get("done_reason") or "stop"}],
                       "usage": {"prompt_tokens": u[0], "completion_tokens": u[1]}}
                self._send(200, json.dumps(out, ensure_ascii=False).encode(), "application/json", extra_headers)
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            resp.close()
            try:
                meter.commit()
            except Exception as e:
                sys.stderr.write(f"usage ledger error: {e}\n")

    def _proxy_upstream(self, method, body, req_json, extra_headers=None):
        target = UPSTREAM + self.path[len("/api"):]
        headers = {"Content-Type": self.headers.get("Content-Type", "application/json"),
                   "Accept": self.headers.get("Accept", "*/*")}
        auth = self.headers.get("Authorization")
        if UPSTREAM_KEY:
            headers["Authorization"] = "Bearer " + UPSTREAM_KEY
        elif auth:
            headers["Authorization"] = auth
        r = urllib.request.Request(target, data=body or None, headers=headers, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=300)
        except urllib.error.HTTPError as e:
            resp = e
        except Exception as e:
            return self._json(502, {"error": f"VIREÁX isn't answering at {UPSTREAM}: {e}"})

        status = resp.status if hasattr(resp, "status") else resp.code
        ctype = resp.headers.get("Content-Type", "")
        meter = Meter(req_json, resp.headers.get("X-Provider")) if method == "POST" and status < 400 else None
        try:
            self.send_response(status)
            for k, v in resp.headers.items():
                if k.lower() not in HOP_BY_HOP:
                    self.send_header(k, v)
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if "event-stream" in ctype or "ndjson" in ctype or "jsonl" in ctype:
                for line in resp:
                    self.wfile.write(line)
                    self.wfile.flush()
                    if meter:
                        s = line.decode("utf-8", "replace").strip()
                        if s.startswith("data:"):
                            s = s[5:].strip()
                        if s.startswith("{"):
                            try:
                                meter.feed(json.loads(s))
                            except Exception:
                                pass
            else:
                data = resp.read()
                self.wfile.write(data)
                if meter and "json" in ctype:
                    try:
                        meter.feed(json.loads(data))
                    except Exception:
                        pass
        except (BrokenPipeError, ConnectionResetError):
            pass
        finally:
            resp.close()
            if meter:
                try:
                    meter.commit()
                except Exception as e:
                    sys.stderr.write(f"usage ledger error: {e}\n")


class ConsoleServer(ThreadingHTTPServer):
    # Python sets SO_REUSEADDR, which on Windows lets two programs share one port silently:
    # local requests reach one, Tailscale requests the other. Refuse to share instead.
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


if __name__ == "__main__":
    try:
        srv = ConsoleServer((BIND, PORT), Handler)
    except OSError as e:
        print(f"Can't use port {PORT}: another program is already using it ({e}).\n"
              f"Find it with:  netstat -ano | findstr :{PORT}\n"
              f"Or start the console on another port, e.g. PORT=8787.", file=sys.stderr)
        sys.exit(2)
    keys = [NAMES[p] for p in PROVIDERS if CONFIG.provider(p)["key"]]
    print(f"VIREÁX Console on http://{BIND}:{PORT}  →  VIREÁX at {UPSTREAM}")
    print(f"  data:          {DATA}")
    print(f"  fast:          model \"{fast.MODEL_ID}\" → "
          + (f"MKONE router at {ROUTER.url}" if ROUTER.configured else "not connected (set ROUTER_TOKEN)"))
    print(f"  reasoner:      model \"{reasoner.MODEL_ID}\" → "
          + (f"orchestration at {ORCH.url}" if ORCH.configured else "not connected (set ORCH_URL and ORCH_TOKEN)"))
    st = AUDIT.status()
    print(f"  audit:         {AUDIT_FILE} — {st['events']} event(s), "
          + ("chain verified" if st["status"] == nexus.PASS
             else f"FAILED ({st['reason']}): reasoning runs and memory changes are refused until it is repaired"))
    if st["checkpoint_colocated"]:
        print("                 checkpoint is next to the log; set AUDIT_CHECKPOINT to separate storage")
    print(f"  provider keys: {', '.join(keys) if keys else 'none yet (add them in the app)'}")
    if os.environ.get("ADMIN_TOKEN") or os.environ.get("USAGE_TOKEN"):
        print("  console token: from environment")
    else:
        print(f"  console token: {CONFIG.token}   ← enter this in the app under Settings")
    threading.Thread(target=warm_ollama, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
