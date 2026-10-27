import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import research  # noqa: E402


class ResearchStoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.st = research.Store(os.path.join(self.dir.name, "research.json"))
        self.t = self.st.act({"action": "create", "title": "Purity sweep", "project": "TLT", "question": "Does it?"})
        self.st.act({"action": "add_claim", "id": self.t["id"], "text": "Evolution depends on purity"})
        self.cid = self.st.task(self.t["id"])["claims"][0]["id"]

    def tearDown(self):
        self.dir.cleanup()

    def act(self, **a):
        a.setdefault("id", self.t["id"])
        return self.st.act(a)

    def status(self):
        return self.st.task(self.t["id"])["claims"][0]["status"]

    def test_established_needs_a_passing_check_or_source(self):
        with self.assertRaisesRegex(ValueError, "Established needs"):
            self.act(action="set_status", claim=self.cid, status="established")
        self.act(action="add_evidence", claim=self.cid, kind="model_review", model="anthropic/claude-opus-5-5",
                 detail="agrees")
        self.act(action="add_evidence", claim=self.cid, kind="model_review", model="claude-sonnet-5-5", detail="agrees")
        with self.assertRaisesRegex(ValueError, "Established needs"):
            self.act(action="set_status", claim=self.cid, status="established")
        with self.assertRaisesRegex(ValueError, "outside the models"):
            self.act(action="set_status", claim=self.cid, status="supported")
        self.act(action="set_status", claim=self.cid, status="model_reviewed")
        # two Claude reviews are one family
        self.assertEqual(self.st.task(self.t["id"])["claims"][0]["review_families"], ["Claude"])
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="checks/purity.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.assertEqual(self.status(), "established")

    def test_check_or_source_needs_a_reference(self):
        with self.assertRaisesRegex(ValueError, "needs a reference"):
            self.act(action="add_evidence", claim=self.cid, kind="check", outcome="pass")

    def test_failing_check_downgrades(self):
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="a.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="b.py", outcome="fail")
        self.assertEqual(self.status(), "contradicted")
        hist = self.st.task(self.t["id"])["claims"][0]["history"]
        self.assertIn("no longer supports", hist[-1]["note"])

    def test_hypothesis_needs_a_test(self):
        with self.assertRaisesRegex(ValueError, "test that would settle"):
            self.act(action="set_status", claim=self.cid, status="hypothesis")
        self.act(action="edit_claim", claim=self.cid, test="sweep purity")
        self.act(action="set_status", claim=self.cid, status="hypothesis")
        with self.assertRaisesRegex(ValueError, "test that would settle"):
            self.act(action="edit_claim", claim=self.cid, test="")

    def test_unknown_action_and_task(self):
        with self.assertRaises(ValueError):
            self.st.act({"action": "drop_tables"})
        with self.assertRaises(KeyError):
            self.st.act({"action": "update", "id": "t_missing", "title": "x"})

    def test_reason_run_is_recorded_with_independence(self):
        result = {"run_id": "run_1", "outcome": "completed", "answer": "Probably not.",
                  "calls": [{"model_id": "anthropic/claude-opus-5-5", "stage": "mirror", "charged_usd": 0.01,
                             "receipt_ref": "rcpt_1"},
                            {"model_id": "anthropic/claude-sonnet-5-5", "stage": "critic", "charged_usd": 0.002}],
                  "objection_ledger": [{"text": "No null model", "status": "standing", "test": "write it"}],
                  "verification": {"calculations": [{"label": "2+2", "status": "match", "computed": 4}]},
                  "cost_usd": {"charged": 0.012}}
        run = self.st.record_reason_run(self.t["id"], "Does purity matter?", result)
        self.assertIn("one model family (Claude)", run["independence"])
        self.assertTrue(run["verified"])
        report = self.st.report(self.t["id"])
        for heading in ("## Claims by status", "## Standing objections", "## Runs", "## Limits"):
            self.assertIn(heading, report)
        self.assertIn("No null model", report)

    def test_context_lists_claims_with_status(self):
        ctx = self.st.context_for(self.t["id"])
        self.assertIn("Research task: Purity sweep", ctx)
        self.assertIn("[Unknown] Evolution depends on purity", ctx)
        self.assertIn("agreement between models is not evidence", ctx)

    def test_family_of(self):
        self.assertEqual(research.family_of("openai/gpt-6.1-sol"), "GPT")
        self.assertEqual(research.family_of("ChatGPT (OpenAI)"), "GPT")
        self.assertEqual(research.family_of("local/qwen3:32b"), "Qwen")
        self.assertEqual(research.family_of("ara-1"), "ara-1")

    def test_tlt_seed_imports_once_and_obeys_the_rules(self):
        r = self.st.act({"action": "import", "seed": "tlt"})
        self.assertIn("t_tlt_t6", r["added"])
        again = self.st.act({"action": "import", "seed": "tlt"})
        self.assertEqual(again["added"], [])
        parked = self.st.task("t_tlt_temporal")
        self.assertEqual(parked["status"], "parked")
        for t in r["tasks"]:
            for c in self.st.task(t["id"])["claims"]:
                self.assertIsNone(research.allowed_status(c, c["status"]), c["id"])

    def test_import_rejects_a_status_the_evidence_doesnt_support(self):
        bad = {"tasks": [{"id": "t_bad", "title": "x", "claims": [{"text": "y", "status": "established", "evidence": [
            {"kind": "model_review", "model": "gpt", "outcome": "pass"}]}]}]}
        with self.assertRaisesRegex(ValueError, "can't be established"):
            self.st.act({"action": "import", "data": bad})
        with self.assertRaisesRegex(ValueError, "seed name"):
            self.st.act({"action": "import", "seed": "../console"})

    def test_rewording_drops_status_and_old_evidence_stops_counting(self):
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="a.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.act(action="edit_claim", claim=self.cid, text="Something else entirely")
        c = self.st.task(self.t["id"])["claims"][0]
        self.assertEqual(c["status"], "unknown")
        self.assertTrue(all(e["stale"] for e in c["evidence"]))
        self.assertEqual(c["history"][-1]["previous_text"], "Evolution depends on purity")
        # the old passing check can't be reused for the new wording
        with self.assertRaisesRegex(ValueError, "Established needs"):
            self.act(action="set_status", claim=self.cid, status="established")
        # fresh evidence for the new wording counts again
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="b.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.assertIn("earlier wording", research.render_report(self.st.task(self.t["id"])))

    def test_rewording_keeps_a_named_test_as_hypothesis(self):
        self.act(action="edit_claim", claim=self.cid, test="sweep purity")
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="a.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.act(action="edit_claim", claim=self.cid, text="Evolution depends on purity above 0.9")
        self.assertEqual(self.status(), "hypothesis")

    def test_whitespace_only_edit_is_not_a_rewording(self):
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="a.py", outcome="pass")
        self.act(action="set_status", claim=self.cid, status="established")
        self.act(action="edit_claim", claim=self.cid, text="  Evolution  depends on\npurity ")
        self.assertEqual(self.status(), "established")

    def test_claim_with_evidence_is_withdrawn_not_deleted(self):
        self.act(action="add_evidence", claim=self.cid, kind="check", ref="a.py", outcome="fail")
        self.act(action="set_status", claim=self.cid, status="contradicted")
        self.act(action="delete_claim", claim=self.cid, note="dropped this line of inquiry")
        t = self.st.task(self.t["id"])
        self.assertEqual(len(t["claims"]), 1)
        self.assertEqual(t["claims"][0]["withdrawn"]["status"], "contradicted")
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.act(action="set_status", claim=self.cid, status="unknown")
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            self.act(action="edit_claim", claim=self.cid, text="x")
        self.assertNotIn("Evolution depends on purity", self.st.context_for(self.t["id"]))
        self.assertEqual(self.st.summary()[0]["claims"], 0)
        self.assertEqual(self.st.summary()[0]["withdrawn"], 1)
        report = research.render_report(t)
        self.assertIn("## Withdrawn claims", report)
        self.assertIn("dropped this line of inquiry", report)

    def test_claim_without_evidence_is_deleted(self):
        self.act(action="delete_claim", claim=self.cid)
        self.assertEqual(self.st.task(self.t["id"])["claims"], [])

    def test_file_is_private(self):
        mode = os.stat(os.path.join(self.dir.name, "research.json")).st_mode & 0o777
        if os.name != "nt":
            self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
