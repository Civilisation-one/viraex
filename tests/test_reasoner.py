"""Tests for the Console side of VIREÁX reasoning (store, request building, event translation). Standard library only:

    python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nexus  # noqa: E402
import reasoner  # noqa: E402


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "reasoner.json"
        self.store = reasoner.Store(self.path)
        log = nexus.AuditLog(Path(self.dir.name) / "audit.jsonl")
        self.audit = lambda t, p, tid=None: log.append(t, p, transaction_id=tid)

    def tearDown(self):
        self.dir.cleanup()

    def act(self, a):
        return self.store.memory_action(a, audit=self.audit)

    def test_memory_changes_without_an_audit_log_are_refused(self):
        [p] = self.store.propose([{"text": "x"}], "t")
        for a in ({"action": "add", "text": "y"}, {"action": "approve", "id": p["id"]}, {"action": "reject", "id": p["id"]}):
            with self.assertRaises(nexus.AuditError) as e:
                self.store.memory_action(a)
            self.assertEqual(e.exception.code, "audit_required")
        with self.assertRaises(nexus.AuditError) as e:   # a callback that doesn't confirm a durable record
            self.store.memory_action({"action": "add", "text": "y"}, audit=lambda *a: None)
        self.assertEqual(e.exception.code, "audit_not_confirmed")
        self.assertEqual(self.store.approved_memory(), [])
        self.assertEqual(len(self.store.memory_view()["pending"]), 1)

    def test_proposal_flow(self):
        [p] = self.store.propose([{"text": "likes short answers", "why": "said so"}], "t")
        self.assertEqual([m['text'] for m in self.store.approved_memory()], [])
        self.act({"action": "approve", "id": p["id"], "text": "prefers short answers"})
        self.assertEqual([m['text'] for m in self.store.approved_memory()], ["prefers short answers"])
        self.assertEqual(self.store.memory_view()["pending"], [])
        with self.assertRaises(KeyError):
            self.act({"action": "approve", "id": p["id"]})

    def test_repeat_proposal_returns_the_pending_card(self):
        [a] = self.store.propose([{"text": "same"}], "t")
        [b] = self.store.propose([{"text": "same"}], "t")
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(len(self.store.memory_view()["pending"]), 1)
        self.act({"action": "approve", "id": a["id"]})
        self.assertEqual(self.store.propose([{"text": "same"}], "t"), [])

    def test_persisted_privately(self):
        self.act({"action": "add", "text": "x"})
        self.assertEqual(oct(self.path.stat().st_mode & 0o777), "0o600")
        self.assertEqual([m['text'] for m in reasoner.Store(self.path).approved_memory()], ["x"])

    def test_edit_delete_clear(self):
        v = self.act({"action": "add", "text": "a"})
        mid = v["approved"][0]["id"]
        v = self.act({"action": "edit", "id": mid, "text": "b", "base": v["approved"][0]["version"]})
        self.assertEqual([m['text'] for m in self.store.approved_memory()], ["b"])
        self.act({"action": "delete", "id": mid, "base": v["approved"][0]["version"]})
        self.assertEqual([m['text'] for m in self.store.approved_memory()], [])
        self.store.propose([{"text": "c"}], "t")
        v = self.act({"action": "clear", "base": self.store.memory_view()["version"]})
        self.assertEqual((v["approved"], v["pending"]), ([], []))


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = reasoner.Store(Path(self.dir.name) / "reasoner.json")
        [self.b] = self.store.bench_action({"action": "create", "name": "timelines", "criteria": ["written first"],
                                            "baseline_n": 4})

    def tearDown(self):
        self.dir.cleanup()

    def rec(self, conf, outcome):
        return self.store.bench_action({"action": "record", "id": self.b["id"], "item": "i", "prediction": "p",
                                        "confidence": conf, "outcome": outcome})

    def test_baseline_and_change(self):
        for c, o in [(0.9, False), (0.9, False), (0.8, True), (0.9, False)]:    # overconfident baseline
            self.rec(c, o)
        st = self.store.benchmarks()[0]["stats"]
        self.assertTrue(st["baseline_complete"])
        self.assertIsNone(st["current"])
        self.assertAlmostEqual(st["baseline"]["brier"], (0.81 * 3 + 0.04) / 4, places=4)
        for c, o in [(0.6, True), (0.3, False), (0.7, True), (0.2, False)]:     # better calibrated
            self.rec(c, o)
        st = self.store.benchmarks()[0]["stats"]
        self.assertEqual(st["change"]["verdict"], "improved")
        self.assertGreater(st["change"]["brier_improvement"], 0)

    def test_rules_are_frozen(self):
        with self.assertRaises(ValueError):
            self.store.bench_action({"action": "edit", "id": self.b["id"], "criteria": ["easier"]})

    def test_outcome_set_once(self):
        b = self.rec(0.7, None)[0]
        rid = b["records"][0]["id"]
        self.store.bench_action({"action": "resolve", "id": self.b["id"], "record": rid, "outcome": True})
        with self.assertRaises(ValueError):
            self.store.bench_action({"action": "resolve", "id": self.b["id"], "record": rid, "outcome": False})

    def test_bad_confidence(self):
        with self.assertRaises(ValueError):
            self.rec(1.5, True)


class RequestTest(unittest.TestCase):
    def settings(self, **kw):
        s = {"model": "", "roles": {}, "always_full": False, "data_class": "internal", "run_budget_usd": 0.5, "run_timeout_s": 180}
        s.update(kw)
        return s

    def test_shape(self):
        msgs = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "q1"},
                {"role": "assistant", "content": "a1"}, {"role": "user", "content": "q2"}]
        req, notes = reasoner.build_request(msgs, self.settings(model="anthropic/claude-opus-5-5",
                                                                 roles={"critic": "openai/gpt-6.1-sol"}), [], "marek")
        self.assertEqual(req["schema_version"], "c1.orchestration.vireax.v1")
        self.assertEqual([m["role"] for m in req["conversation"]], ["user", "assistant", "user"])
        self.assertEqual(req["user_instructions"], "Be brief.")
        self.assertEqual(req["budget"], {"max_cost_usd": 0.5, "max_duration_ms": 180000})
        hints = req["options"]["role_models"]
        self.assertEqual(hints["critic"], "openai/gpt-6.1-sol")
        self.assertEqual(hints["mirror"], "anthropic/claude-opus-5-5")
        self.assertEqual(notes, [])

    def test_memory_is_personal_and_only_sent_on_personal_runs(self):
        mem = [{"ref": "m_1", "text": "tracks a Q1 budget"}]
        req, notes = reasoner.build_request([{"role": "user", "content": "x"}], self.settings(), mem, "marek")
        self.assertNotIn("approved_memory", req)
        self.assertIn("not sent", notes[0])
        req, notes = reasoner.build_request([{"role": "user", "content": "x"}], self.settings(data_class="personal"), mem, "marek")
        self.assertEqual(req["approved_memory"], [{"ref": "console-memory:m_1", "text": "tracks a Q1 budget",
                                                   "data_classification": "personal"}])
        self.assertEqual(notes, [])

    def test_translation(self):
        call = {"stage": "critic", "receipt_ref": "rcpt_1", "model_id": "anthropic/claude-opus-5-5", "outcome": "completed",
                "charged_usd": 0.01, "input_tokens": "unknown", "output_tokens": "unknown"}
        ev = reasoner.stage_event({"type": "stage", "stage": "critic", "status": "done", "call": call, "valid": False})
        self.assertEqual(ev["name"], "Critic")
        self.assertFalse(ev["parsed"])
        self.assertTrue(ev["call"]["estimated"])
        self.assertEqual(ev["call"]["receipt"], "rcpt_1")
        result = {"run_id": "r", "simple": False, "task": {"claim": "c"}, "calls": [call], "cost_usd": {"charged": 0.01},
                  "objection_ledger": [{"id": "O1", "text": "t", "status": "upheld", "reason": "r", "test": "x"}],
                  "verification": {"calculations": [{"label": "l", "status": "match"}], "not_verified": ["n"], "level": "includes-computed-arithmetic"},
                  "separation": "3 roles ran as separate router calls."}
        t = reasoner.trace_from(result, [], ["note"])
        self.assertEqual(t["ledger"][0]["status"], "upheld")
        self.assertIn("rcpt_1", t["separation"])
        self.assertIn("note", t["separation"])
        v = reasoner.verify_event(result)
        self.assertEqual(v["data"]["unchecked_claims"], ["n"])

    def test_module_checks_in_trace(self):
        result = {"run_id": "r", "calls": [], "objection_ledger": [], "cost_usd": {"charged": 0},
                  "verification": {"level": "includes-module-computation", "calculations": [], "not_verified": [],
                                   "module_checks": [{"tool": "geometry.curvature", "purpose": "K?", "claimed": "0.5",
                                                      "status": "completed", "module_id": "geometry-simulation",
                                                      "call_ref": "mcall_1", "module_provenance": {"version": "0.1.0", "commit": "161b0ef790dba91e"},
                                                      "result": {"gaussian_curvature": 0.25}, "error": None},
                                                     {"tool": "shell.exec", "status": "refused", "error": "unknown tool"}]}}
        t = reasoner.trace_from(result, [], [])
        self.assertEqual(t["module_checks"][0]["result"], {"gaussian_curvature": 0.25})
        self.assertEqual(t["module_checks"][0]["module_commit"], "161b0ef790db")
        self.assertEqual(t["module_checks"][1]["status"], "refused")
        self.assertEqual(reasoner.verify_event(result)["data"]["module_checks"][0]["call_ref"], "mcall_1")
        self.assertEqual(reasoner.stage_event({"type": "stage", "stage": "modules", "status": "done"})["name"], "Module checks")

    def test_settings_validation(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            st = reasoner.Store(Path(d) / "r.json")
            st.update_settings({"data_class": "personal", "run_budget_usd": 1.5, "run_timeout_s": 90})
            self.assertEqual(st.settings()["data_class"], "personal")
            for bad in ({"data_class": "secret"}, {"run_budget_usd": 0}, {"run_timeout_s": 5}):
                with self.assertRaises(ValueError):
                    st.update_settings(bad)

    def test_unconfigured_orchestrator(self):
        o = reasoner.Orchestrator("", "")
        with self.assertRaises(reasoner.OrchestrationError):
            o.run({}, lambda e: None, 5)
        self.assertFalse(o.health()["ok"])


if __name__ == "__main__":
    unittest.main()
