"""Consciousness Mode injection and the memory VERIFY step."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import reasoner  # noqa: E402


class ApplyMode(unittest.TestCase):
    MSGS = [{"role": "user", "content": "Is the vacuum a medium?"}]

    def test_adds_system_message_first(self):
        req, applied = reasoner.apply_mode({"messages": self.MSGS}, "consciousness")
        self.assertTrue(applied)
        self.assertEqual(req["messages"][0]["role"], "system")
        self.assertIn("ESTABLISHED, SUPPORTED, HYPOTHESIS, SPECULATION, UNKNOWN or REFUTED", req["messages"][0]["content"])
        self.assertEqual(req["messages"][1:], self.MSGS)

    def test_keeps_the_clients_system_text_after_the_mode(self):
        req, _ = reasoner.apply_mode({"messages": [{"role": "system", "content": "Answer in Polish."}] + self.MSGS},
                                     "consciousness")
        sys_text = req["messages"][0]["content"]
        self.assertTrue(sys_text.startswith("VIREÁX Consciousness Mode"))
        self.assertTrue(sys_text.endswith("Answer in Polish."))
        self.assertEqual(len(req["messages"]), 2)

    def test_is_idempotent_and_does_not_mutate_input(self):
        original = {"messages": list(self.MSGS)}
        once, _ = reasoner.apply_mode(original, "consciousness")
        twice, applied = reasoner.apply_mode(once, "consciousness")
        self.assertFalse(applied)
        self.assertEqual(once, twice)
        self.assertEqual(original["messages"], self.MSGS)

    def test_off_or_unknown_mode_changes_nothing(self):
        for mode in ("", None, "unknown"):
            req, applied = reasoner.apply_mode({"messages": self.MSGS}, mode)
            self.assertFalse(applied)
            self.assertEqual(req["messages"], self.MSGS)

    def test_mode_does_not_claim_powers_vireax_lacks(self):
        text = reasoner.MODES["consciousness"]
        self.assertIn("You cannot save memory yourself", text)
        self.assertIn("Thin Line Theory is a developing research framework", text)


class Settings(unittest.TestCase):
    def test_default_on_and_validated(self):
        with tempfile.TemporaryDirectory() as d:
            st = reasoner.Store(Path(d) / "r.json")
            self.assertEqual(st.settings()["mode"], "consciousness")
            self.assertEqual(st.update_settings({"mode": ""})["mode"], "")
            with self.assertRaises(ValueError):
                st.update_settings({"mode": "telepathy"})


class VerifyPersisted(unittest.TestCase):
    def test_pass_after_commit_and_fail_when_disk_differs(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "r.json"
            st = reasoner.Store(path)
            st.memory_action({"action": "add", "text": "prefers SI units"})
            v = st.verify_persisted()
            self.assertEqual((v["status"], v["items"]), ("PASS", 1))
            data = json.loads(path.read_text())
            data["memory"][0]["text"] = "altered on disk"
            path.write_text(json.dumps(data))
            self.assertEqual(st.verify_persisted()["status"], "FAIL")
            path.unlink()
            self.assertEqual(st.verify_persisted()["status"], "FAIL")

    def test_audit_hook_failure_leaves_memory_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            st = reasoner.Store(Path(d) / "r.json")

            def refuse(*a):
                raise RuntimeError("audit down")
            with self.assertRaises(RuntimeError):
                st.memory_action({"action": "add", "text": "x"}, audit=refuse)
            self.assertEqual(st.memory_view()["approved"], [])


if __name__ == "__main__":
    unittest.main()
