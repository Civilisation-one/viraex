"""Nexus audit log: contract compatibility with civ-intelligence-layer, tamper detection, fail-closed writes."""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import nexus  # noqa: E402

VECTORS = json.loads((HERE / "fixtures" / "audit_vectors_vxp_int_001.json").read_text("utf-8"))
CLOCK = lambda: "2026-10-28T06:00:00.000Z"  # noqa: E731


class ContractCompatibility(unittest.TestCase):
    """Vectors were produced by contracts/src/audit.ts at civ-intelligence-layer@7b0a88a."""

    def test_canonical_json_matches_typescript(self):
        for event, canonical in zip(VECTORS["events"], VECTORS["canonical"]):
            self.assertEqual(nexus.canonical_json(event), canonical)

    def test_hashes_and_head_match_typescript(self):
        for event in VECTORS["events"]:
            self.assertEqual(nexus.event_hash(event), event["hash"])
        v = nexus.verify_events(VECTORS["events"], VECTORS["head"])
        self.assertTrue(v["valid"], v)

    def test_python_ledger_reproduces_typescript_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            log = nexus.AuditLog(Path(d) / "a.jsonl", clock=CLOCK)
            for e in VECTORS["events"]:
                log.append(e["eventType"], e["payload"], actor_id=e.get("actorId"), transaction_id=e.get("transactionId"))
            self.assertEqual(log.head(), VECTORS["head"])

    def test_numbers_format_like_javascript(self):
        cases = {0.1: "0.1", 1e-7: "1e-7", 1e21: "1e+21", 123456789012345678901.0: "123456789012345680000",
                 1e-6: "0.000001", 5e-324: "5e-324", -0.0: "0", 3.0: "3", 1.5e300: "1.5e+300", -2.5: "-2.5",
                 0.000001234: "0.000001234", 1e20: "100000000000000000000", 12: "12", True: "true"}
        for x, js in cases.items():
            self.assertEqual(nexus.canonical_json(x), js, x)

    def test_non_json_values_are_refused(self):
        for bad in (math.nan, math.inf, {1: "x"}, {"s": {1, 2}}):
            with self.assertRaises(nexus.AuditError):
                nexus.canonical_json(bad)

    @unittest.skipUnless(shutil.which("node") and os.environ.get("CIV_IL_DIR"),
                         "set CIV_IL_DIR to a civ-intelligence-layer checkout to verify with its JsonlAuditStore")
    def test_typescript_store_accepts_a_python_written_log(self):
        il = Path(os.environ["CIV_IL_DIR"]).resolve()
        with tempfile.TemporaryDirectory() as d:
            log = nexus.AuditLog(Path(d) / "a.jsonl", Path(d) / "head.json", service_id="vireax-console")
            log.append("nexus.run.requested", {"n": 1, "f": 0.25, "s": "VIREÁX ✓"}, transaction_id="console_x")
            log.append("memory.add", {"content_sha256": "0" * 64, "chars": 7})
            script = (f'import {{ JsonlAuditStore }} from "{il}/contracts/src/jsonl-audit-store.ts";'
                      f'const s = new JsonlAuditStore("{d}/a.jsonl", "{d}/head.json", "vireax-console");'
                      'const e = await s.readEvents(); console.log(JSON.stringify({n: e.length, head: e.at(-1).hash}));')
            out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertEqual(json.loads(out.stdout), {"n": 2, "head": log.head()["hash"]})


class Durability(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.d = Path(self.dir.name)
        self.log_path, self.head_path = self.d / "audit.jsonl", self.d / "safe" / "head.json"

    def tearDown(self):
        self.dir.cleanup()

    def fresh(self):
        return nexus.AuditLog(self.log_path, self.head_path)

    def write_three(self):
        log = self.fresh()
        for i in range(3):
            log.append("e", {"i": i}, transaction_id=f"run{i}")
        return log

    def test_survives_restart_and_reports_pass(self):
        head = self.write_three().head()
        again = self.fresh()
        self.assertIsNone(again.failure)
        self.assertEqual(again.head(), head)
        self.assertEqual(again.status()["status"], nexus.PASS)
        self.assertFalse(again.status()["checkpoint_colocated"])
        self.assertEqual(oct(self.log_path.stat().st_mode & 0o777), "0o600")

    def test_edited_payload_fails_closed(self):
        self.write_three()
        lines = self.log_path.read_text().splitlines()
        e = json.loads(lines[1]); e["payload"]["i"] = 99; lines[1] = json.dumps(e)
        self.log_path.write_text("\n".join(lines) + "\n")
        log = self.fresh()
        self.assertEqual(log.failure, "audit_hash_mismatch")
        with self.assertRaises(nexus.AuditError):
            log.append("e", {})
        self.assertEqual(log.status()["status"], nexus.FAIL)

    def test_removed_event_breaks_chain(self):
        self.write_three()
        lines = self.log_path.read_text().splitlines()
        self.log_path.write_text("\n".join([lines[0], lines[2]]) + "\n")
        self.assertIn(self.fresh().failure, ("audit_sequence_invalid", "audit_chain_broken"))

    def test_truncated_tail_is_caught_by_separate_checkpoint(self):
        self.write_three()
        lines = self.log_path.read_text().splitlines()
        self.log_path.write_text("\n".join(lines[:2]) + "\n")
        self.assertEqual(self.fresh().failure, "audit_head_mismatch")

    def test_emptied_log_with_checkpoint_is_caught(self):
        self.write_three()
        self.log_path.write_text("")
        self.assertEqual(self.fresh().failure, "audit_head_mismatch")

    def test_partial_last_line_and_missing_checkpoint(self):
        self.write_three()
        with open(self.log_path, "a") as f:
            f.write('{"half":')
        self.assertEqual(self.fresh().failure, "audit_partial_final_record")
        self.log_path.write_text(self.log_path.read_text().rsplit("\n", 1)[0] + "\n")
        self.head_path.unlink()
        self.assertEqual(self.fresh().failure, "audit_checkpoint_missing")

    def test_verify_rereads_disk(self):
        log = self.write_three()
        self.assertTrue(log.verify()["valid"])
        lines = self.log_path.read_text().splitlines()
        e = json.loads(lines[0]); e["eventType"] = "forged"; lines[0] = json.dumps(e)
        self.log_path.write_text("\n".join(lines) + "\n")
        self.assertFalse(log.verify()["valid"])

    def test_unwritable_storage_refuses_and_stays_refused(self):
        if os.geteuid() == 0:
            self.skipTest("root ignores directory permissions")
        ro = self.d / "ro"; ro.mkdir(); os.chmod(ro, 0o500)
        try:
            log = nexus.AuditLog(ro / "a.jsonl", ro / "h.json")
            with self.assertRaises(nexus.AuditError) as cm:
                log.append("e", {})
            self.assertEqual(cm.exception.code, "audit_write_failed")
            self.assertEqual(log.head()["sequence"], 0)
        finally:
            os.chmod(ro, 0o700)

    def test_write_failure_is_fail_closed(self):
        log = self.fresh()
        log.log_path = self.d / "missing-dir-is-a-file"
        log.log_path.write_text("x"); os.chmod(log.log_path, 0o000)
        log.log_path = log.log_path / "a.jsonl"      # parent is a file: open() must fail, as root too
        with self.assertRaises(nexus.AuditError):
            log.append("e", {})
        self.assertEqual(log.failure, "audit_write_failed")
        with self.assertRaises(nexus.AuditError):
            log.append("e", {})

    def test_non_json_payload_writes_nothing(self):
        log = self.fresh()
        with self.assertRaises(nexus.AuditError):
            log.append("e", {"x": math.nan})
        self.assertFalse(self.log_path.exists())
        self.assertIsNone(log.failure)

    def test_duplicate_runs_are_detected_across_restarts(self):
        log = self.fresh()
        self.assertTrue(log.claim_run("console_a"))
        self.assertFalse(log.claim_run("console_a"))
        log.append("nexus.run.requested", {}, transaction_id="console_a")
        self.assertFalse(self.fresh().claim_run("console_a"))
        log.release_run("console_b")   # releasing an unknown id is harmless
        self.assertTrue(self.fresh().claim_run("console_b"))


class RunSummary(unittest.TestCase):
    RESULT = {
        "run_id": "console_1", "outcome": "completed", "answer": "SECRET ANSWER TEXT", "authority": "ADVISORY_ONLY",
        "execution_performed": False,
        "calls": [{"stage": "mirror", "model_id": "anthropic/claude-opus-5-5", "receipt_ref": "r1", "outcome": "completed",
                   "input_tokens": 1, "output_tokens": 2, "charged_usd": 0.01, "prompt": "SECRET PROMPT"},
                  {"stage": "critic", "model_id": "anthropic/claude-opus-5-5", "receipt_ref": "r2", "outcome": "completed"}],
        "objection_ledger": [{"id": "O1", "text": "SECRET OBJECTION", "status": "upheld"},
                             {"id": "O2", "text": "x", "status": "unresolved"}],
        "verification": {"level": "model-review-only", "calculations": [{"status": "match"}, {"status": "mismatch"}],
                         "module_checks": [{"status": "completed"}, {"status": "approval_required"}], "not_verified": ["a"]},
        "memory_proposals": [{"text": "SECRET MEMORY"}], "cost_usd": {"charged": 0.01},
    }

    def test_keeps_proofs_not_content(self):
        s = nexus.run_summary(self.RESULT)
        text = nexus.canonical_json(s)
        for secret in ("SECRET ANSWER", "SECRET PROMPT", "SECRET OBJECTION", "SECRET MEMORY"):
            self.assertNotIn(secret, text)
        self.assertEqual(s["answer_sha256"], nexus.content_hash("SECRET ANSWER TEXT"))
        self.assertEqual([c["receipt_ref"] for c in s["calls"]], ["r1", "r2"])
        self.assertEqual(s["independence"], "single_model")
        self.assertEqual(s["objections"], {"upheld": 1, "unresolved": 1})
        self.assertEqual(s["calculations"], {"total": 2, "mismatched": 1})
        self.assertEqual(s["module_checks"], {"completed": 1, "approval_required": 1})
        self.assertFalse(s["execution_performed"])

    def test_malformed_results_do_not_crash(self):
        for bad in (None, "x", {"calls": "nope", "objection_ledger": [1, None], "verification": []}):
            s = nexus.run_summary(bad)
            self.assertEqual(s["independence"], "no_calls")
            nexus.canonical_json(s)


class StatusVocabulary(unittest.TestCase):
    class Down:
        url, token = "http://127.0.0.1:9", "t"

        def health(self):
            return {"ok": False, "error": "unreachable"}

    class Research:
        def summary(self):
            return []

    def test_unreachable_services_are_unavailable_never_pass(self):
        with tempfile.TemporaryDirectory() as d:
            log = nexus.AuditLog(Path(d) / "a.jsonl")
            st = nexus.integration_status(log, self.Down(), self.Down(), self.Research(), {"data_class": "internal"})
        self.assertEqual(st["components"]["orchestration"]["status"], nexus.UNAVAILABLE)
        self.assertEqual(st["components"]["router"]["status"], nexus.UNAVAILABLE)
        self.assertEqual(st["components"]["verification_registry"]["status"], nexus.SKIPPED)
        self.assertEqual(st["vertical_slice"], nexus.FAIL)
        self.assertTrue(st["components"]["audit"]["checkpoint_colocated"])

    def test_router_with_no_ready_models_is_not_pass(self):
        class Up:
            url, token = "http://x", "t"

            def health(self):
                return {"ok": True, "models_ready": 0}
        with tempfile.TemporaryDirectory() as d:
            st = nexus.integration_status(nexus.AuditLog(Path(d) / "a.jsonl"), Up(), Up(), self.Research(), {})
        self.assertEqual(st["components"]["orchestration"]["status"], nexus.PASS)
        self.assertEqual(st["components"]["router"]["status"], nexus.UNAVAILABLE)
        self.assertEqual(st["vertical_slice"], nexus.FAIL)


if __name__ == "__main__":
    unittest.main()
