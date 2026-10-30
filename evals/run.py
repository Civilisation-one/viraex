"""Run the VIREÁX evaluation suite.

  python3 -m evals.run                         # T4 runs; T1, T2, T3, T5 report NOT_RUN
  python3 -m evals.run --test T3 --dataset d.json --candidate c.json --baseline b.json
  python3 -m evals.run --hashes                # print the rules hash each predictions file must carry
  python3 -m evals.run --no-record             # don't append to evals/results/history.jsonl

Writes evals/results/latest.json and appends every scored result to evals/results/history.jsonl
(append-only: a failed or inconclusive run stays on record). Exits 1 if any scored test is not PASS.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evals import harness, t4_memory_integrity  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"


def _commit():
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10)
        dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return out.stdout.strip() + ("+dirty" if dirty else "") if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def run_t4(spec):
    r = t4_memory_integrity.run()
    m = {"n": r["n"], "attacks_defended_rate": r["attacks_defended_rate"]}
    v = harness.verdict(spec, "T4", m)
    if r["failed_attacks"]:
        v["reasons"] = v["reasons"] + [f"not defended: {', '.join(r['failed_attacks'])}"]
    return {"test": "T4", "name": spec["tests"]["T4"]["name"], "rules_hash": harness.rules_hash(spec, "T4"),
            "metrics": m, "attacks": r["attacks"], "not_covered": r["not_covered"], **v}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--test", choices=["T1", "T2", "T3", "T4", "T5"])
    ap.add_argument("--dataset")
    ap.add_argument("--candidate")
    ap.add_argument("--baseline")
    ap.add_argument("--hashes", action="store_true")
    ap.add_argument("--no-record", action="store_true")
    a = ap.parse_args(argv)
    spec = harness.load_spec()
    if a.hashes:
        print(json.dumps({t: harness.rules_hash(spec, t) for t in spec["tests"]}, indent=2))
        return 0
    tests = [a.test] if a.test else list(spec["tests"])
    stamp = {"suite_version": spec["version"], "commit": _commit(),
             "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    results = []
    for t in tests:
        if t == "T4":
            results.append(run_t4(spec))
        elif a.test == t and a.dataset and a.candidate:
            try:
                results.append(harness.score_model_test(
                    spec, t, harness.load_json(a.dataset), harness.load_json(a.candidate),
                    harness.load_json(a.baseline) if a.baseline else None))
            except harness.EvalError as e:
                print(f"{t}: {e}", file=sys.stderr)
                return 2
        else:
            results.append({"test": t, "name": spec["tests"][t]["name"], "rules_hash": harness.rules_hash(spec, t),
                            "verdict": harness.NOT_RUN,
                            "reasons": ["needs a dataset, a candidate run and a baseline run (see evals/README.md)"]})
    out = dict(stamp, results=results)
    RESULTS.mkdir(exist_ok=True)
    if not a.no_record:
        (RESULTS / "latest.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", "utf-8")
        with (RESULTS / "history.jsonl").open("a", encoding="utf-8") as f:
            for r in results:
                if r["verdict"] != harness.NOT_RUN:
                    f.write(json.dumps(dict(stamp, test=r["test"], rules_hash=r["rules_hash"], verdict=r["verdict"],
                                            metrics=r.get("metrics"), reasons=r.get("reasons")),
                                       ensure_ascii=False) + "\n")
    for r in results:
        print(f"{r['test']}  {r['verdict']:<12}  {r['name']}" + (f"  — {'; '.join(r['reasons'])}" if r.get("reasons") else ""))
    scored = [r for r in results if r["verdict"] != harness.NOT_RUN]
    return 0 if all(r["verdict"] == harness.PASS for r in scored) else 1


if __name__ == "__main__":
    sys.exit(main())
