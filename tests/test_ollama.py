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


if __name__ == "__main__":
    unittest.main()
