"""Tests for the VIREÁX reasoning engine. Standard library only:

    python3 -m unittest discover -s tests
"""
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import reasoner  # noqa: E402


def fake_model(replies, seen=None):
    """A call() that answers by role, recognised from the system prompt."""
    lock = threading.Lock()

    def call(model, messages, max_tokens):
        system = messages[0]["content"]
        role = ("intake" if "intake step" in system else
                "synthesis" if "Synthesis step" in system else
                "answer" if "This is a simple task" in system else
                next(r for r in reasoner.ROLES if f"the {r.capitalize()} role" in system))
        with lock:
            if seen is not None:
                seen.append({"role": role, "model": model, "user": messages[1]["content"]})
        reply = replies[role]
        if isinstance(reply, Exception):
            raise reply
        return (reply if isinstance(reply, str) else json.dumps(reply)), \
            {"model": model, "input": 100, "output": 50, "cost": 0.001}
    return call


COMPLEX = {
    "intake": {"task_type": "claim", "complexity": "complex", "claim": "12 x 12 = 154, so the budget fits",
               "objective": "check the budget", "criteria": ["arithmetic is right"], "constraints": [],
               "roles": ["evidence", "decision"]},
    "mirror": {"claim": "budget fits", "reasoning": ["12*12=154"], "goals": ["fit"], "assumptions": [], "ambiguities": []},
    "critic": {"objections": [{"id": "O1", "text": "12x12 is 144", "kind": "invalid_inference", "severity": "material",
                               "why_it_matters": "changes the total", "would_resolve": "compute it"},
                              {"text": "prices may change", "severity": "minor"}],
               "strongest": "O1", "survives": False},
    "evidence": {"claims": [{"text": "suppliers raise prices in Q1", "status": "hypothesis", "basis": "user", "needs_check": True}],
                 "calculations": [{"label": "unit total", "expression": "12*12", "claimed": "154"},
                                  {"label": "with VAT", "expression": "144*1.2", "claimed": "172.8"}],
                 "sources": []},
    "decision": {"options": [{"name": "cut", "benefits": [], "costs": [], "risks": [], "reversal_condition": "x"}]},
    "synthesis": "## Question and objective\nCheck it.\n\n## Strongest counterargument\n12x12 is 144.\n\n"
                 "```json\n{\"ledger\": [{\"id\": \"O1\", \"status\": \"upheld\", \"reason\": \"computed 144\", \"test\": \"recompute\"}],"
                 " \"memory_proposals\": [{\"text\": \"Marek tracks a Q1 budget\", \"why\": \"recurring\"}]}\n```",
}


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = reasoner.Store(Path(self.dir.name) / "reasoner.json")

    def tearDown(self):
        self.dir.cleanup()

    def engine(self, replies, seen=None):
        return reasoner.Engine(fake_model(replies, seen), self.store, lambda: "test-model")

    def test_complex_run(self):
        seen, events = [], []
        r = self.engine(COMPLEX, seen).run([{"role": "user", "content": "12x12=154 so we fit"}], "", events.append)
        roles = [s["role"] for s in seen]
        self.assertEqual(roles[0], "intake")
        self.assertEqual(roles[-1], "synthesis")
        self.assertEqual(set(roles[1:-1]), {"mirror", "critic", "evidence", "decision"})
        self.assertNotIn("training", roles)
        # independence: no role saw another role's output
        for s in seen[1:-1]:
            self.assertNotIn("12x12 is 144", s["user"])
            self.assertNotIn("suppliers raise prices", s["user"])
        # verification is computed, not trusted
        v = {c["label"]: c for c in r["verification"]}
        self.assertEqual(v["unit total"]["computed"], 144)
        self.assertEqual(v["unit total"]["status"], "mismatch")
        self.assertEqual(v["with VAT"]["status"], "match")
        # ledger: ruled objection plus an unruled one kept unresolved
        led = {l["id"]: l for l in r["ledger"]}
        self.assertEqual(led["O1"]["status"], "upheld")
        self.assertEqual(led["O2"]["status"], "unresolved")
        self.assertEqual(led["O2"]["reason"], "not ruled on by synthesis")
        # the answer has no JSON block, and memory was only proposed
        self.assertNotIn("```json", r["answer"])
        self.assertEqual(len(r["proposals"]), 1)
        self.assertEqual(self.store.approved_memory(), [])
        self.assertIn("same model", r["separation"])
        self.assertAlmostEqual(r["cost"], 0.006)
        self.assertEqual(events[-1]["stage"], "synthesis")

    def test_simple_run_is_one_pass(self):
        seen = []
        replies = {"intake": {"complexity": "simple", "task_type": "conversation"}, "answer": "Hello."}
        r = self.engine(replies, seen).run([{"role": "user", "content": "hi"}])
        self.assertEqual([s["role"] for s in seen], ["intake", "answer"])
        self.assertTrue(r["simple"])
        self.assertEqual(r["answer"], "Hello.")

    def test_always_full_overrides_simple(self):
        self.store.update_settings({"always_full": True})
        seen = []
        replies = dict(COMPLEX, intake={"complexity": "simple", "roles": []})
        self.engine(replies, seen).run([{"role": "user", "content": "hi"}])
        self.assertIn("critic", [s["role"] for s in seen])

    def test_role_models(self):
        self.store.update_settings({"model": "base-m", "roles": {"critic": "critic-m"}})
        seen = []
        r = self.engine(COMPLEX, seen).run([{"role": "user", "content": "x"}])
        by = {s["role"]: s["model"] for s in seen}
        self.assertEqual(by["critic"], "critic-m")
        self.assertEqual(by["mirror"], "base-m")
        self.assertIn("across models", r["separation"])

    def test_role_failure_is_reported_not_fatal(self):
        replies = dict(COMPLEX, evidence=reasoner.CallError("boom"))
        events = []
        r = self.engine(replies).run([{"role": "user", "content": "x"}], "", events.append)
        self.assertTrue(any(e["stage"] == "evidence" and e["status"] == "error" for e in events))
        self.assertEqual(r["verification"], [])

    def test_blocked_stops_the_run(self):
        replies = dict(COMPLEX, critic=reasoner.Blocked("daily budget used up"))
        with self.assertRaises(reasoner.Blocked):
            self.engine(replies).run([{"role": "user", "content": "x"}])

    def test_unstructured_reply_kept(self):
        replies = dict(COMPLEX, mirror="I think they mean the budget fits.")
        r = self.engine(replies).run([{"role": "user", "content": "x"}])
        mirror = next(s for s in r["stages"] if s["stage"] == "mirror" and s["status"] == "done")
        self.assertFalse(mirror["parsed"])
        self.assertIn("unstructured", mirror["data"])

    def test_approved_memory_only_is_sent(self):
        self.store.propose([{"text": "pending fact"}], "t")
        self.store.memory_action({"action": "add", "text": "approved fact"})
        seen = []
        self.engine(COMPLEX, seen).run([{"role": "user", "content": "x"}])
        self.assertIn("approved fact", seen[0]["user"])
        self.assertNotIn("pending fact", seen[0]["user"])

    def test_needs_user_message_last(self):
        with self.assertRaises(ValueError):
            self.engine(COMPLEX).run([{"role": "assistant", "content": "x"}])


class CalculatorTest(unittest.TestCase):
    def test_values(self):
        self.assertEqual(reasoner.calculate("2*(3+4)"), 14)
        self.assertEqual(reasoner.calculate("2^10"), 1024)
        self.assertEqual(reasoner.calculate("1,000 * 3"), 3000)
        self.assertAlmostEqual(reasoner.calculate("sqrt(2)**2"), 2)

    def test_rejects_code(self):
        for bad in ("__import__('os')", "open('x')", "(1).__class__", "9**9**9", "a+1", "[1,2]"):
            with self.assertRaises(Exception, msg=bad):
                reasoner.calculate(bad)

    def test_percent_claim(self):
        rows = reasoner.verify_calculations([{"label": "rate", "expression": "30/120", "claimed": "25%"}])
        self.assertEqual(rows[0]["status"], "match")


class MemoryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "reasoner.json"
        self.store = reasoner.Store(self.path)

    def tearDown(self):
        self.dir.cleanup()

    def test_proposal_flow(self):
        [p] = self.store.propose([{"text": "likes short answers", "why": "said so"}], "t")
        self.assertEqual(self.store.approved_memory(), [])
        self.store.memory_action({"action": "approve", "id": p["id"], "text": "prefers short answers"})
        self.assertEqual(self.store.approved_memory(), ["prefers short answers"])
        self.assertEqual(self.store.memory_view()["pending"], [])
        with self.assertRaises(KeyError):
            self.store.memory_action({"action": "approve", "id": p["id"]})

    def test_persisted_privately(self):
        self.store.memory_action({"action": "add", "text": "x"})
        self.assertEqual(oct(self.path.stat().st_mode & 0o777), "0o600")
        self.assertEqual(reasoner.Store(self.path).approved_memory(), ["x"])

    def test_edit_delete_clear(self):
        v = self.store.memory_action({"action": "add", "text": "a"})
        mid = v["approved"][0]["id"]
        self.store.memory_action({"action": "edit", "id": mid, "text": "b"})
        self.assertEqual(self.store.approved_memory(), ["b"])
        self.store.memory_action({"action": "delete", "id": mid})
        self.assertEqual(self.store.approved_memory(), [])
        self.store.propose([{"text": "c"}], "t")
        self.store.memory_action({"action": "clear"})
        self.assertEqual(self.store.memory_view(), {"approved": [], "pending": []})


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


class ParseTest(unittest.TestCase):
    def test_parse_json_variants(self):
        self.assertEqual(reasoner.parse_json('{"a":1}'), {"a": 1})
        self.assertEqual(reasoner.parse_json('Here:\n```json\n{"a":1}\n```'), {"a": 1})
        self.assertEqual(reasoner.parse_json('sure {"a": {"b": 2}} done'), {"a": {"b": 2}})
        self.assertIsNone(reasoner.parse_json("no json"))

    def test_split_synthesis(self):
        a, m = reasoner.split_synthesis('Answer.\n\n```json\n{"ledger": []}\n```')
        self.assertEqual(a, "Answer.")
        self.assertEqual(m, {"ledger": []})
        a, m = reasoner.split_synthesis("Answer with ```code``` only")
        self.assertIsNone(m)


if __name__ == "__main__":
    unittest.main()
