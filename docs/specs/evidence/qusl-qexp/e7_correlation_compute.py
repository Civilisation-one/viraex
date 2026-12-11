"""QUSL-QEXP-002 (E7): does retaining quantum coherence give a measurable computational advantage?

Four architectures on two tasks with known answers, at matched resources, plus a noise sweep.

  A  classical baseline
  B  quantum baseline, no tag
  C  quantum with a coherent tag (an extra qubit entangled with the data)
  D  quantum after the tag is measured

Task 1, Bernstein-Vazirani: find a hidden n-bit string s from an oracle f(x) = s.x mod 2.
  The tag marks each query qubit (CX data -> tag). C is run two ways: tag kept coherent but
  never disentangled (C-kept), and tag disentangled before readout (C-uncomputed).
Task 2, distributed CNOT: two processors share one Bell pair (the "tag" link) and must
  entangle their qubits (target: a Bell state across the processors). C uses the coherent
  link (gate teleportation, Eisert et al. 2000); D measures the link before use.

Also includes the stage-2 corrections to QEXP-001:
  * E5: tag capacity with orthogonal states reported exactly (1 bit), plus the general ceiling.
  * E6: teleportation resources counted from the real dynamic circuit (with measurements and
    classically controlled gates), not the deferred-measurement equivalent.

All results are Qiskit Aer simulation, not hardware. Run: python3 e7_correlation_compute.py
"""
from __future__ import annotations

import json
import math

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
from qiskit.quantum_info import DensityMatrix, Statevector, partial_trace, state_fidelity
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

SEEDS = [11, 23, 37]
SHOTS = 4000
NOISE_LEVELS = [0.0, 0.002, 0.005, 0.01, 0.02, 0.05]


def noise_model(p: float) -> NoiseModel | None:
    """Depolarizing noise: p on two-qubit gates, p/10 on one-qubit gates, readout error p."""
    if p == 0:
        return None
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(depolarizing_error(p / 10, 1), ["h", "x", "z", "sdg", "s", "ry", "rz"])
    nm.add_all_qubit_quantum_error(depolarizing_error(p, 2), ["cx", "cz"])
    nm.add_all_qubit_readout_error(ReadoutError([[1 - p, p], [p, 1 - p]]))
    return nm


def resources(qc: QuantumCircuit) -> dict:
    ops = dict(qc.count_ops())
    two_q = sum(v for k, v in ops.items() if k in ("cx", "cz"))
    return {"qubits": qc.num_qubits, "two_qubit_gates": two_q, "depth": qc.depth(),
            "measurements": ops.get("measure", 0)}


# =============================================================================== Task 1
def bv_circuit(s: str, arm: str) -> QuantumCircuit:
    """Bernstein-Vazirani for hidden string s. arm in B, C-kept, C-uncomputed, D."""
    n = len(s)
    tagged = arm != "B"
    q = QuantumRegister(n, "x")
    anc = QuantumRegister(1, "y")
    regs = [q, anc]
    tag = QuantumRegister(n, "t") if tagged else None
    if tag is not None:
        regs.append(tag)
    out = ClassicalRegister(n, "s")
    regs.append(out)
    if arm == "D":
        regs.append(ClassicalRegister(n, "tagread"))
    qc = QuantumCircuit(*regs)
    qc.x(anc[0])
    qc.h(anc[0])
    qc.h(q)
    if tagged:
        for i in range(n):
            qc.cx(q[i], tag[i])  # tag each query qubit with its value
        if arm == "D":
            qc.measure(tag, qc.cregs[1])  # read the tag
    # the oracle: one query
    for i, bit in enumerate(reversed(s)):
        if bit == "1":
            qc.cx(q[i], anc[0])
    if arm == "C-uncomputed":
        for i in range(n):
            qc.cx(q[i], tag[i])  # disentangle the tag again
    qc.h(q)
    qc.measure(q, out)
    return qc


def run_counts(qc, p, seed):
    sim = AerSimulator(noise_model=noise_model(p), seed_simulator=seed)
    return sim.run(transpile(qc, sim, optimization_level=0, seed_transpiler=seed), shots=SHOTS).result().get_counts()


def bv_success(counts: dict, s: str) -> float:
    hits = sum(c for k, c in counts.items() if k.split()[-1] == s)
    return hits / sum(counts.values())


def task1(n_values=(4, 6, 8), noise_n=6):
    rng = np.random.default_rng(2026)
    ideal = []
    for n in n_values:
        s = "".join(rng.choice(["0", "1"], n))
        row = {"n": n, "hidden_string": s,
               "A_classical": {"queries": n, "success": 1.0,
                               "method": "query e_1..e_n; each answer is one bit of s"}}
        for arm in ["B", "C-kept", "C-uncomputed", "D"]:
            qc = bv_circuit(s, arm)
            succ = [bv_success(run_counts(qc, 0.0, seed), s) for seed in SEEDS]
            row[arm] = {"queries": 1, "success": round(float(np.mean(succ)), 4),
                        "chance_level": round(1 / 2 ** n, 4), **resources(qc)}
        ideal.append(row)

    # Noise sweep at n = noise_n
    s = "".join(rng.choice(["0", "1"], noise_n))
    sweep = []
    for p in NOISE_LEVELS:
        r = {"p": p}
        for arm in ["B", "C-uncomputed", "C-kept", "D"]:
            succ = [bv_success(run_counts(bv_circuit(s, arm), p, seed), s) for seed in SEEDS]
            r[arm] = {"mean": round(float(np.mean(succ)), 4), "seed_spread": round(float(np.ptp(succ)), 4)}
        sweep.append(r)
    return {"ideal": ideal, "noise_sweep_n": noise_n, "noise_sweep": sweep}


# =============================================================================== Task 2
# Qubits: c = control on processor 1, t = target on processor 2, a/b = the shared link pair.
C, T, A, B = 0, 1, 2, 3
_bell = QuantumCircuit(2)
_bell.h(0)
_bell.cx(0, 1)
BELL = Statevector(_bell)


def distributed_cnot(arm: str, deferred: bool = True) -> QuantumCircuit:
    """Prepare c in |+>, then try to apply CNOT(c -> t) across the processors.

    B: monolithic CNOT (both qubits on one processor; no link needed).
    C: gate teleportation over the coherent link: 1 Bell pair + 2 classical bits.
    D: the link is measured before use, then the same protocol runs.
    With deferred=True, measurements and classically controlled gates are replaced by
    their coherent equivalents (exact for ideal simulation, density-matrix friendly).
    """
    qc = QuantumCircuit(4) if deferred else QuantumCircuit(QuantumRegister(4), ClassicalRegister(2, "m"),
                                                           ClassicalRegister(2, "linkread"))
    qc.h(C)
    if arm == "B":
        qc.cx(C, T)
        return qc
    qc.h(A)
    qc.cx(A, B)  # the shared link
    if arm == "D":
        if deferred:  # measuring the link = copying its Z values into records that are discarded
            qc.add_register(QuantumRegister(2, "rec"))
            qc.cx(A, 4)
            qc.cx(B, 5)
        else:
            qc.measure(A, qc.cregs[1][0])
            qc.measure(B, qc.cregs[1][1])
    # gate teleportation (cat-entangler / disentangler)
    qc.cx(C, A)
    if deferred:
        qc.cx(A, B)
    else:
        qc.measure(A, qc.cregs[0][0])
        with qc.if_test((qc.cregs[0][0], 1)):
            qc.x(B)
    qc.cx(B, T)
    qc.h(B)
    if deferred:
        qc.cz(B, C)
    else:
        qc.measure(B, qc.cregs[0][1])
        with qc.if_test((qc.cregs[0][1], 1)):
            qc.z(C)
    return qc


def fidelity_ct(qc: QuantumCircuit, p: float = 0.0, seed: int = 11) -> float:
    if p == 0:
        rho = DensityMatrix(qc)
    else:
        sim = AerSimulator(method="density_matrix", noise_model=noise_model(p), seed_simulator=seed)
        q2 = qc.copy()
        q2.save_density_matrix(qubits=[C, T])
        rho = sim.run(transpile(q2, sim, optimization_level=0)).result().data()["density_matrix"]
        return float(state_fidelity(rho, BELL))
    keep = [i for i in range(qc.num_qubits) if i not in (C, T)]
    return float(state_fidelity(partial_trace(rho, keep), BELL))


def negativity(rho2: DensityMatrix) -> float:
    """Entanglement measure: 0 for any separable two-qubit state, 0.5 for a Bell state."""
    m = rho2.data.reshape(2, 2, 2, 2).transpose(0, 3, 2, 1).reshape(4, 4)  # partial transpose on t
    ev = np.linalg.eigvalsh(m)
    return float(-ev[ev < 0].sum())


def task2():
    ideal = {"A_classical": {"bell_fidelity": 0.5, "negativity": 0.0, "bell_pairs_used": 0,
                             "note": "Classical communication alone cannot create entanglement; 0.5 is "
                                     "the best fidelity any separable state reaches."}}
    for arm in ["B", "C", "D"]:
        qc = distributed_cnot(arm)
        keep = [i for i in range(qc.num_qubits) if i not in (C, T)]
        rho = partial_trace(DensityMatrix(qc), keep)
        dyn = distributed_cnot(arm, deferred=False)
        ideal[arm] = {"bell_fidelity": round(fidelity_ct(qc), 6), "negativity": round(negativity(rho), 6),
                      "bell_pairs_used": 0 if arm == "B" else 1,
                      "classical_bits_sent": 0 if arm == "B" else 2,
                      "dynamic_circuit": resources(dyn)}
    # Shot-based check of the real dynamic circuit for C: ZZ and XX parities of (c, t).
    checks = {}
    for arm in ["C", "D"]:
        par = {}
        for basis in ["ZZ", "XX"]:
            qc = distributed_cnot(arm, deferred=False)
            cr = ClassicalRegister(2, "ct")
            qc.add_register(cr)
            if basis == "XX":
                qc.h(C)
                qc.h(T)
            qc.measure(C, cr[0])
            qc.measure(T, cr[1])
            counts = run_counts(qc, 0.0, 11)
            even = sum(v for k, v in counts.items() if k.split()[0] in ("00", "11"))
            par[basis] = round(2 * even / SHOTS - 1, 3)
        # A Bell state has ZZ = XX = +1. A classically correlated (separable) mixture can reach
        # ZZ = +1 but then has XX = 0; ZZ + XX > 1 witnesses entanglement.
        par["entanglement_witnessed"] = par["ZZ"] + par["XX"] > 1.1
        checks[arm] = par
    sweep = []
    for p in NOISE_LEVELS:
        sweep.append({"p": p, **{arm: round(fidelity_ct(distributed_cnot(arm), p), 4) for arm in ["B", "C", "D"]}})
    return {"ideal": ideal, "dynamic_circuit_parity_check": checks, "noise_sweep_bell_fidelity": sweep}


# =============================================================================== stage-2 fixes
def entropy_bits(rho):
    ev = np.linalg.eigvalsh(rho)
    ev = ev[ev > 1e-12]
    return float(-(ev * np.log2(ev)).sum())


def holevo(states):
    rhos = [np.outer(s, s.conj()) for s in states]
    avg = sum(rhos) / len(rhos)
    return entropy_bits(avg) - sum(entropy_bits(r) for r in rhos) / len(rhos)


def e5_fixed():
    def ket(th, ph):
        return np.array([math.cos(th / 2), np.exp(1j * ph) * math.sin(th / 2)])
    rows = [{"tag_values": 2, "states": "|0>, |1> (orthogonal)", "holevo_bits": round(holevo([ket(0, 0), ket(math.pi, 0)]), 6)},
            {"tag_values": 4, "states": "tetrahedron", "holevo_bits": round(holevo([
                ket(0, 0), *[ket(math.acos(-1 / 3), k * 2 * math.pi / 3) for k in range(3)]]), 6)},
            {"tag_values": 6, "states": "+/-X, +/-Y, +/-Z", "holevo_bits": round(holevo([
                ket(0, 0), ket(math.pi, 0), ket(math.pi / 2, 0), ket(math.pi / 2, math.pi),
                ket(math.pi / 2, math.pi / 2), ket(math.pi / 2, 3 * math.pi / 2)]), 6)}]
    return {"rows": rows, "ceiling": "1 bit per qubit for any number of tag values (Holevo); 2 bits per "
                                     "qubit sent with superdense coding, which spends one pre-shared Bell pair",
            "correction": "QEXP-001 reported 0.9277 for 2 values because its test points were not orthogonal; "
                          "with orthogonal states the value is exactly 1."}


def e6_fixed():
    q = QuantumRegister(3)
    m = ClassicalRegister(2, "m")
    qc = QuantumCircuit(q, m)
    qc.h(1)
    qc.cx(1, 2)  # Bell pair
    qc.cx(0, 1)
    qc.h(0)  # Bell-basis measurement
    qc.measure(0, m[0])
    qc.measure(1, m[1])
    with qc.if_test((m[1], 1)):
        qc.x(2)
    with qc.if_test((m[0], 1)):
        qc.z(2)
    ops = {k: v for k, v in qc.count_ops().items()}
    return {"per_teleported_qubit": {"bell_pairs_consumed": 1, "of_which_gates_to_make_the_pair": {"h": 1, "cx": 1},
                                     "bell_measurement": {"cx": 1, "h": 1, "measure": 2},
                                     "classical_bits_sent": 2, "conditional_corrections": 2,
                                     "circuit_ops": ops, "depth": qc.depth(),
                                     "logical_operations_on_the_data": 0},
            "correction": "QEXP-001 counted the deferred-measurement equivalent (3 CX, 2 H, 1 CZ, no measurements); "
                          "this is the real protocol."}


def main():
    results = {"experiment": "QUSL-QEXP-002 (E7)", "platform": "Qiskit Aer simulation",
               "seeds": SEEDS, "shots": SHOTS,
               "task1_bernstein_vazirani": task1(),
               "task2_distributed_cnot": task2(),
               "stage2_E5_corrected": e5_fixed(),
               "stage2_E6_corrected": e6_fixed()}
    with open("e7_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
