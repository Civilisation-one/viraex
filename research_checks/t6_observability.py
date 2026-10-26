#!/usr/bin/env python3
"""T6 check: the unobservable subspace and observational equivalence, in exact arithmetic.

For linear dynamics x_{n+1} = D x_n observed through y_n = R x_n:

    N = intersection over k >= 0 of ker(R D^k) = ker(O),  O = [R; RD; ...; RD^(d-1)]

Checks, for small worked systems (all arithmetic in fractions, no rounding):
  1. the intersection stops changing after d terms (Cayley-Hamilton), so N = ker O;
  2. N is D-invariant and lies inside ker R;
  3. x ~ z (identical outputs for every k) exactly when x - z is in N;
  4. "invisible now, visible later" and "permanently unobservable" both occur;
  5. Check 1 link: a qubit's purity is a function of the observable quotient only when
     the measurements are tomographically complete.

Standard library only. Prints a JSON report; exits non-zero if any check fails.
"""
import itertools
import json
import random
import sys
from fractions import Fraction as Q


def mat(rows):
    return [[Q(x) for x in r] for r in rows]


def mul(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def mv(A, x):
    return [sum(a * b for a, b in zip(row, x)) for row in A]


def eye(n):
    return [[Q(int(i == j)) for j in range(n)] for i in range(n)]


def kernel(A, n):
    """Basis of the null space of A (rows x n), by exact row reduction."""
    M = [row[:] for row in A]
    pivots, r = [], 0
    for c in range(n):
        p = next((i for i in range(r, len(M)) if M[i][c] != 0), None)
        if p is None:
            continue
        M[r], M[p] = M[p], M[r]
        piv = M[r][c]
        M[r] = [v / piv for v in M[r]]
        for i in range(len(M)):
            if i != r and M[i][c] != 0:
                f = M[i][c]
                M[i] = [a - f * b for a, b in zip(M[i], M[r])]
        pivots.append(c)
        r += 1
        if r == len(M):
            break
    free = [c for c in range(n) if c not in pivots]
    basis = []
    for f in free:
        v = [Q(0)] * n
        v[f] = Q(1)
        for i, pc in enumerate(pivots):
            v[pc] = -M[i][f]
        basis.append(v)
    return basis


def rank(vectors, n):
    return n - len(kernel(vectors, n)) if vectors else 0


def in_span(v, basis, n):
    return rank(basis + [v], n) == rank(basis, n)


def obs_rows(R, D, k):
    """Rows of R D^0 ... R D^(k-1)."""
    rows, P = [], eye(len(D))
    for _ in range(k):
        rows += mul(R, P)
        P = mul(P, D)
    return rows


def outputs(R, D, x, steps):
    out, v = [], x[:]
    for _ in range(steps):
        out.append(tuple(mv(R, v)))
        v = mv(D, v)
    return out


def analyse(name, D, R, rng):
    n = len(D)
    N = kernel(obs_rows(R, D, n), n)
    res = {"system": name, "dim": n, "unobservable_dim": len(N),
           "basis": [[str(x) for x in v] for v in N]}
    # 1. stabilisation: adding terms beyond d changes nothing
    res["stabilises_at_d"] = all(len(kernel(obs_rows(R, D, k), n)) == len(N) for k in range(n, 3 * n + 1))
    # 2. invariance and containment
    res["D_invariant"] = all(in_span(mv(D, v), N, n) for v in N)
    res["inside_ker_R"] = all(all(x == 0 for x in mv(R, v)) for v in N)
    # 3. equivalence <-> difference in N, tested on random integer pairs (outputs to 3d steps)
    agree = True
    for _ in range(200):
        x = [Q(rng.randint(-4, 4)) for _ in range(n)]
        if N and rng.random() < 0.5:
            z = [a + Q(rng.randint(-3, 3)) * b for a, b in zip(x, N[0])]
        else:
            z = [Q(rng.randint(-4, 4)) for _ in range(n)]
        same = outputs(R, D, x, 3 * n) == outputs(R, D, z, 3 * n)
        diff_in_N = in_span([a - b for a, b in zip(x, z)], N, n) if N else all(a == b for a, b in zip(x, z))
        agree &= same == diff_in_N
    res["equivalence_matches_N"] = agree
    return res


def purity(r):
    return (1 + sum(x * x for x in r)) / 2


def main():
    rng = random.Random(6)
    report = {"check": "T6 observability", "results": [], "failures": []}

    # A: invisible now, visible later.  D shears x2 into x1; R reads x1.
    A = analyse("A: shear, read x1", mat([[1, 1], [0, 1]]), mat([[1, 0]]), rng)
    e2 = [Q(0), Q(1)]
    A["e2_invisible_now"] = mv(mat([[1, 0]]), e2) == [0]
    A["e2_visible_at_step_1"] = mv(mat([[1, 0]]), mv(mat([[1, 1], [0, 1]]), e2)) != [0]
    report["results"].append(A)

    # B: permanently unobservable.  D = diag(1, 2); R reads x1 only; x2 never reaches the output.
    B = analyse("B: diagonal, read x1", mat([[1, 0], [0, 2]]), mat([[1, 0]]), rng)
    report["results"].append(B)

    # C: 3D rotation-like integer map with a hidden invariant direction.
    C = analyse("C: 3D, hidden axis", mat([[0, 1, 0], [-1, 0, 0], [0, 0, 3]]), mat([[1, 0, 0]]), rng)
    report["results"].append(C)

    # Qubit (Check 1 link). Bloch vector r = (rx, ry, rz); purity Tr rho^2 = (1 + |r|^2)/2.
    # Z only, no dynamics: N = span(x, y).
    Qz = analyse("Qubit: Z only, idle", eye(3), mat([[0, 0, 1]]), rng)
    s1, s2 = [Q(0), Q(0), Q(1, 2)], [Q(1, 2), Q(0), Q(1, 2)]
    Qz["same_record_different_purity"] = (outputs(mat([[0, 0, 1]]), eye(3), s1, 9) ==
                                          outputs(mat([[0, 0, 1]]), eye(3), s2, 9)) and purity(s1) != purity(s2)
    Qz["purities"] = [str(purity(s1)), str(purity(s2))]
    report["results"].append(Qz)
    # Z only, quarter-turn about x between measurements: y becomes visible, x stays hidden.
    Rx = mat([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    Qr = analyse("Qubit: Z only, rotation about x", Rx, mat([[0, 0, 1]]), rng)
    report["results"].append(Qr)
    # Tomographically complete: N = {0}, so purity is a function of the records.
    Qf = analyse("Qubit: X, Y, Z", eye(3), eye(3), rng)
    report["results"].append(Qf)

    expect = {
        "A: shear, read x1": 0, "B: diagonal, read x1": 1, "C: 3D, hidden axis": 1,
        "Qubit: Z only, idle": 2, "Qubit: Z only, rotation about x": 1, "Qubit: X, Y, Z": 0,
    }
    for r in report["results"]:
        for key in ("stabilises_at_d", "D_invariant", "inside_ker_R", "equivalence_matches_N"):
            if not r[key]:
                report["failures"].append(f"{r['system']}: {key}")
        if r["unobservable_dim"] != expect[r["system"]]:
            report["failures"].append(f"{r['system']}: expected dim N = {expect[r['system']]}, got {r['unobservable_dim']}")
    for key in ("e2_invisible_now", "e2_visible_at_step_1"):
        if not A[key]:
            report["failures"].append("A: " + key)
    if not Qz["same_record_different_purity"]:
        report["failures"].append("Qubit Z-only: purity unexpectedly descended to the quotient")
    report["outcome"] = "pass" if not report["failures"] else "fail"
    print(json.dumps(report, indent=1))
    return 0 if report["outcome"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
