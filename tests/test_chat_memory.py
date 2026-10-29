import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import reasoner  # noqa: E402


class ChatMemoryTest(unittest.TestCase):
    MEM = [{"ref": "m_1", "text": "Marek founded Civilisation.One"}, {"ref": "m_2", "text": "Prefers short answers"}]

    def test_no_memory_says_memory_is_empty(self):
        req = {"model": "vireax", "messages": [{"role": "user", "content": "hi"}]}
        out, n = reasoner.with_memory(req, [])
        self.assertEqual(n, 0)
        self.assertEqual(out["messages"][0], {"role": "system", "content": reasoner.EMPTY_MEMORY_NOTE})
        self.assertIn("/remember", out["messages"][0]["content"])
        self.assertEqual(len(req["messages"]), 1)   # original untouched

    def test_adds_system_message(self):
        req = {"model": "vireax", "messages": [{"role": "user", "content": "hi"}]}
        out, n = reasoner.with_memory(req, self.MEM)
        self.assertEqual(n, 2)
        self.assertEqual(out["messages"][0]["role"], "system")
        self.assertIn("- Prefers short answers", out["messages"][0]["content"])
        self.assertEqual(len(req["messages"]), 1)   # original untouched

    def test_appends_to_existing_system_message(self):
        req = {"messages": [{"role": "system", "content": "You are VIREÁX."}, {"role": "user", "content": "hi"}]}
        out, n = reasoner.with_memory(req, self.MEM)
        self.assertEqual(len(out["messages"]), 2)
        self.assertTrue(out["messages"][0]["content"].startswith("You are VIREÁX."))
        self.assertIn("Persistent memory", out["messages"][0]["content"])
        self.assertEqual(req["messages"][0]["content"], "You are VIREÁX.")

    def test_cap_keeps_newest(self):
        mem = [{"ref": str(i), "text": f"item {i} " + "x" * 990} for i in range(20)]
        block = reasoner.memory_block(mem)
        self.assertIn("item 19", block)
        self.assertNotIn("item 0 ", block)

    def test_setting_defaults_on_and_toggles(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            st = reasoner.Store(os.path.join(d, "r.json"))
            self.assertTrue(st.settings()["memory_in_chat"])
            st.update_settings({"memory_in_chat": False})
            self.assertFalse(reasoner.Store(os.path.join(d, "r.json")).settings()["memory_in_chat"])


if __name__ == "__main__":
    unittest.main()
