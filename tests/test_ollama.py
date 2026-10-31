import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("DATA_DIR", os.path.join(os.path.dirname(__file__), "_tmp_data"))
import serve  # noqa: E402


class OllamaBodyTest(unittest.TestCase):
    def test_thinking_off_and_kept_loaded(self):
        b = serve.ollama_body({"model": "vireax", "messages": [{"role": "user", "content": "hi"}],
                               "temperature": 0.7, "max_tokens": 512}, stream=True)
        self.assertFalse(b["think"])
        self.assertEqual(b["keep_alive"], serve.OLLAMA_KEEP_ALIVE)
        self.assertEqual(b["options"], {"temperature": 0.7, "num_predict": 512})
        self.assertTrue(b["stream"])
        self.assertEqual(b["messages"], [{"role": "user", "content": "hi"}])

    def test_usage_from_final_chunk(self):
        self.assertEqual(serve.usage_of({"done": True, "prompt_eval_count": 42, "eval_count": 7}), (42, 7, 0))


class EchoedRepliesTest(unittest.TestCase):
    SYSTEM = ("### XI. CLOSING SEAL\n\nThe inquiry is open. The evidence remains sovereign. "
              "The critic remains active. The unknown remains unknown until evidence changes its status.\n")
    SEAL = ("The inquiry is open. The evidence remains sovereign. The critic remains active. "
            "The unknown remains unknown until evidence changes its status.\n\nWhat is your question?")

    def test_reply_that_repeats_the_prompt_is_dropped(self):
        msgs = [{"role": "system", "content": self.SYSTEM},
                {"role": "user", "content": "hi"}, {"role": "assistant", "content": self.SEAL},
                {"role": "user", "content": "lol"}]
        serve.drop_echoed_replies(msgs, self.SYSTEM)
        self.assertEqual([m["role"] for m in msgs], ["system", "user", "user"])

    def test_real_answers_are_kept(self):
        answer = "17 times 3 is 51, by ordinary multiplication.\n\n" + self.SEAL
        msgs = [{"role": "user", "content": "17*3?"}, {"role": "assistant", "content": answer},
                {"role": "assistant", "content": "The inquiry is open."},
                {"role": "user", "content": "thanks"}]
        serve.drop_echoed_replies(msgs, "")
        self.assertEqual(len(msgs), 4)
        serve.drop_echoed_replies(msgs, self.SYSTEM)
        self.assertEqual([m["content"] for m in msgs], ["17*3?", answer, "thanks"])


if __name__ == "__main__":
    unittest.main()
