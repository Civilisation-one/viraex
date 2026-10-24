import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import fast  # noqa: E402

MSGS = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "Hello."}, {"role": "user", "content": "What is 2+2?"}]


class FastTest(unittest.TestCase):
    def test_transcript(self):
        dev, user = fast.transcript(MSGS)
        self.assertEqual(dev, "Be brief.")
        self.assertIn("User: hi", user)
        self.assertIn("VIREÁX: Hello.", user)
        self.assertTrue(user.endswith("What is 2+2?"))

    def test_last_must_be_user(self):
        with self.assertRaises(ValueError):
            fast.transcript(MSGS[:3])

    def test_request_shape_and_memory_gate(self):
        mem = [{"ref": "m_1", "text": "Marek founded Civilisation.One"}]
        req, n, notes = fast.build_request(MSGS, mem, {"data_class": "internal"}, "me", 1024)
        self.assertEqual(req["schema_version"], "c1.router.v1")
        self.assertEqual(req["purpose"], "vireax.chat")
        self.assertNotIn("route_hint", req)   # no model set: the router chooses
        self.assertNotIn("context", req["input"])
        self.assertEqual(n, 0)
        self.assertTrue(notes)
        self.assertIn("VIREÁX", req["input"]["system"])
        req, n, _ = fast.build_request(MSGS, mem, {"data_class": "personal", "fast_model": "anthropic/claude-haiku-5-5"}, "me", 512)
        self.assertEqual(n, 1)
        self.assertEqual(req["input"]["context"][0]["data_classification"], "personal")
        self.assertEqual(req["route_hint"], {"model_id": "anthropic/claude-haiku-5-5"})
        self.assertEqual(req["budget"]["max_tokens"], 512)

    def test_explain_no_eligible(self):
        out = {"outcome": "denied", "receipt": {"error": {"code": "NO_ELIGIBLE_MODEL", "message": "none"},
               "rejected_models": [{"model_id": "anthropic/claude-sonnet-5-5", "reasons": ["no credential or endpoint configured"]}]}}
        t = fast.explain_failure(out)
        self.assertIn("anthropic/claude-sonnet-5-5", t)
        self.assertIn("API key", t)


if __name__ == "__main__":
    unittest.main()
