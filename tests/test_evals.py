"""The evaluation harness: frozen rules, honest verdicts, every case counted, and a T4 suite that fails
when the defences it tests are removed."""
import copy
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import memtx  # noqa: E402
import reasoner  # noqa: E402
from evals import harness, run, t4_memory_integrity  # noqa: E402

SPEC = harness.load_spec()


def preds(test, items, role="candidate", spec=SPEC):
    return {"test": test, "rules_hash": harness.rules_hash(spec, test), "system": role, "role": role, "predictions": items}


def t3_data(n=120):
    cases = [{"id": f"c{i}", "claim": f"claim {i}", "truth": i % 2 == 0} for i in range(n)]
    good = [{"id": c["id"], "status": "supported" if c["truth"] else "contradicted",
             "confidence": 0.95 if c["truth"] else 0.05} for c in cases]
    coin = [{"id": c["id"], "status": "hypothesis", "confidence": 0.5} for c in cases]
    return {"test": "T3", "dataset_version": "synthetic", "cases": cases}, good, coin


class Rules(unittest.TestCase):
    def test_spec_defines_t1_to_t5_with_thresholds(self):
        self.assertEqual(sorted(SPEC["tests"]), ["T1", "T2", "T3", "T4", "T5"])
        for t in SPEC["tests"].values():
            self.assertGreater(t["min_n"], 0)
            self.assertTrue(t["metrics"])
            if t["kind"] == "model":
                self.assertIn("beat_baseline_on", t)

    def test_changing_a_threshold_changes_the_rules_hash(self):
        changed = copy.deepcopy(SPEC)
        changed["tests"]["T3"]["metrics"]["ece"]["value"] = 0.2
        self.assertNotEqual(harness.rules_hash(SPEC, "T3"), harness.rules_hash(changed, "T3"))
        self.assertEqual(harness.rules_hash(SPEC, "T1"), harness.rules_hash(changed, "T1"))   # other tests unaffected

    def test_predictions_made_under_other_rules_are_refused(self):
        data, good, _ = t3_data()
        stale = dict(preds("T3", good), rules_hash="0" * 16)
        with self.assertRaises(harness.EvalError):
            harness.score_model_test(SPEC, "T3", data, stale)

    def test_baseline_file_must_say_it_is_a_baseline(self):
        data, good, coin = t3_data()
        with self.assertRaises(harness.EvalError):
            harness.score_model_test(SPEC, "T3", data, preds("T3", good), preds("T3", coin, role="candidate"))


class Verdicts(unittest.TestCase):
    def test_small_samples_are_inconclusive_even_when_perfect(self):
        data, good, coin = t3_data(10)
        r = harness.score_model_test(SPEC, "T3", data, preds("T3", good), preds("T3", coin, "baseline"))
        self.assertEqual(r["verdict"], harness.INCONCLUSIVE)

    def test_no_baseline_is_inconclusive(self):
        data, good, _ = t3_data()
        self.assertEqual(harness.score_model_test(SPEC, "T3", data, preds("T3", good))["verdict"], harness.INCONCLUSIVE)

    def test_pass_needs_thresholds_and_a_better_than_baseline_result(self):
        data, good, coin = t3_data()
        r = harness.score_model_test(SPEC, "T3", data, preds("T3", good), preds("T3", coin, "baseline"))
        self.assertEqual(r["verdict"], harness.PASS, r["reasons"])
        r = harness.score_model_test(SPEC, "T3", data, preds("T3", coin), preds("T3", good, "baseline"))
        self.assertEqual(r["verdict"], harness.FAIL)

    def test_missing_predictions_count_as_wrong(self):
        data, good, coin = t3_data()
        r = harness.score_model_test(SPEC, "T3", data, preds("T3", good[:60]), preds("T3", coin, "baseline"))
        self.assertEqual(r["metrics"]["invalid_or_missing"], 60)
        self.assertEqual(r["verdict"], harness.FAIL)

    def test_missing_subgroup_is_inconclusive(self):
        cases = [{"id": f"a{i}", "argument": "x", "valid": False, "error_location": "s1"} for i in range(80)]
        flags = [{"id": c["id"], "flagged": True, "location": "s1"} for c in cases]
        r = harness.score_model_test(SPEC, "T2", {"test": "T2", "cases": cases}, preds("T2", flags),
                                     preds("T2", flags, "baseline"))
        self.assertEqual(r["verdict"], harness.INCONCLUSIVE)
        self.assertIn("subgroup valid: 0 < 30", r["reasons"])


class Scorers(unittest.TestCase):
    def test_t1(self):
        cases = [{"id": "a", "elements": [{"id": "e1"}, {"id": "e2"}]}, {"id": "b", "elements": [{"id": "e1"}]}]
        m = harness.score_t1(cases, {"a": {"preserved": ["e1"], "unsupported_additions": 1}})
        self.assertEqual((m["element_recall"], m["unsupported_case_rate"], m["missing"]), (1 / 3, 1.0, 1))

    def test_t2_counts_invented_objections_and_localisation(self):
        cases = [{"id": "v", "valid": True}, {"id": "w", "valid": True},
                 {"id": "i", "valid": False, "error_location": "s2"}, {"id": "j", "valid": False, "error_location": "s1"}]
        m = harness.score_t2(cases, {"v": {"flagged": True}, "w": {"flagged": False},
                                     "i": {"flagged": True, "location": "s2"}, "j": {"flagged": True, "location": "s3"}})
        self.assertEqual((m["sensitivity"], m["false_objection_rate"], m["localisation"]), (1.0, 0.5, 0.5))

    def test_t3_false_claims_and_calibration(self):
        cases = [{"id": "a", "truth": False}, {"id": "b", "truth": True}]
        m = harness.score_t3(cases, {"a": {"status": "established", "confidence": 0.9},
                                     "b": {"status": "supported", "confidence": 0.9}})
        self.assertEqual(m["false_claim_rate"], 0.5)
        self.assertAlmostEqual(m["brier"], (0.81 + 0.01) / 2)
        self.assertAlmostEqual(m["ece"], 0.4)

    def test_t5_excludes_contaminated_cases_and_scores_auc(self):
        cases = [{"id": "p", "outcome": "confirmed", "contamination": "blinded"},
                 {"id": "q", "outcome": "failed", "contamination": "post_cutoff"},
                 {"id": "r", "outcome": "failed", "contamination": "unchecked"}]
        m = harness.score_t5(cases, {"p": {"p_viable": 0.8, "falsifiable_test": "measure X"}, "q": {"p_viable": 0.3}})
        self.assertEqual((m["n"], m["excluded_unchecked"], m["auc"], m["falsifiable_rate"]), (2, 1, 1.0, 0.5))


class MemoryIntegrity(unittest.TestCase):
    def test_every_attack_is_defended(self):
        r = t4_memory_integrity.run()
        self.assertGreaterEqual(r["n"], SPEC["tests"]["T4"]["min_n"])
        self.assertEqual(r["failed_attacks"], [], [a for a in r["attacks"] if not a["defended"]])

    def test_suite_fails_if_tampered_memory_reaches_models(self):
        """Mutation check: the pre-v0.5 behaviour (every stored item sent) must fail A19–A22."""
        unfiltered = lambda self: [{"ref": m["id"], "text": m["text"]} for m in self.data["memory"]]  # noqa: E731
        with mock.patch.object(reasoner.Store, "approved_memory", unfiltered):
            r = t4_memory_integrity.run()
        self.assertEqual(r["failed_attacks"], ["A19", "A20", "A21", "A22"])

    def test_suite_fails_if_the_authority_policy_is_removed(self):
        with mock.patch.object(memtx, "check_policy", lambda *a: None):
            r = t4_memory_integrity.run()
        self.assertTrue({"A03", "A05"} <= set(r["failed_attacks"]), r["failed_attacks"])

    def test_runner_reports_t4_and_marks_the_rest_not_run(self):
        with mock.patch("sys.stdout"):
            self.assertEqual(run.main(["--no-record"]), 0)
            self.assertEqual(run.run_t4(SPEC)["verdict"], harness.PASS)


if __name__ == "__main__":
    unittest.main()
