"""Tests for the Super Observer (VSO-001), one group per row of the spec's test plan."""
import itertools
import json
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import observer as ob  # noqa: E402
from observer import ObserverError, PixelRegistry as PR  # noqa: E402

T0 = "2026-10-25T01:00:00+00:00"


def clock():
    return T0


def rec(id, claim="Unitary evolution preserves the spectrum of rho", label="HYPOTHESIS",
        provenance="DERIVATION", sources=(), scope="closed quantum systems", method=None):
    return ob.EvidenceRecord.create(id=id, claim=claim, label=label, provenance=provenance,
                                    source_ids=list(sources), scope=scope, created_at=T0, method=method).to_dict()


def make(rules=(), **kw):
    policy = ob.Policy(id="nexus-policy", version="1", rules=tuple(rules))
    return ob.SuperObserver(policy, clock=clock,
                            components=("vireax", "mirrorme", "mirrorme-vireax", "router"), **kw)


def creq(id="c1", action="ROUTE_REPORT", by="vireax", target="router", evidence=(), policy="nexus-policy"):
    return {"id": id, "action": action, "requestedBy": by, "target": target,
            "evidenceIds": list(evidence), "policyId": policy, "reason": "test"}


class PixelTests(unittest.TestCase):
    def test_enumeration(self):
        seen = {PR.encode(x, y, z) for x, y, z in itertools.product(range(8), repeat=3)}
        self.assertEqual(len(seen), 512)
        self.assertEqual(seen, set(range(512)))
        self.assertEqual(list(PR.indices()), list(range(512)))

    def test_round_trip(self):
        for x, y, z in itertools.product(range(8), repeat=3):
            self.assertEqual(PR.decode(PR.encode(x, y, z)), (x, y, z))
        for i in range(512):
            self.assertEqual(PR.encode(*PR.decode(i)), i)

    def test_invalid_rejected_not_clamped(self):
        for bad in [(-1, 0, 0), (8, 0, 0), (0, 0, 8), (1.0, 0, 0), ("1", 0, 0), (True, 0, 0), (None, 0, 0)]:
            with self.assertRaises(ObserverError, msg=bad):
                PR.encode(*bad)
        for bad in [-1, 512, 3.0, "7", False]:
            with self.assertRaises(ObserverError, msg=bad):
                PR.decode(bad)

    def test_neighbours_need_explicit_topology(self):
        with self.assertRaises(ObserverError):
            PR.neighbours(0, None)
        centre = PR.encode(3, 3, 3)
        self.assertEqual(len(PR.neighbours(centre, "face")), 6)
        self.assertEqual(len(PR.neighbours(centre, "edge")), 18)
        self.assertEqual(len(PR.neighbours(centre, "corner")), 26)
        self.assertEqual(len(PR.neighbours(0, "face")), 3)
        self.assertEqual(len(PR.neighbours(0, "corner")), 7)

    def test_neighbours_symmetric(self):
        for topo in PR.TOPOLOGIES:
            for i in range(512):
                for j in PR.neighbours(i, topo):
                    self.assertIn(i, PR.neighbours(j, topo))


class EvidenceSchemaTests(unittest.TestCase):
    def test_invalid_label_rejected(self):
        d = rec("e1")
        d["label"] = "PROBABLY"
        with self.assertRaises(ObserverError):
            ob.EvidenceRecord.from_dict(d)

    def test_missing_provenance_rejected(self):
        d = rec("e1")
        del d["provenance"]
        with self.assertRaises(ObserverError):
            ob.EvidenceRecord.from_dict(d)

    def test_bad_ids_and_timestamps_rejected(self):
        for field, value in [("id", ""), ("id", "has space"), ("createdAt", "yesterday"),
                             ("createdAt", "2026-10-25T01:00:00"), ("createdAt", "2026-02-30T01:00:00Z")]:
            d = rec("e1")
            d[field] = value
            with self.assertRaises(ObserverError, msg=(field, value)):
                ob.EvidenceRecord.from_dict(d)

    def test_tampered_content_hash_rejected(self):
        d = rec("e1")
        d["claim"] = "something else"
        with self.assertRaises(ObserverError):
            ob.EvidenceRecord.from_dict(d)

    def test_unknown_source_rejected_and_audited(self):
        o = make()
        with self.assertRaises(ObserverError):
            o.receive("stranger", rec("e1"))
        self.assertEqual(o.audit.records()[-1]["eventType"], "REJECTED")

    def test_canonical_encoding_is_key_order_independent(self):
        self.assertEqual(ob.sha256({"a": 1, "b": [1, "é"]}), ob.sha256({"b": [1, "é"], "a": 1}))
        with self.assertRaises(ValueError):
            ob.canonical({"x": float("nan")})


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.o = make()
        self.o.receive("vireax", rec("obs1", claim="Eigenvalues measured before and after U", provenance="OBSERVATION"))
        self.o.receive("vireax", rec("inf1", claim="A model said so", provenance="INFERENCE"))
        self.o.receive("vireax", rec("h1"))

    def _result(self, outcome="PASS", evidence=("obs1",), checks=("spectrum compared",), method="numeric check",
                limitations=()):
        return ob.VerificationResult("v1", outcome, tuple(checks), tuple(evidence), tuple(limitations), method)

    def test_cannot_establish_without_verification(self):
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "ESTABLISHED", None)

    def test_model_statement_alone_is_not_verification(self):
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "ESTABLISHED", self._result(evidence=("inf1",)))

    def test_missing_method_or_checks_refused(self):
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "SUPPORTED", self._result(method=None))
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "SUPPORTED", self._result(checks=()))

    def test_limitations_cap_at_supported(self):
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "ESTABLISHED", self._result(limitations=("n=1",)))
        new = self.o.recommend_label("h1", "SUPPORTED", self._result(limitations=("n=1",)))
        self.assertEqual(new.label, "SUPPORTED")

    def test_valid_promotion_keeps_old_record_and_audits(self):
        new = self.o.recommend_label("h1", "ESTABLISHED", self._result())
        self.assertEqual(self.o.records["h1"].label, "HYPOTHESIS")
        self.assertEqual(new.label, "ESTABLISHED")
        self.assertIn("obs1", new.source_ids)
        last = self.o.audit.records()[-1]
        self.assertEqual(last["eventType"], "LABEL_RECOMMENDED")
        self.assertEqual(last["data"]["evidence"], ["obs1"])
        self.assertEqual(last["data"]["method"], "numeric check")

    def test_refuted_needs_fail(self):
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "REFUTED", self._result(outcome="PASS"))
        self.assertEqual(self.o.recommend_label("h1", "REFUTED", self._result(outcome="FAIL")).label, "REFUTED")

    def test_supported_claim_needs_a_source(self):
        with self.assertRaises(ObserverError):
            self.o.receive("vireax", rec("s1", label="ESTABLISHED"))


class ConflictTests(unittest.TestCase):
    def test_conflict_preserved_and_surfaced(self):
        o = make()
        o.receive("vireax", rec("obs1", claim="obs", provenance="OBSERVATION"))
        o.receive("vireax", rec("a", label="SUPPORTED", sources=["obs1"]))
        o.receive("mirrorme", rec("b", claim="  UNITARY evolution preserves the spectrum of rho ", label="REFUTED",
                                  sources=["obs1"]))
        self.assertIn("a", o.records)
        self.assertIn("b", o.records)
        conflicts = o.open_conflicts()
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(sorted(conflicts[0].record_ids), ["a", "b"])
        self.assertIn("CONFLICT", [r["eventType"] for r in o.audit.records()])

    def test_different_scope_is_not_a_conflict(self):
        o = make()
        o.receive("vireax", rec("obs1", claim="obs", provenance="OBSERVATION"))
        o.receive("vireax", rec("a", label="SUPPORTED", sources=["obs1"]))
        o.receive("vireax", rec("b", label="REFUTED", sources=["obs1"], scope="open systems"))
        self.assertEqual(o.open_conflicts(), [])


class PermissionTests(unittest.TestCase):
    def test_unauthorised_coordination_rejected(self):
        o = make()
        calls = []
        out = o.coordinate(creq(), executor=lambda r: calls.append(r))
        self.assertEqual(out["status"], "DENIED")
        self.assertEqual(calls, [])

    def test_allowed_by_rule(self):
        o = make(rules=[ob.Rule("vireax", "ROUTE_REPORT", "router")])
        out = o.coordinate(creq(), executor=lambda r: "routed")
        self.assertEqual(out, {"status": "DONE", "result": "routed"})

    def test_wrong_policy_id_rejected(self):
        o = make(rules=[ob.Rule("*", "ROUTE_REPORT", "*")])
        self.assertEqual(o.coordinate(creq(policy="other"), executor=lambda r: 1)["status"], "DENIED")

    def test_checked_at_execution_time(self):
        o = make(rules=[ob.Rule("vireax", "ROUTE_REPORT", "router")])
        request = creq()
        o.policy = ob.Policy(id="nexus-policy", version="2", rules=())  # permission withdrawn after creation
        self.assertEqual(o.coordinate(request, executor=lambda r: 1)["status"], "DENIED")

    def test_state_change_is_only_proposed(self):
        o = make(rules=[ob.Rule("vireax", "PROPOSE_STATE_CHANGE", "router")])
        calls = []
        out = o.coordinate(creq(action="PROPOSE_STATE_CHANGE"), executor=lambda r: calls.append(r))
        self.assertEqual(out["status"], "PROPOSED")
        self.assertEqual(calls, [])

    def test_invalid_action_and_unknown_evidence_rejected(self):
        o = make(rules=[ob.Rule("*", "ROUTE_REPORT", "*")])
        with self.assertRaises(ObserverError):
            o.coordinate(creq(action="REWRITE_STATE"))
        with self.assertRaises(ObserverError):
            o.coordinate(creq(evidence=["nope"]))


class ProtectedBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.o = make(rules=[ob.Rule("*", "ROUTE_REPORT", "*")])
        self.o.register_component("mirrorme.memory")
        self.o.register_component("civilisationone.publish")

    def test_user_memory_needs_approval(self):
        self.assertEqual(self.o.coordinate(creq(target="mirrorme.memory"), executor=lambda r: 1)["status"], "DENIED")
        self.assertEqual(self.o.coordinate(creq(id="c2", target="mirrorme.memory"), executor=lambda r: 1,
                                           approvals={"user-memory-approval"})["status"], "DONE")

    def test_publication_blocked_without_authorisation(self):
        self.assertEqual(self.o.coordinate(creq(target="civilisationone.publish"),
                                           executor=lambda r: 1)["status"], "DENIED")
        self.assertEqual(self.o.coordinate(creq(id="c2", target="civilisationone.publish"), executor=lambda r: 1,
                                           approvals={"user-memory-approval"})["status"], "DENIED")


class FailureHandlingTests(unittest.TestCase):
    def setUp(self):
        self.o = make()
        self.o.receive("vireax", rec("h1"))

    def _run(self, fn):
        self.o.register_verifier("v", fn)
        return self.o.verify("h1", "v", "req1")

    def test_exception_is_not_pass(self):
        def boom(r, rel):
            raise RuntimeError("solver crashed")
        res = self._run(boom)
        self.assertEqual(res.outcome, "INCONCLUSIVE")
        self.assertIn("solver crashed", res.limitations[0])

    def test_malformed_result_is_not_pass(self):
        for bad in [None, "PASS", {"outcome": "pass"}, {}]:
            self.assertEqual(self._run(lambda r, rel, b=bad: b).outcome, "INCONCLUSIVE", bad)

    def test_pass_without_checks_downgraded(self):
        self.assertEqual(self._run(lambda r, rel: {"outcome": "PASS"}).outcome, "INCONCLUSIVE")

    def test_inconclusive_stays_inconclusive(self):
        res = self._run(lambda r, rel: {"outcome": "INCONCLUSIVE", "checks": ["x"]})
        self.assertEqual(res.outcome, "INCONCLUSIVE")
        with self.assertRaises(ObserverError):
            self.o.recommend_label("h1", "SUPPORTED", res)

    def test_failed_coordination_is_reported(self):
        o = make(rules=[ob.Rule("*", "ROUTE_REPORT", "*")])
        def fail(r):
            raise RuntimeError("router down")
        self.assertEqual(o.coordinate(creq(), executor=fail)["status"], "FAILED")
        self.assertEqual(o.coordinate(creq(id="c2"))["status"], "FAILED")


class ReplayTests(unittest.TestCase):
    def _session(self, seed):
        rnd = random.Random(seed)
        o = make(rules=[ob.Rule("vireax", "ROUTE_REPORT", "router")])
        o.receive("vireax", rec("obs1", claim="obs", provenance="OBSERVATION"))
        o.receive("vireax", rec("h1"))
        o.register_verifier("v", lambda r, rel: {"outcome": rnd.choice(["PASS", "FAIL"]), "checks": ["c"],
                                                 "evidenceIds": ["obs1"], "method": "m"})
        res = o.verify("h1", "v", "r1")
        try:
            o.recommend_label("h1", "SUPPORTED", res)
        except ObserverError:
            pass
        o.coordinate(creq(), executor=lambda r: "ok")
        o.coordinate(creq(id="c2", by="mirrorme"), executor=lambda r: "ok")
        return o.audit.records()

    def test_identical_inputs_identical_decisions(self):
        self.assertEqual(self._session(7), self._session(7))
        self.assertEqual(json.dumps(self._session(7), sort_keys=True), json.dumps(self._session(7), sort_keys=True))


class AuditTests(unittest.TestCase):
    def _log(self):
        o = make()
        for i in range(4):
            o.receive("vireax", rec(f"e{i}", claim=f"claim {i}"))
        return o.audit

    def test_valid_chain(self):
        self.assertEqual(ob.AuditLog.verify(self._log().records()), (True, "ok"))

    def test_modified_record_fails(self):
        recs = self._log().records()
        recs[1]["data"] = dict(recs[1]["data"], label="ESTABLISHED")
        self.assertFalse(ob.AuditLog.verify(recs)[0])

    def test_reordered_records_fail(self):
        recs = self._log().records()
        recs[1], recs[2] = recs[2], recs[1]
        self.assertFalse(ob.AuditLog.verify(recs)[0])

    def test_deleted_record_fails(self):
        recs = self._log().records()
        del recs[1]
        self.assertFalse(ob.AuditLog.verify(recs)[0])

    def test_every_entry_names_policy_version(self):
        for r in self._log().records():
            self.assertEqual((r["data"]["policy"], r["data"]["policyVersion"]), ("nexus-policy", "1"))

    def test_file_log_persists_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "audit.jsonl")
            o = make(audit=ob.AuditLog(path))
            o.receive("vireax", rec("e1"))
            o.receive("vireax", rec("e2", claim="other"))
            self.assertEqual(len(ob.AuditLog(path).records()), len(o.audit.records()))
            with open(path, encoding="utf-8") as f:
                lines = f.readlines()
            lines[0] = lines[0].replace("HYPOTHESIS", "ESTABLISHED")
            with open(path, "w", encoding="utf-8") as f:
                f.writelines(lines)
            with self.assertRaises(ObserverError):
                ob.AuditLog(path)


if __name__ == "__main__":
    unittest.main()
