"""Nexus read-only vertical slice, end to end: phone request → Console → orchestration (stub) → audit receipt.

Covers the acceptance cases from docs/NEXUS_MISSING_ELEMENTS.md: completed runs, duplicate requests,
unavailable and malformed orchestration, invalid input, missing credentials, memory commits, and an
audit log that fails verification (everything that needs audit is then refused).
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import nexus  # noqa: E402

TOKEN = "test-console-token"
QUESTION = "PRIVATE-QUESTION: is the deviation real?"
ANSWER = "PRIVATE-ANSWER: not yet testable."


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Orch(BaseHTTPRequestHandler):
    mode = "ok"
    runs = []

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, json.dumps({"ok": True, "router": {"ok": True}}).encode())

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        if self.path != "/v1/vireax/run":
            return self._send(404, b"{}")
        Orch.runs.append(req)
        if Orch.mode == "http500":
            return self._send(500, json.dumps({"error": {"message": "router down"}}).encode())
        if Orch.mode == "no_done":
            return self._send(200, b'{"type":"stage","stage":"mirror","status":"done"}\nnot json\n', "application/x-ndjson")
        if Orch.mode == "denied":
            res = {"run_id": req["run_id"], "outcome": "denied", "answer": None, "calls": [],
                   "error": {"code": "NO_ELIGIBLE_MODEL", "message": "no model for restricted"}}
        else:
            res = {"run_id": req["run_id"], "outcome": "completed", "answer": ANSWER, "authority": "ADVISORY_ONLY",
                   "execution_performed": False,
                   "calls": [{"model_id": "anthropic/claude-opus-5-5", "stage": "mirror", "input_tokens": 100,
                              "output_tokens": 50, "charged_usd": 0.003, "receipt_ref": "rcpt_m", "outcome": "completed"},
                             {"model_id": "openai/gpt-6.1-sol", "stage": "critic", "input_tokens": 80,
                              "output_tokens": 40, "charged_usd": 0.001, "receipt_ref": "rcpt_c", "outcome": "completed"}],
                   "objection_ledger": [{"id": "O1", "text": "PRIVATE-OBJECTION", "status": "unresolved"}],
                   "verification": {"level": "model-review-only", "calculations": [], "not_verified": ["size"]},
                   "memory_proposals": [{"text": "PRIVATE-PROPOSAL", "why": "x"}],
                   "cost_usd": {"charged": 0.004}, "task": {"claim": "c"}}
        self._send(200, (json.dumps({"type": "done", "result": res}) + "\n").encode(), "application/x-ndjson")


def start_console(data_dir, orch_url, extra=None):
    port = free_port()
    env = dict(os.environ, DATA_DIR=data_dir, PORT=str(port), BIND="127.0.0.1", ADMIN_TOKEN=TOKEN,
               ROUTER_URL=orch_url, ROUTER_TOKEN="r", ORCH_URL=orch_url, ORCH_TOKEN="o",
               VIREAX_URL="http://127.0.0.1:9", VIREAX_BACKEND="openai", OLLAMA_WARM_MODEL="")
    env.update(extra or {})
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "serve.py")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=1)
            break
        except Exception:
            time.sleep(0.1)
    return proc, port


def call(port, method, path, body=None, token=TOKEN):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "X-Console-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def reason(port, request_id=None, data_class=None, content=QUESTION):
    body = {"model": "vireax-reason", "messages": [{"role": "user", "content": content}]}
    if request_id:
        body["vx_request_id"] = request_id
    return call(port, "POST", "/api/v1/chat/completions", body)


class NexusSlice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orch = ThreadingHTTPServer(("127.0.0.1", 0), Orch)
        threading.Thread(target=cls.orch.serve_forever, daemon=True).start()
        cls.orch_url = f"http://127.0.0.1:{cls.orch.server_address[1]}"
        cls.data = tempfile.TemporaryDirectory()
        cls.safe = tempfile.TemporaryDirectory()
        cls.checkpoint = os.path.join(cls.safe.name, "head.json")
        cls.proc, cls.port = start_console(cls.data.name, cls.orch_url, {"AUDIT_CHECKPOINT": cls.checkpoint})

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)
        cls.orch.shutdown()
        cls.data.cleanup()
        cls.safe.cleanup()

    def setUp(self):
        Orch.mode = "ok"
        Orch.runs.clear()

    def events(self, run=None):
        st, out = call(self.port, "GET", "/nexus/audit?limit=500" + (f"&run={run}" if run else ""))
        self.assertEqual(st, 200, out)
        return out

    def test_completed_run_has_correlated_receipt(self):
        st, out = reason(self.port, "req-complete-1")
        self.assertEqual(st, 200, out)
        audit = out["vireax_trace"]["audit"]
        self.assertEqual(audit["status"], nexus.PASS)
        self.assertEqual(audit["run_id"], "console_req-complete-1")
        self.assertEqual(Orch.runs[-1]["run_id"], "console_req-complete-1")   # same id reaches orchestration
        got = self.events("console_req-complete-1")
        self.assertTrue(got["verify"]["valid"], got["verify"])
        kinds = [e["eventType"] for e in got["events"]]
        self.assertEqual(kinds, ["nexus.run.requested", "nexus.run.completed"])
        req_ev, done_ev = got["events"]
        self.assertEqual(req_ev["payload"]["question_sha256"], nexus.content_hash(QUESTION))
        self.assertEqual([c["receipt_ref"] for c in done_ev["payload"]["calls"]], ["rcpt_m", "rcpt_c"])
        self.assertEqual(done_ev["payload"]["independence"], "multi_model")
        self.assertEqual(done_ev["payload"]["answer_sha256"], nexus.content_hash(ANSWER))
        self.assertEqual(done_ev["payload"]["authority"], "ADVISORY_ONLY")
        self.assertEqual(done_ev["hash"], audit["head"])

    def test_audit_file_holds_no_content(self):
        reason(self.port, "req-private-1")
        raw = Path(self.data.name, "audit.jsonl").read_text("utf-8")
        for secret in ("PRIVATE-QUESTION", "PRIVATE-ANSWER", "PRIVATE-OBJECTION", "PRIVATE-PROPOSAL", TOKEN):
            self.assertNotIn(secret, raw)

    def test_duplicate_request_runs_once(self):
        self.assertEqual(reason(self.port, "req-dup-1")[0], 200)
        st, out = reason(self.port, "req-dup-1")
        self.assertEqual(st, 409, out)
        self.assertEqual(len(Orch.runs), 1)

    def test_invalid_request_id_is_refused_before_anything_runs(self):
        st, _ = reason(self.port, "bad id with spaces")
        self.assertEqual(st, 400)
        self.assertEqual(Orch.runs, [])

    def test_orchestration_error_is_recorded_as_failed(self):
        Orch.mode = "http500"
        st, out = reason(self.port, "req-500-1")
        self.assertEqual(st, 502, out)
        kinds = [e["eventType"] for e in self.events("console_req-500-1")["events"]]
        self.assertEqual(kinds, ["nexus.run.requested", "nexus.run.failed"])

    def test_malformed_stream_is_recorded_as_failed(self):
        Orch.mode = "no_done"
        st, out = reason(self.port, "req-garbled-1")
        self.assertEqual(st, 502, out)
        ev = self.events("console_req-garbled-1")["events"]
        self.assertEqual(ev[-1]["eventType"], "nexus.run.failed")
        self.assertEqual(ev[-1]["payload"]["reason"], "orchestration_error")

    def test_router_denial_is_recorded_with_its_code(self):
        Orch.mode = "denied"
        st, out = reason(self.port, "req-denied-1")
        self.assertEqual(st, 502, out)
        ev = self.events("console_req-denied-1")["events"][-1]
        self.assertEqual(ev["eventType"], "nexus.run.failed")
        self.assertEqual(ev["payload"]["error"], "NO_ELIGIBLE_MODEL")

    def test_missing_research_task_is_a_recorded_denial(self):
        st, _ = call(self.port, "POST", "/api/v1/chat/completions",
                     {"model": "vireax-reason", "vx_research": "t_gone", "vx_request_id": "req-gone-1",
                      "messages": [{"role": "user", "content": "x"}]})
        self.assertEqual(st, 404)
        ev = self.events("req-gone-1")["events"]
        self.assertEqual([e["payload"]["reason"] for e in ev], ["research_task_missing"])
        self.assertEqual(Orch.runs, [])

    def test_memory_changes_are_audited_by_hash(self):
        st, view = call(self.port, "POST", "/reason/memory", {"action": "add", "text": "PRIVATE-MEMORY prefers SI units"})
        self.assertEqual(st, 200, view)
        mid = view["approved"][-1]["id"]
        st, _ = call(self.port, "POST", "/reason/memory", {"action": "delete", "id": mid,
                                                           "base": view["approved"][-1]["version"]})
        self.assertEqual(st, 200)
        ev = [e for e in self.events()["events"] if e["eventType"].startswith("memory.")][-6:]
        self.assertEqual([e["eventType"] for e in ev], ["memory.approval", "memory.add", "memory.verify",
                                                        "memory.approval", "memory.delete", "memory.verify"])
        self.assertEqual(ev[1]["payload"]["content_sha256"], nexus.content_hash("PRIVATE-MEMORY prefers SI units"))
        self.assertEqual(ev[1]["transactionId"], ev[1]["payload"]["transaction_id"])
        self.assertEqual([e["payload"]["status"] for e in (ev[2], ev[5])], ["pass", "pass"])
        self.assertNotIn("PRIVATE-MEMORY", Path(self.data.name, "audit.jsonl").read_text("utf-8"))

    def test_recovery_ignores_audit_events_sent_by_the_client(self):
        fake = [{"id": "x:1", "eventType": "memory.approval", "transactionId": "mtx_fake",
                 "payload": {"approval_id": "apr_fake"}}]
        st, out = call(self.port, "POST", "/reason/memory",
                       {"action": "resolve_recovery", "approval_id": "apr_fake", "audit_events": fake})
        self.assertEqual(st, 404, out)

    def test_nexus_endpoints_need_the_token(self):
        self.assertEqual(call(self.port, "GET", "/nexus/status", token="wrong")[0], 401)
        self.assertEqual(call(self.port, "GET", "/nexus/audit", token="")[0], 401)

    def test_status_reports_measured_state(self):
        st, out = call(self.port, "GET", "/nexus/status")
        self.assertEqual(st, 200, out)
        c = out["components"]
        self.assertEqual(c["audit"]["status"], nexus.PASS)
        self.assertFalse(c["audit"]["checkpoint_colocated"])
        self.assertEqual(c["orchestration"]["status"], nexus.PASS)
        self.assertEqual(c["verification_registry"]["status"], nexus.SKIPPED)
        self.assertEqual(out["vertical_slice"], nexus.PASS)


class BrokenAudit(unittest.TestCase):
    """A tampered audit log at start-up: runs and memory commits are refused; nothing reaches orchestration."""

    @classmethod
    def setUpClass(cls):
        cls.orch = ThreadingHTTPServer(("127.0.0.1", 0), Orch)
        threading.Thread(target=cls.orch.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{cls.orch.server_address[1]}"
        cls.data = tempfile.TemporaryDirectory()
        log = nexus.AuditLog(Path(cls.data.name) / "audit.jsonl")
        log.append("nexus.run.requested", {"n": 1}, transaction_id="console_old")
        p = Path(cls.data.name) / "audit.jsonl"
        p.write_text(p.read_text().replace('"n":1', '"n":2'))
        cls.proc, cls.port = start_console(cls.data.name, url)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)
        cls.orch.shutdown()
        cls.data.cleanup()

    def test_everything_that_needs_audit_is_refused(self):
        Orch.runs.clear()
        st, out = reason(self.port, "req-after-tamper")
        self.assertEqual(st, 503, out)
        self.assertEqual(out["audit"], "audit_hash_mismatch")
        self.assertEqual(Orch.runs, [])
        st, out = call(self.port, "POST", "/reason/memory", {"action": "add", "text": "x"})
        self.assertEqual(st, 503, out)
        st, view = call(self.port, "GET", "/reason/memory")
        self.assertEqual(view["approved"], [])
        st, status = call(self.port, "GET", "/nexus/status")
        self.assertEqual(status["components"]["audit"]["status"], nexus.FAIL)
        self.assertEqual(status["vertical_slice"], nexus.FAIL)


class MemoryAcrossRestart(unittest.TestCase):
    """Stage D acceptance: a model proposal approved in the app survives a real Console restart, still traces
    to its approval and commit records, and the restarted Console re-verifies it from disk."""

    def test_approved_proposal_survives_restart(self):
        orch = ThreadingHTTPServer(("127.0.0.1", 0), Orch)
        threading.Thread(target=orch.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{orch.server_address[1]}"
        data, safe = tempfile.TemporaryDirectory(), tempfile.TemporaryDirectory()
        env = {"AUDIT_CHECKPOINT": os.path.join(safe.name, "head.json")}
        proc, port = start_console(data.name, url, env)
        try:
            Orch.mode = "ok"
            st, out = reason(port, "req-restart-1")
            self.assertEqual(st, 200, out)
            st, view = call(port, "GET", "/reason/memory")
            pending = [p for p in view["pending"] if p["text"] == "PRIVATE-PROPOSAL"]
            self.assertEqual(len(pending), 1, view)
            st, view = call(port, "POST", "/reason/memory", {"action": "approve", "id": pending[0]["id"]})
            self.assertEqual(st, 200, view)
            mem = next(m for m in view["approved"] if m["text"] == "PRIVATE-PROPOSAL")
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        proc, port = start_console(data.name, url, env)   # same data folder, new process
        try:
            st, view = call(port, "GET", "/reason/memory")
            self.assertIn(mem["id"], [m["id"] for m in view["approved"]])
            st, txv = call(port, "GET", "/reason/memory/transactions")
            self.assertEqual(st, 200, txv)
            tx = next(t for t in txv["transactions"] if t["id"] == mem["tx"])
            self.assertEqual((tx["state"], tx["proposerId"]), ("committed", "model:vireax-reason"))
            apr = next(a for a in txv["approvals"] if a["id"] == tx["approvalId"])
            self.assertEqual((apr["approverId"], apr["resourceId"], apr["resourceContentSha256"]),
                             ("console-owner", tx["id"], tx["contentSha256"]))
            self.assertIn("pass", [v["status"] for v in txv["verifications"] if v["subjectId"] == tx["id"]])
            self.assertTrue(txv["integrity"]["ok"], txv["integrity"])
            self.assertNotIn("PRIVATE-PROPOSAL", json.dumps(txv))   # listings carry hashes, not memory text
            st, status = call(port, "GET", "/nexus/status")
            self.assertEqual(status["components"]["memory_transactions"]["status"], nexus.PASS)
            self.assertTrue(status["components"]["audit"]["status"] == nexus.PASS)
            self.assertEqual(call(port, "GET", "/reason/memory/transactions", token="wrong")[0], 401)
            types = [e["eventType"] for e in call(port, "GET", "/nexus/audit?limit=500")[1]["events"]
                     if e.get("transactionId") == tx["id"]]
            self.assertEqual(types, ["memory.proposed", "memory.approval", "memory.approve", "memory.verify"])
            self.assertNotIn("PRIVATE-PROPOSAL", Path(data.name, "audit.jsonl").read_text("utf-8"))
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            orch.shutdown()
            orch.server_close()
            data.cleanup()
            safe.cleanup()


class NoOrchestration(unittest.TestCase):
    """Missing credentials: the Console reports UNAVAILABLE and records the failed run."""

    def test_missing_orch_token(self):
        with tempfile.TemporaryDirectory() as d:
            proc, port = start_console(d, "http://127.0.0.1:9", {"ORCH_TOKEN": ""})
            try:
                st, out = reason(port, "req-nocreds")
                self.assertEqual(st, 502, out)
                self.assertIn("ORCH_TOKEN", out["error"])
                st, status = call(port, "GET", "/nexus/status")
                self.assertEqual(status["components"]["orchestration"]["status"], nexus.UNAVAILABLE)
                st, a = call(port, "GET", "/nexus/audit?run=console_req-nocreds")
                self.assertEqual([e["eventType"] for e in a["events"]], ["nexus.run.requested", "nexus.run.failed"])
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
