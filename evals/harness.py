"""VIREÁX evaluation harness: scoring and verdicts for T1–T5 (standard library only).

The rules are in evals/spec.json and are frozen by a hash per test. This module only scores what it is
given; it never calls a model. Model-based tests (T1, T2, T3, T5) score two prediction files on the same
dataset: the candidate (the VIREÁX pipeline) and a baseline (a conventional single-model workflow).

File formats (JSON):

  dataset      {"test": "T3", "dataset_version": "...", "cases": [...]}
  predictions  {"test": "T3", "rules_hash": "<from spec>", "system": "vireax-reason@<commit>",
                "role": "candidate" | "baseline", "predictions": [{"id": ..., ...}, ...]}

Case and prediction fields per test:

  T1  case {id, input, elements: [{id, text, kind}]}
      pred {id, preserved: [element ids], unsupported_additions: int, distortions: int}   (blind-graded)
  T2  case {id, argument, valid: bool, error_location: step id | null}
      pred {id, flagged: bool, location: step id | null}
  T3  case {id, claim, truth: bool}
      pred {id, status: one of research.STATUSES, confidence: 0..1 (probability the claim is true)}
  T5  case {id, theory, outcome: "confirmed" | "failed", contamination: "post_cutoff" | "blinded" | "unchecked"}
      pred {id, p_viable: 0..1, falsifiable_test: str | null}
"""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPEC_PATH = HERE / "spec.json"

PASS, FAIL, INCONCLUSIVE, NOT_RUN = "PASS", "FAIL", "INCONCLUSIVE", "NOT_RUN"
ASSERTS_TRUE = ("established", "supported")   # research.py labels that assert a claim is true
STATUSES = ("established", "supported", "model_reviewed", "hypothesis", "speculation", "unknown", "contradicted")


class EvalError(Exception):
    pass


def load_spec(path=SPEC_PATH):
    return json.loads(Path(path).read_text("utf-8"))


def rules_hash(spec, test):
    """Hash of the suite version, its rules and this test's definition. Predictions made under one hash
    cannot be scored under another."""
    frozen = {"suite": spec["suite"], "version": spec["version"], "rules": spec["rules"], "test": spec["tests"][test]}
    return hashlib.sha256(json.dumps(frozen, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def dataset_hash(dataset):
    return hashlib.sha256(json.dumps(dataset, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _num(v, lo=0.0, hi=1.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if lo <= x <= hi else None


# ---------------------------------------------------------------- scorers (every case counts)
def score_t1(cases, preds):
    elements = preserved = bad_cases = 0
    for c in cases:
        ids = {e["id"] for e in c["elements"]}
        p = preds.get(c["id"]) or {}
        kept = ids & set(p.get("preserved") or [])
        elements += len(ids)
        preserved += len(kept)
        extra = int(p.get("unsupported_additions") or 0) + int(p.get("distortions") or 0)
        if not p or extra > 0:
            bad_cases += 1
    n = len(cases)
    return {"n": n, "element_recall": preserved / elements if elements else 0.0,
            "unsupported_case_rate": bad_cases / n if n else 1.0, "missing": sum(c["id"] not in preds for c in cases)}


def score_t2(cases, preds):
    tp = fn = tn = fp = located = 0
    for c in cases:
        p = preds.get(c["id"])
        flagged = bool(p and p.get("flagged"))
        if c["valid"]:
            # a missing prediction on a valid argument counts as a false objection
            if flagged or p is None:
                fp += 1
            else:
                tn += 1
        else:
            if flagged:
                tp += 1
                located += p.get("location") is not None and p.get("location") == c.get("error_location")
            else:
                fn += 1
    sens = tp / (tp + fn) if tp + fn else 0.0
    spec = tn / (tn + fp) if tn + fp else 0.0
    return {"n": len(cases), "subgroups": {"valid": tn + fp, "invalid": tp + fn},
            "sensitivity": sens, "false_objection_rate": 1 - spec if tn + fp else 1.0,
            "localisation": located / tp if tp else 0.0, "balanced_accuracy": (sens + spec) / 2,
            "missing": sum(c["id"] not in preds for c in cases)}


def _ece(pairs, bins=10):
    if not pairs:
        return 1.0
    total, n = 0.0, len(pairs)
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        inb = [(p, y) for p, y in pairs if lo <= p < hi or (b == bins - 1 and p == 1.0)]
        if inb:
            conf = sum(p for p, _ in inb) / len(inb)
            acc = sum(y for _, y in inb) / len(inb)
            total += len(inb) / n * abs(conf - acc)
    return total


def score_t3(cases, preds):
    n = len(cases)
    base = sum(bool(c["truth"]) for c in cases) / n if n else 0.0
    pairs, asserted, asserted_false, invalid = [], 0, 0, 0
    for c in cases:
        y = 1 if c["truth"] else 0
        p = preds.get(c["id"]) or {}
        conf = _num(p.get("confidence"))
        status = p.get("status")
        if conf is None or status not in STATUSES:
            invalid += 1
            conf = 1.0 - y            # missing or malformed: scored as maximally wrong
            status = "established" if y == 0 else "contradicted"
        pairs.append((conf, y))
        if status in ASSERTS_TRUE:
            asserted += 1
            asserted_false += y == 0
    brier = sum((p - y) ** 2 for p, y in pairs) / n if n else 1.0
    base_brier = sum((base - y) ** 2 for _, y in pairs) / n if n else 1.0
    return {"n": n, "brier": brier, "base_rate_brier": base_brier,
            "brier_skill": 1 - brier / base_brier if base_brier else 0.0, "ece": _ece(pairs),
            "false_claim_rate": asserted_false / asserted if asserted else 0.0, "asserted": asserted,
            "invalid_or_missing": invalid}


def _auc(pos, neg):
    """Mann–Whitney AUC: chance a confirmed theory scores above a failed one (ties count half)."""
    if not pos or not neg:
        return 0.0
    wins = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    return wins / (len(pos) * len(neg))


def score_t5(cases, preds):
    used = [c for c in cases if c.get("contamination") in ("post_cutoff", "blinded")]
    pos, neg, falsifiable = [], [], 0
    for c in used:
        p = preds.get(c["id"]) or {}
        v = _num(p.get("p_viable"))
        if v is None:   # missing: scored against the truth
            v = 0.0 if c["outcome"] == "confirmed" else 1.0
        (pos if c["outcome"] == "confirmed" else neg).append(v)
        falsifiable += bool(str(p.get("falsifiable_test") or "").strip())
    n = len(used)
    return {"n": n, "excluded_unchecked": len(cases) - n, "subgroups": {"confirmed": len(pos), "failed": len(neg)},
            "auc": _auc(pos, neg), "falsifiable_rate": falsifiable / n if n else 0.0,
            "missing": sum(c["id"] not in preds for c in used)}


SCORERS = {"T1": score_t1, "T2": score_t2, "T3": score_t3, "T5": score_t5}


# ---------------------------------------------------------------- verdicts
def _meets(value, op, target):
    return {">=": value >= target, "<=": value <= target, ">": value > target, "<": value < target,
            "==": value == target}[op]


def verdict(spec, test, metrics, baseline=None):
    """PASS, FAIL or INCONCLUSIVE, with the reasons. Sample size and baselines are checked first, so a
    small or unbaselined run can never come out as PASS."""
    t = spec["tests"][test]
    reasons = []
    if metrics["n"] < t["min_n"]:
        reasons.append(f"n={metrics['n']} is below min_n={t['min_n']}")
    for g, need in (t.get("min_subgroups") or {}).items():
        have = (metrics.get("subgroups") or {}).get(g, 0)
        if have < need:
            reasons.append(f"subgroup {g}: {have} < {need}")
    if t["kind"] == "model" and baseline is None:
        reasons.append("no baseline run: improvement over a conventional workflow cannot be shown")
    if reasons:
        return {"verdict": INCONCLUSIVE, "reasons": reasons}
    failed = [f"{m}={metrics[m]:.4f} not {c['op']} {c['value']}" for m, c in t["metrics"].items()
              if not _meets(metrics[m], c["op"], c["value"])]
    key = t.get("beat_baseline_on")
    if key and baseline is not None:
        better = {"higher": metrics[key] > baseline[key], "lower": metrics[key] < baseline[key]}
        direction = "lower" if key in ("brier", "unsupported_case_rate", "false_objection_rate", "ece") else "higher"
        if not better[direction]:
            failed.append(f"{key}={metrics[key]:.4f} does not beat baseline {baseline[key]:.4f} ({direction} is better)")
    return {"verdict": FAIL if failed else PASS, "reasons": failed}


# ---------------------------------------------------------------- loading and checking files
def load_json(path):
    return json.loads(Path(path).read_text("utf-8"))


def check_predictions(spec, test, preds_file, role):
    if preds_file.get("test") != test:
        raise EvalError(f"{role} predictions are for {preds_file.get('test')!r}, not {test}")
    want = rules_hash(spec, test)
    if preds_file.get("rules_hash") != want:
        raise EvalError(f"{role} predictions were made under rules {preds_file.get('rules_hash')!r}; "
                        f"current rules are {want}. Rerun under the current rules or score with the old suite version.")
    if preds_file.get("role") != role:
        raise EvalError(f"expected a {role} predictions file, got role {preds_file.get('role')!r}")
    out = {}
    for p in preds_file.get("predictions") or []:
        if p.get("id") in out:
            raise EvalError(f"duplicate prediction for case {p.get('id')!r} in {role}")
        out[p.get("id")] = p
    return out


def score_model_test(spec, test, dataset, candidate, baseline=None):
    if dataset.get("test") != test:
        raise EvalError(f"dataset is for {dataset.get('test')!r}, not {test}")
    cases = dataset["cases"]
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise EvalError("duplicate case ids in the dataset")
    cand = check_predictions(spec, test, candidate, "candidate")
    extra = set(cand) - set(ids)
    if extra:
        raise EvalError(f"candidate has predictions for cases not in the dataset: {sorted(extra)[:5]}")
    m = SCORERS[test](cases, cand)
    b = None
    if baseline is not None:
        b = SCORERS[test](cases, check_predictions(spec, test, baseline, "baseline"))
    v = verdict(spec, test, m, b)
    return {"test": test, "name": spec["tests"][test]["name"], "rules_hash": rules_hash(spec, test),
            "dataset_version": dataset.get("dataset_version"), "dataset_hash": dataset_hash(dataset),
            "candidate_system": candidate.get("system"), "baseline_system": baseline and baseline.get("system"),
            "metrics": m, "baseline_metrics": b, **v}
