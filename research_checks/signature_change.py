#!/usr/bin/env python3
"""TLT v0.4 check: the minimal signature-changing cosmology.

Metric  dl^2 = F(s) ds^2 + a(s)^2 dOmega_k^2  on spatial slices of curvature k, vacuum + Lambda.
Junction condition (Ellis et al. / Hayward reading): extrinsic curvature vanishes at F = 0,
i.e.  a'(s) / sqrt|F(s)| -> 0.

Checks (numerically, standard library only):
  1. flat slices (k = 0), Lambda > 0: the Lorentzian Hubble rate never reaches zero, so the
     junction condition can't hold; only Lambda = 0 with constant a survives (conditional no-go);
  2. closed slices (k = +1), Lambda > 0: a = l cosh(t/l) (Lorentzian) and a = l cos(tau/l)
     (Euclidean), l = sqrt(3/Lambda), solve their Friedmann equations, meet at a = l with zero
     derivative — the no-boundary instanton;
  3. continuous lapse F = -s near the junction: a'(s)/sqrt|F| = sinh(t/l) -> 0 as s -> 0;
  4. the regularised mass-shell constraint p_s^2 + F (p^2/a^2 + m^2) = 0 has real p_s only for F <= 0.

Prints a JSON report; exits non-zero if any check fails.
"""
import json
import math
import sys

TOL = 1e-7


def deriv(f, x, h=1e-5):
    return (f(x + h) - f(x - h)) / (2 * h)


def main():
    out = {"check": "TLT signature change, minimal model", "results": {}, "failures": []}
    lam = 0.75
    ell = math.sqrt(3 / lam)

    # 1. flat slices: H^2 = Lambda/3 on the Lorentzian side; Euclidean side needs Lambda <= 0
    H = math.sqrt(lam / 3)
    out["results"]["flat_lorentzian_H"] = H
    out["results"]["flat_junction_possible_for_positive_lambda"] = H == 0
    if H == 0:
        out["failures"].append("flat slices: H should be nonzero for Lambda > 0")

    # 2. closed slices, both sides
    aL = lambda t: ell * math.cosh(t / ell)
    aE = lambda tau: ell * math.cos(tau / ell)
    worst_L = max(abs(deriv(aL, t) ** 2 - (aL(t) ** 2 / ell ** 2 - 1)) for t in [i * 0.05 for i in range(1, 60)])
    worst_E = max(abs(deriv(aE, s) ** 2 - (1 - aE(s) ** 2 / ell ** 2))
                  for s in [i * 0.05 for i in range(1, 60)] if s < ell * math.pi / 2)
    # second-order (acceleration) equations: a''/a = 1/l^2 (Lorentzian), a''/a = -1/l^2 (Euclidean)
    d2 = lambda f, x, h=1e-4: (f(x + h) - 2 * f(x) + f(x - h)) / h ** 2
    worst_L2 = max(abs(d2(aL, t) / aL(t) - 1 / ell ** 2) for t in [i * 0.05 for i in range(1, 60)])
    worst_E2 = max(abs(d2(aE, s) / aE(s) + 1 / ell ** 2) for s in [i * 0.05 for i in range(1, 60)] if s < ell * 1.4)
    out["results"].update({
        "ell": ell,
        "closed_lorentzian_friedmann_residual": worst_L,
        "closed_euclidean_friedmann_residual": worst_E,
        "closed_lorentzian_acceleration_residual": worst_L2,
        "closed_euclidean_acceleration_residual": worst_E2,
        "junction_a_lorentzian": aL(0.0), "junction_a_euclidean": aE(0.0),
        "junction_da_lorentzian": deriv(aL, 0.0), "junction_da_euclidean": deriv(aE, 0.0),
    })
    for k in ("closed_lorentzian_friedmann_residual", "closed_euclidean_friedmann_residual"):
        if out["results"][k] > 1e-6:
            out["failures"].append(k + " too large")
    for k in ("closed_lorentzian_acceleration_residual", "closed_euclidean_acceleration_residual"):
        if out["results"][k] > 1e-4:
            out["failures"].append(k + " too large")
    if abs(aL(0) - aE(0)) > TOL or abs(deriv(aL, 0)) > TOL or abs(deriv(aE, 0)) > TOL:
        out["failures"].append("closed slices: sides don't meet with zero derivative")

    # 3. continuous lapse F = -s (Lorentzian for s > 0): proper time t = (2/3) s^(3/2)
    a_of_s = lambda s: aL((2 / 3) * s ** 1.5)
    ratios = []
    for s in (1e-1, 1e-2, 1e-3, 1e-4):
        ratios.append(deriv(a_of_s, s, h=s * 1e-3) / math.sqrt(s))
    out["results"]["continuous_lapse_K_proxy"] = ratios
    if not (ratios[-1] < 1e-5 and all(x > y for x, y in zip(ratios, ratios[1:]))):
        out["failures"].append("continuous lapse: a'/sqrt|F| does not go to zero")

    # 4. regularised constraint: p_s^2 = -F (p^2/a^2 + m^2)
    Qv = 1.0 / 1.0 + 0.5 ** 2
    table = {}
    for F in (-0.5, 0.0, 0.5):
        ps2 = -F * Qv
        table[str(F)] = {"p_s^2": ps2, "real_p_s": ps2 >= 0}
    out["results"]["regularised_constraint"] = table
    if not (table["-0.5"]["real_p_s"] and table["0.0"]["real_p_s"] and not table["0.5"]["real_p_s"]):
        out["failures"].append("regularised constraint sign table wrong")

    out["outcome"] = "pass" if not out["failures"] else "fail"
    print(json.dumps(out, indent=1))
    return 0 if out["outcome"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
