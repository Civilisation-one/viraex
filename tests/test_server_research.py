"""End to end: the Console server against stub router and orchestration services.

Checks that provider-model chats go through the MKONE router by default, that the switch turns
that off explicitly, and that a reasoning run named for a research task is recorded in the task.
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

HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = "test-console-token"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Stub(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        Stub.seen.append((self.path, req))
        if self.path == "/v1/route":
            out = {"outcome": "completed", "output": {"text": "routed reply"},
                   "receipt": {"receipt_ref": "rcpt_test", "selected_model_id": req.get("route_hint", {}).get("model_id"),
                               "usage": {"input_tokens": 10, "output_tokens": 5}}}
            body = json.dumps(out).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
        elif self.path == "/v1/vireax/run":
            result = {"type": "done", "result": {
                "run_id": req.get("run_id"), "outcome": "completed", "answer": "Not yet testable.",
                "calls": [{"model_id": "anthropic/claude-opus-5-5", "stage": "mirror", "input_tokens": 100,
                           "output_tokens": 50, "charged_usd": 0.003, "receipt_ref": "rcpt_a"},
                          {"model_id": "openai/gpt-6.1-sol", "stage": "critic", "input_tokens": 80,
                           "output_tokens": 40, "charged_usd": 0.001, "receipt_ref": "rcpt_b"}],
                "objection_ledger": [{"id": "o1", "text": "No null model stated", "status": "standing"}],
                "verification": {"calculations": [], "not_verified": ["deviation size"]},
                "cost_usd": {"charged": 0.004}, "task": {"claim": "x"}}}
            body = (json.dumps(result) + "\n").encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
        else:
            body = b"{}"
            self.send_response(404)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class ServerResearchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        threading.Thread(target=cls.stub.serve_forever, daemon=True).start()
        stub_url = f"http://127.0.0.1:{cls.stub.server_address[1]}"
        cls.data = tempfile.TemporaryDirectory()
        cls.port = free_port()
        env = dict(os.environ, DATA_DIR=cls.data.name, PORT=str(cls.port), BIND="127.0.0.1", ADMIN_TOKEN=TOKEN,
                   ROUTER_URL=stub_url, ROUTER_TOKEN="r", ORCH_URL=stub_url, ORCH_TOKEN="o",
                   VIREAX_URL="http://127.0.0.1:9", VIREAX_BACKEND="openai", OLLAMA_WARM_MODEL="")
        cls.proc = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "serve.py")], env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/healthz", timeout=1)
                break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=5)
        cls.stub.shutdown()
        cls.data.cleanup()

    def call(self, method, path, body=None, token=TOKEN):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "X-Console-Token": token})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
                return r.status, json.loads(raw) if r.headers.get("Content-Type", "").startswith("application/json") else raw.decode()
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_1_provider_chat_goes_through_router(self):
        Stub.seen.clear()
        st, out = self.call("POST", "/api/v1/chat/completions",
                            {"model": "claude-sonnet-5-5", "messages": [{"role": "user", "content": "hi"}]})
        self.assertEqual(st, 200, out)
        self.assertEqual(out["provider"], "mkone-router")
        self.assertEqual(out["choices"][0]["message"]["content"], "routed reply")
        path, req = Stub.seen[-1]
        self.assertEqual(path, "/v1/route")
        self.assertEqual(req["route_hint"], {"model_id": "anthropic/claude-sonnet-5-5"})
        self.assertEqual(req["purpose"], "console.provider_chat")

    def test_2_switch_off_is_explicit(self):
        st, cfg = self.call("GET", "/config")
        self.assertTrue(cfg["global"]["router_only"])
        st, cfg = self.call("POST", "/config", {"global": {"router_only": False}})
        self.assertFalse(cfg["global"]["router_only"])
        Stub.seen.clear()
        # no key stored, so with routing off the request falls back to VIREÁX (unreachable here), not the router
        self.call("POST", "/api/v1/chat/completions", {"model": "claude-sonnet-5-5", "messages": [{"role": "user", "content": "hi"}]})
        self.assertFalse(any(p == "/v1/route" for p, _ in Stub.seen))
        self.call("POST", "/config", {"global": {"router_only": True}})

    def test_3_research_needs_token(self):
        st, out = self.call("GET", "/research", token="wrong")
        self.assertEqual(st, 401)

    def test_4_reasoning_run_is_recorded_in_task(self):
        st, imp = self.call("POST", "/research", {"action": "import", "seed": "tlt"})
        self.assertEqual(st, 200, imp)
        st, out = self.call("POST", "/api/v1/chat/completions",
                            {"model": "vireax-reason", "vx_research": "t_tlt_check1",
                             "messages": [{"role": "user", "content": "How big is the deviation?"}]})
        self.assertEqual(st, 200, out)
        self.assertEqual(out["vireax_trace"]["research"]["task"], "t_tlt_check1")
        _, sent = [x for x in Stub.seen if x[0] == "/v1/vireax/run"][-1]
        self.assertIn("Research task: Check 1", sent["user_instructions"])
        self.assertIn("[Hypothesis]", sent["user_instructions"])
        st, task = self.call("GET", "/research/task?id=t_tlt_check1")
        run = task["runs"][-1]
        self.assertEqual(run["kind"], "vireax-reason")
        self.assertEqual({c["family"] for c in run["calls"]}, {"Claude", "GPT"})
        self.assertIn("2 model families", run["independence"])
        st, report = self.call("GET", "/research/report?id=t_tlt_check1")
        self.assertEqual(st, 200)
        self.assertIn("No null model stated", report)

    def test_6_continuum_records_research_and_runs(self):
        st, out = self.call("GET", "/continuum?limit=100")
        self.assertEqual(st, 200)
        self.assertTrue(out["report"]["valid"], out["report"]["problems"])
        self.assertTrue(out["report"]["research_state_matches"])
        summaries = [e["summary"] for e in out["entries"]]
        self.assertTrue(any(s.startswith("imported") for s in summaries), summaries)
        self.assertTrue(any("reasoning run" in s for s in summaries), summaries)
        st, made = self.call("POST", "/continuum", {"kind": "observation", "status": "hypothesis",
                                                     "content": "secret note", "confidence": 0.4})
        self.assertEqual(st, 200, made)
        self.assertTrue(made["report"]["valid"])
        st, raw = self.call("GET", "/continuum/export")
        self.assertNotIn("secret note", raw)
        st, bad = self.call("POST", "/continuum", {"kind": "observation", "status": "certain"})
        self.assertEqual(st, 400)

    def test_5_unknown_task_is_refused(self):
        st, out = self.call("POST", "/api/v1/chat/completions",
                            {"model": "vireax-reason", "vx_research": "t_gone",
                             "messages": [{"role": "user", "content": "x"}]})
        self.assertEqual(st, 404)


if __name__ == "__main__":
    unittest.main()
