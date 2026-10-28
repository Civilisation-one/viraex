"""Memory transactions bound to VXP-INT-001: parity with transitions.ts, approval binding, fail-closed commits,
readback verification, redaction on delete, persistence and tamper detection."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import memtx  # noqa: E402
import nexus  # noqa: E402
import reasoner  # noqa: E402

VECTORS = json.loads((HERE / "fixtures" / "memory_transition_vectors_vxp_int_001.json").read_text("utf-8"))
IL = os.environ.get("CIV_IL_DIR")
NEEDS_IL = unittest.skipUnless(shutil.which("node") and IL, "set CIV_IL_DIR to a civ-intelligence-layer checkout")


class TransitionParity(unittest.TestCase):
    """Vectors produced by contracts/src/transitions.ts at civ-intelligence-layer@7b0a88a."""

    def test_every_case_matches_typescript(self):
        tx = VECTORS["transaction"]
        for c in VECTORS["cases"]:
            got = memtx.transition(dict(tx, state=c["state"]), c["event"], VECTORS["contexts"][c["context"]])
            self.assertEqual(got, c["result"], c)
        self.assertEqual(len(VECTORS["cases"]), 16 * 9 * 9)

    def test_decision_status_matches_typescript(self):
        for state, status in VECTORS["decisionStatus"].items():
            self.assertEqual(memtx.decision_status(state), status)

    def test_edges_cover_the_nine_states(self):
        self.assertEqual(set(memtx.EDGES), set(memtx.STATES))

    @NEEDS_IL
    def test_vectors_are_current(self):
        out = subprocess.run(["node", str(HERE / "tools" / "memory_transition_vectors.mjs"), str(Path(IL).resolve())],
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), VECTORS, "transitions.ts changed: regenerate the fixture")


class Recorder:
    """Audit callback that records like nexus.AuditLog and can be made to fail at a given call."""

    def __init__(self, d, fail_on=None):
        self.log = nexus.AuditLog(Path(d) / "audit.jsonl", Path(d) / "head.json")
        self.fail_on, self.calls = fail_on, 0

    def __call__(self, event_type, payload, transaction_id=None):
        self.calls += 1
        if self.fail_on and (self.fail_on == event_type or self.fail_on == self.calls):
            raise nexus.AuditError("audit_write_failed")
        return self.log.append(event_type, payload, actor_id="console-owner", transaction_id=transaction_id)

    def types(self, tx_id):
        return [e["eventType"] for e in self.log.events if e.get("transactionId") == tx_id]


class StoreTransactions(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.d = self.dir.name
        self.path = os.path.join(self.d, "reasoner.json")
        self.st = reasoner.Store(self.path)
        self.audit = Recorder(self.d)

    def tearDown(self):
        self.dir.cleanup()

    def propose(self, text="prefers SI units"):
        return self.st.propose([{"text": text, "why": "said so"}], source="q", audit=self.audit)[0]

    def tx(self, tid):
        return next(t for t in self.st.data["memory_tx"] if t["id"] == tid)

    def test_proposal_opens_a_model_transaction_and_changes_no_memory(self):
        p = self.propose()
        tx = self.tx(p["tx"])
        self.assertEqual((tx["state"], tx["proposerId"]), ("proposed", "model:vireax-reason"))
        self.assertEqual(tx["contentSha256"], memtx.content_sha256(tx["content"]))
        self.assertEqual(self.st.approved_memory(), [])
        self.assertEqual(self.audit.types(tx["id"]), ["memory.proposed"])

    def test_approval_binds_member_content_and_policy(self):
        p = self.propose()
        view = self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        m = view["approved"][0]
        tx = self.tx(p["tx"])
        self.assertEqual((m["id"], m["tx"], tx["state"]), (p["memory_id"], tx["id"], "committed"))
        a = next(x for x in self.st.data["memory_approvals"] if x["id"] == tx["approvalId"])
        self.assertEqual((a["approverId"], a["action"], a["resourceId"], a["resourceContentSha256"], a["policyVersion"]),
                         ("console-owner", "commit", tx["id"], tx["contentSha256"], memtx.POLICY_VERSION))
        self.assertEqual(a["scope"], ["commit", tx["id"]])
        self.assertEqual(self.audit.types(tx["id"]), ["memory.proposed", "memory.approval", "memory.approve", "memory.verify"])
        self.assertEqual(len(tx["auditEventIds"]), 4)
        self.assertEqual(self.st.data["memory_verifications"][-1]["status"], "pass")
        self.assertTrue(self.st.memory_integrity()["ok"])

    def test_member_edit_supersedes_the_model_proposal(self):
        p = self.propose()
        self.st.memory_action({"action": "approve", "id": p["id"], "text": "prefers SI units, always"}, audit=self.audit)
        old = self.tx(p["tx"])
        new = self.tx(self.st.data["memory"][0]["tx"])
        self.assertEqual(old["state"], "rejected")
        self.assertEqual((new["state"], new["proposerId"]), ("committed", "console-owner"))
        approval_ev = next(e for e in self.audit.log.events if e["eventType"] == "memory.approval")
        self.assertEqual(approval_ev["payload"]["supersedes"], old["id"])

    def test_no_change_without_the_approval_record(self):
        p = self.propose()
        before = Path(self.path).read_text("utf-8")
        with self.assertRaises(nexus.AuditError):
            self.st.memory_action({"action": "approve", "id": p["id"]}, audit=Recorder(self.d + "/x", "memory.approval"))
        self.assertEqual(self.st.approved_memory(), [])
        self.assertEqual(self.tx(p["tx"])["state"], "proposed")
        self.assertEqual(self.st.data["memory_approvals"], [])
        self.assertEqual(Path(self.path).read_text("utf-8"), before)

    def test_no_change_without_the_commit_record(self):
        p = self.propose()
        with self.assertRaises(nexus.AuditError):
            self.st.memory_action({"action": "approve", "id": p["id"]}, audit=Recorder(self.d + "/y", "memory.approve"))
        self.assertEqual(self.st.approved_memory(), [])
        self.assertEqual(self.tx(p["tx"])["state"], "proposed")

    def test_only_the_member_approves_and_never_a_model(self):
        p = self.propose()
        for who in ("model:vireax-reason", "someone-else"):
            with self.assertRaises(memtx.TransactionError) as e:
                self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit, member_id=who)
            self.assertEqual(e.exception.code, "approver_not_authorised")
        model_store = reasoner.Store(os.path.join(self.d, "m.json"), member_id="model:x")
        q = model_store.propose([{"text": "t"}], "q")[0]
        with self.assertRaises(memtx.TransactionError) as e:
            model_store.memory_action({"action": "approve", "id": q["id"]})
        self.assertEqual(e.exception.code, "model_cannot_approve")
        self.assertEqual(self.st.approved_memory(), [])

    def test_failed_save_restores_state_and_is_recorded(self):
        p = self.propose()
        real = self.st.save

        def broken():
            raise OSError("disk full")
        self.st.save = broken
        with self.assertRaises(OSError):
            self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        self.st.save = real
        self.assertEqual(self.st.approved_memory(), [])
        self.assertEqual(self.tx(p["tx"])["state"], "proposed")
        self.assertIn("memory.commit_failed", self.audit.types(p["tx"]))

    def test_readback_failure_requires_recovery(self):
        p = self.propose()
        self.st.save = lambda: None   # nothing reaches the disk
        self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        self.assertEqual(self.tx(p["tx"])["state"], "recovery_required")
        ver = self.st.data["memory_verifications"][-1]
        self.assertEqual((ver["status"], ver["reasonCode"]), ("fail", "readback_transaction_mismatch"))
        integ = self.st.memory_integrity()
        self.assertFalse(integ["ok"])
        self.assertEqual(integ["recovery_required"], [p["tx"]])

    def test_delete_leaves_no_text_behind(self):
        self.st.memory_action({"action": "add", "text": "SECRET-NOTE alpha"}, audit=self.audit)
        mid = self.st.data["memory"][0]["id"]
        self.st.memory_action({"action": "edit", "id": mid, "text": "SECRET-NOTE beta"}, audit=self.audit)
        self.st.memory_action({"action": "delete", "id": mid}, audit=self.audit)
        self.assertNotIn("SECRET-NOTE", Path(self.path).read_text("utf-8"))
        self.assertNotIn("SECRET-NOTE", (Path(self.d) / "audit.jsonl").read_text("utf-8"))
        integ = self.st.memory_integrity()
        self.assertTrue(integ["ok"], integ)
        self.assertEqual((integ["transactions"], integ["redacted"]), (3, 2))
        self.assertTrue(all(t["state"] == "committed" for t in self.st.data["memory_tx"]))

    def test_clear_closes_open_proposals(self):
        self.st.memory_action({"action": "add", "text": "a"}, audit=self.audit)
        p = self.propose("b")
        self.st.memory_action({"action": "clear"}, audit=self.audit)
        self.assertEqual(self.tx(p["tx"])["state"], "rejected")
        self.assertEqual(self.st.memory_view(), {"approved": [], "pending": []})
        self.assertTrue(self.st.memory_integrity()["ok"])

    def test_reject_closes_the_transaction(self):
        p = self.propose()
        self.st.memory_action({"action": "reject", "id": p["id"]}, audit=self.audit)
        self.assertEqual(self.tx(p["tx"])["state"], "rejected")
        self.assertEqual(self.audit.types(p["tx"]), ["memory.proposed", "memory.reject"])

    def test_survives_restart_and_detects_tampering(self):
        p = self.propose()
        self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        again = reasoner.Store(self.path)
        self.assertEqual(again.approved_memory(), self.st.approved_memory())
        self.assertTrue(again.memory_integrity()["ok"])
        raw = json.loads(Path(self.path).read_text("utf-8"))
        raw["memory"][0]["text"] = "prefers imperial units"   # changed outside the app
        Path(self.path).write_text(json.dumps(raw), "utf-8")
        integ = reasoner.Store(self.path).memory_integrity()
        self.assertEqual((integ["ok"], integ["memory_content_mismatch"]), (False, [p["memory_id"]]))
        raw["memory"][0]["text"] = "prefers SI units"
        raw["memory_tx"][0]["content"]["text"] = "prefers imperial units"
        Path(self.path).write_text(json.dumps(raw), "utf-8")
        integ = reasoner.Store(self.path).memory_integrity()
        self.assertEqual((integ["ok"], integ["hash_mismatch"]), (False, [p["tx"]]))

    def test_items_from_before_transactions_are_reported_not_assumed(self):
        Path(self.path).write_text(json.dumps({"memory": [{"id": "m_old", "text": "old"}],
                                               "proposals": [{"id": "p_old", "text": "legacy", "source": "q"}]}), "utf-8")
        st = reasoner.Store(self.path)
        self.assertEqual(st.memory_integrity()["legacy_untracked"], ["m_old"])
        st.memory_action({"action": "approve", "id": "p_old"}, audit=self.audit)
        tx = st.data["memory_tx"][-1]
        self.assertEqual((tx["state"], tx["proposerId"]), ("committed", "model:vireax-reason"))

    def test_evicted_proposals_are_closed(self):
        first = self.propose("item 0")
        for i in range(1, 51):
            self.st.propose([{"text": f"item {i}"}], "q")
        self.assertEqual(self.tx(first["tx"])["state"], "rejected")
        self.assertEqual(len(self.st.data["proposals"]), 50)

    def test_listing_carries_hashes_not_text(self):
        p = self.propose("PRIVATE-X")
        self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        v = self.st.transactions_view()
        self.assertNotIn("PRIVATE-X", json.dumps(v))
        self.assertEqual(v["transactions"][0]["status"], "committed")

    @NEEDS_IL
    def test_records_validate_against_the_shared_schemas_and_validators(self):
        import jsonschema
        p = self.propose()
        self.st.memory_action({"action": "approve", "id": p["id"]}, audit=self.audit)
        schemas = Path(IL).resolve() / "contracts" / "schemas"
        pairs = [("memory-transaction", t) for t in self.st.data["memory_tx"]] + \
                [("approval-record", a) for a in self.st.data["memory_approvals"]] + \
                [("verification-result", v) for v in self.st.data["memory_verifications"]]
        for name, rec in pairs:
            schema = json.loads((schemas / f"{name}.schema.json").read_text("utf-8"))
            jsonschema.validate(rec, schema, format_checker=jsonschema.FormatChecker())
        recs = Path(self.d) / "records.json"
        recs.write_text(json.dumps([r for _, r in pairs]), "utf-8")
        script = (f'import {{ validateContract }} from "{Path(IL).resolve()}/contracts/src/validate.ts";'
                  f'import {{ readFileSync }} from "node:fs";'
                  f'const r = JSON.parse(readFileSync("{recs}", "utf8")).map(validateContract);'
                  'console.log(JSON.stringify(r));')
        out = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(all(r["valid"] for r in json.loads(out.stdout)), out.stdout)


if __name__ == "__main__":
    unittest.main()
