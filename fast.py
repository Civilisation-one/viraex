"""Fast VIREÁX: one call per message through the MKONE router (civ-intelligence-layer).

The Console never calls a provider for this. It sends a c1.router.v1 request to the router,
which picks the model under its policy, enforces data-class rules and budgets, and returns a
receipt. Model output is advisory text only: no tools, no commands.
"""
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

MODEL_ID = "vireax-fast"
PURPOSE = "vireax.chat"
DEFAULT_MODEL = "anthropic/claude-sonnet-5-5"
HISTORY_CHARS = 24_000   # most recent conversation kept in the routed request

_SPEC = Path(__file__).resolve().parent / "vireax_spec.md"


def system_prompt():
    try:
        spec = _SPEC.read_text(encoding="utf-8").strip()
    except OSError:
        spec = "You are VIREÁX, a personal reasoning agent."
    return (spec + "\n\nThis is a live chat. Answer simple messages briefly in plain prose. Use the "
            "complex-analysis format only when the question really needs it. You can't run commands, "
            "browse or change anything; say so if asked, and don't pretend you did.")


def transcript(messages):
    """(developer text from client system messages, user text with recent history)."""
    sys_parts, turns = [], []
    for m in messages or []:
        if not isinstance(m, dict) or not isinstance(m.get("content"), str):
            continue
        if m.get("role") == "system":
            sys_parts.append(m["content"])
        elif m.get("role") in ("user", "assistant"):
            turns.append((m["role"], m["content"].strip()))
    if not turns or turns[-1][0] != "user":
        raise ValueError("the last message must be from the user")
    latest = turns.pop()[1]
    lines, used = [], 0
    for role, text in reversed(turns):
        line = f"{'User' if role == 'user' else 'VIREÁX'}: {text}"
        if used + len(line) > HISTORY_CHARS:
            break
        lines.append(line)
        used += len(line)
    lines.reverse()
    user = (("Conversation so far:\n" + "\n\n".join(lines) + "\n\nLatest message from the user:\n")
            if lines else "") + latest
    return "\n\n".join(sys_parts), user


def build_request(messages, memory, settings, actor_id, max_tokens):
    data_class = settings.get("data_class", "internal")
    developer, user = transcript(messages)
    req = {
        "schema_version": "c1.router.v1",
        "request_id": "vxf_" + uuid.uuid4().hex,
        "actor_id": actor_id,
        "purpose": PURPOSE,
        "data_classification": data_class,
        "input": {"system": system_prompt(), "user": user},
        "budget": {"max_tokens": int(max_tokens), "max_duration_ms": 90_000,
                   "max_cost_usd": float(settings.get("fast_budget_usd", 0.10)), "max_retries": 1},
    }
    if developer:
        req["input"]["developer"] = developer
    model = str(settings.get("fast_model") or "").strip()
    if model:
        req["route_hint"] = {"model_id": model}
    notes, sent = [], 0
    if memory:
        if data_class in ("personal", "restricted"):
            req["input"]["context"] = [{"ref": "console-memory:" + m["ref"], "source": "vireax-console",
                                        "data_classification": "personal", "text": m["text"]} for m in memory]
            sent = len(memory)
        else:
            notes.append("memory not sent: it is personal data and the data class is " + data_class)
    return req, sent, notes


DIRECT_PURPOSE = "console.provider_chat"


def build_direct_request(messages, actor_id, max_tokens, provider, model, data_class, max_cost_usd):
    """A chat the user addressed to one provider's model, as a routed request.

    The model is a route hint: the router may refuse it under its policy and says so in the receipt.
    No VIREÁX prompt and no memory are added — this is the user's direct chat with that model.
    """
    developer, user = transcript(messages)
    hint = model if "/" in str(model) else f"{provider}/{model}"
    req = {
        "schema_version": "c1.router.v1",
        "request_id": "vxd_" + uuid.uuid4().hex,
        "actor_id": actor_id,
        "purpose": DIRECT_PURPOSE,
        "data_classification": data_class or "internal",
        "input": {"system": developer or "Answer the user's latest message.", "user": user},
        "route_hint": {"model_id": hint},
        "budget": {"max_tokens": int(max_tokens), "max_duration_ms": 120_000,
                   "max_cost_usd": round(float(max_cost_usd), 4), "max_retries": 1},
    }
    return req


class RouterError(Exception):
    pass


class RouterClient:
    def __init__(self, url, token):
        self.url = (url or "").rstrip("/")
        self.token = token or ""

    @property
    def configured(self):
        return bool(self.url and self.token)

    def health(self):
        if not self.url:
            return {"ok": False, "error": "ROUTER_URL is not set"}
        try:
            with urllib.request.urlopen(self.url + "/healthz", timeout=5) as r:
                return json.loads(r.read() or b"{}")
        except Exception as e:
            return {"ok": False, "error": f"unreachable: {e}"}

    def route(self, request, timeout=120):
        r = urllib.request.Request(self.url + "/v1/route", data=json.dumps(request).encode(), method="POST",
                                   headers={"Content-Type": "application/json",
                                            "Authorization": "Bearer " + self.token})
        t0 = time.time()
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                out = json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                out = json.loads(e.read() or b"{}")
            except Exception:
                raise RouterError(f"the router returned HTTP {e.code}") from None
            if e.code == 401:
                raise RouterError("the router refused the token (check ROUTER_TOKEN)") from None
        except Exception as e:
            raise RouterError(f"the router isn't answering at {self.url}: {e}") from None
        out["_seconds"] = round(time.time() - t0, 1)
        return out


def explain_failure(out):
    """A readable reason for a routed call that didn't complete."""
    rec = out.get("receipt") or {}
    err = rec.get("error") or out.get("error") or {}
    code, msg = err.get("code", ""), err.get("message", "") or "no answer"
    text = f"The router didn't complete this ({code or out.get('outcome', 'failed')}): {msg}"
    rejected = rec.get("rejected_models") or []
    if code == "NO_ELIGIBLE_MODEL" and rejected:
        why = "; ".join(f"{r.get('model_id')}: {', '.join(r.get('reasons') or [])}" for r in rejected[:4])
        text += f". Rejected: {why}."
        if any("credential" in " ".join(r.get("reasons") or []).lower() for r in rejected):
            text += " Start the router with the provider's API key set."
    return text
