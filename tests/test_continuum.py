"""Continuum Observer tests. The first six follow MirrorME PR #81's test_continuum.py."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import continuum  # noqa: E402


class ContinuumTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.state = ["sha256:" + "0" * 64]
        self.led = self.make()

    def tearDown(self):
        self.dir.cleanup()

    def make(self, **kw):
        return continuum.Ledger(os.path.join(self.dir.name, "c.jsonl"), os.path.join(self.dir.name, "c.key"),
                                lambda: self.state[0], **kw)

    def step(self, digit, **kw):
        self.state[0] = "sha256:" + digit * 64
        kw.setdefault("source", "test")
        kw.setdefault("kind", "observation")
        kw.setdefault("status", "unknown")
        return self.led.append(**kw)

    def test_appends_linked_states_and_verifies_chain(self):
        a = self.step("1", content="first")
        b = self.step("2", content="second", confidence=0.5)
        self.assertIsNone(a["state_before_hash"])
        self.assertEqual(b["state_before_hash"], a["state_after_hash"])
        self.assertEqual(b["previous_entry_hash"], a["entry_hash"])
        r = self.led.report()
        self.assertTrue(r["valid"], r["problems"])
        self.assertEqual(r["entries"], 2)
        self.assertFalse(r["truth_assessed"])
        self.assertFalse(r["subjective_experience_assessed"])

    def test_detects_state_discontinuity(self):
        self.step("1")
        self.step("2")
        lines = self.led.path.read_text().splitlines()
        e = json.loads(lines[1])
        e["state_before_hash"] = "sha256:" + "9" * 64
        lines[1] = continuum.canonical(e)
        self.led.path.write_text("\n".join(lines) + "\n")
        r = self.make().report()
        self.assertFalse(r["valid"])
        self.assertTrue(any("state doesn't continue" in p for p in r["problems"]))

    def test_rejects_duplicate_event_id_and_capacity_overflow(self):
        led = self.make(max_entries=2)
        self.led = led
        self.step("1", event_id="ev_a")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.step("2", event_id="ev_a")
        self.step("2")
        with self.assertRaises(OverflowError):
            self.step("3")

    def test_detects_mutated_entry(self):
        self.step("1")
        self.step("2")
        lines = self.led.path.read_text().splitlines()
        e = json.loads(lines[0])
        e["status"] = "established"
        lines[0] = continuum.canonical(e)
        self.led.path.write_text("\n".join(lines) + "\n")
        r = self.make().report()
        self.assertFalse(r["valid"])
        self.assertTrue(any("changed after it was written" in p for p in r["problems"]))

    def test_validates_inputs(self):
        with self.assertRaises(ValueError):
            self.step("1", confidence=1.5)
        with self.assertRaises(ValueError):
            self.step("1", kind="dream")
        with self.assertRaises(ValueError):
            self.step("1", status="certain")
        with self.assertRaises(ValueError):
            self.step("1", source=" ")

    def test_does_not_retain_raw_content(self):
        self.step("1", content="private observation about my sister")
        raw = self.led.path.read_text()
        self.assertNotIn("private observation", raw)
        self.assertIn(continuum.sha("private observation about my sister"), raw)

    def test_signature_needs_this_consoles_key(self):
        self.step("1")
        os.remove(os.path.join(self.dir.name, "c.key"))   # a new key: same chain, different signer
        r = self.make().report()
        self.assertFalse(r["valid"])
        self.assertTrue(any("signature" in p for p in r["problems"]))

    def test_flags_state_changed_outside(self):
        self.step("1")
        self.assertTrue(self.led.report()["research_state_matches"])
        self.state[0] = "sha256:" + "f" * 64
        self.assertFalse(self.led.report()["research_state_matches"])

    def test_survives_restart(self):
        self.step("1")
        self.step("2")
        again = self.make()
        self.assertEqual(again.head, self.led.head)
        self.state[0] = "sha256:" + "3" * 64
        e = again.append(source="t", kind="record", status="unknown")
        self.assertEqual(e["sequence"], 2)
        self.assertTrue(again.report()["valid"])

    def test_expected_head(self):
        a = self.step("1")
        self.assertTrue(self.led.report(a["entry_hash"])["valid"])
        self.assertFalse(self.led.report("sha256:" + "a" * 64)["valid"])


if __name__ == "__main__":
    unittest.main()
