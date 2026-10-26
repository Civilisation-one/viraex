#!/usr/bin/env python3
"""Rerun of the honeycomb synchronisation diagnostic (TLT temporal-substrate branch).

Model: d theta_i/dt = omega_i + K sum_{j in nbrs(i)} sin(theta_j - theta_i) on a periodic
honeycomb lattice (L x L unit cells, 2 sites each, N = 2 L^2), omega_i ~ Normal(0, sigma).
Measured: |Z| = |mean_i exp(i theta_i)|, averaged over the last quarter of the run, over seeds.

The claim under test: there is no global phase order as N grows — |Z| falls like N^(-1/2), so
|Z| * sqrt(N) stays roughly constant (finite correlated clusters), unlike a synchronised phase
where |Z| would stay near a nonzero constant.

Requires numpy (a research check, not part of the Console). Prints a JSON report; exits
non-zero if the scaling claim fails.
"""
import json
import math
import sys

import numpy as np

K, SIGMA, DT, T = 1.0, 1.0, 0.05, 200.0
SIZES = [6, 8, 12, 16, 24, 32]
SEEDS = 4


def honeycomb(L):
    """Neighbour index array (N x 3) for a periodic honeycomb lattice."""
    idx = lambda i, j, s: 2 * ((i % L) * L + (j % L)) + s
    nb = np.zeros((2 * L * L, 3), dtype=np.int64)
    for i in range(L):
        for j in range(L):
            a, b = idx(i, j, 0), idx(i, j, 1)
            nb[a] = [b, idx(i - 1, j, 1), idx(i, j - 1, 1)]
            nb[b] = [a, idx(i + 1, j, 0), idx(i, j + 1, 0)]
    return nb


def run(L, seed, k=K):
    rng = np.random.default_rng(seed)
    nb = honeycomb(L)
    n = len(nb)
    w = rng.normal(0, SIGMA, n)
    th = rng.uniform(0, 2 * np.pi, n)
    steps = int(T / DT)
    rs = []

    def f(x):
        return w + k * np.sin(x[nb] - x[:, None]).sum(axis=1)

    for s in range(steps):
        k1 = f(th)
        k2 = f(th + DT * k1)
        th = th + DT * 0.5 * (k1 + k2)   # Heun (RK2)
        if s >= 3 * steps // 4:
            rs.append(abs(np.exp(1j * th).mean()))
    return float(np.mean(rs)), n


def main():
    rows = []
    for L in SIZES:
        vals = [run(L, 1000 + s) for s in range(SEEDS)]
        n = vals[0][1]
        z = [v[0] for v in vals]
        mean = float(np.mean(z))
        se = float(np.std(z, ddof=1) / math.sqrt(len(z)))
        rows.append({"L": L, "N": n, "mean_Z": round(mean, 4), "se": round(se, 4),
                     "Z_sqrtN": round(mean * math.sqrt(n), 3),
                     "random_phase_Z": round(math.sqrt(math.pi / (4 * n)), 4)})
    zero = [{"N": run(L, 7, k=0.0)[1], "mean_Z": round(run(L, 7, k=0.0)[0], 4)} for L in (8, 16)]
    scaled = [r["Z_sqrtN"] for r in rows if r["N"] >= 128]
    spread = max(scaled) / min(scaled)
    # log-log slope of |Z| against N
    xs = np.log([r["N"] for r in rows])
    ys = np.log([r["mean_Z"] for r in rows])
    slope = float(np.polyfit(xs, ys, 1)[0])
    failures = []
    if not -0.7 < slope < -0.3:
        failures.append(f"log-log slope {slope:.2f} is not close to -1/2")
    if spread > 1.8:
        failures.append(f"|Z|*sqrt(N) varies by a factor {spread:.2f} across N >= 128")
    if rows[-1]["mean_Z"] >= rows[0]["mean_Z"]:
        failures.append("|Z| did not fall with N")
    report = {"check": "honeycomb Kuramoto rerun",
              "parameters": {"K": K, "sigma": SIGMA, "dt": DT, "T": T, "seeds": SEEDS, "integrator": "Heun",
                             "average": "last quarter of the run"},
              "rows": rows, "zero_coupling": zero, "loglog_slope": round(slope, 3),
              "Z_sqrtN_spread_N_ge_128": round(spread, 3), "failures": failures,
              "outcome": "pass" if not failures else "fail"}
    print(json.dumps(report, indent=1))
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
