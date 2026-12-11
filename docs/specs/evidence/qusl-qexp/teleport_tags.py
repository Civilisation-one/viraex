"""QUSL-Quantum experiment: can tagged quantum states plus teleportation add reasoning power?

Six measurements, each an executable check rather than an argument:

  E1  Teleportation works: random states arrive with fidelity 1 (exact), and a dynamic
      circuit with real mid-circuit measurement and classically controlled corrections
      reproduces the input's Bloch vector on the Aer simulator.
  E2  Without the 2 classical bits, Bob holds I/2 whatever was sent: zero information,
      so no faster-than-light channel and nothing computed "in transit".
  E3  A quantum tag (a qubit entangled with the data) survives teleportation: the
      data/tag correlation arrives intact.
  E4  Reading the tag before teleporting collapses it: coherence and fidelity drop.
  E5  Tag capacity: one qubit gives at most 1 classical bit (Holevo bound), however many
      tag values you try to pack in; superdense coding reaches 2 bits only by spending a
      pre-shared entangled pair.
  E6  Resource ledger: what one teleport costs and what it computes.

Run: python3 teleport_tags.py   (writes teleport_tags_results.json)
"""
from __future__ import annotations

import json
import math

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
from qiskit.quantum_info import DensityMatrix, Statevector, partial_trace, state_fidelity
from qiskit_aer import AerSimulator

RNG = np.random.default_rng(20261211)
SIM = AerSimulator()


# ----------------------------------------------------------------------------- helpers
def random_state(rng=RNG):
    """A Haar-random single-qubit state as (theta, phi)."""
    u = rng.uniform(0, 1)
    return math.acos(1 - 2 * u), rng.uniform(0, 2 * math.pi)


def prep(qc, q, theta, phi):
    qc.ry(theta, q)
    qc.rz(phi, q)


def bell_pair(qc, a, b):
    qc.h(a)
    qc.cx(a, b)


def bell_measure_basis(qc, src, a):
    qc.cx(src, a)
    qc.h(src)


def entropy_bits(rho: np.ndarray) -> float:
    ev = np.linalg.eigvalsh(rho)
    ev = ev[ev > 1e-12]
    return float(-(ev * np.log2(ev)).sum())


def bloch(rho: DensityMatrix) -> list[float]:
    m = rho.data
    return [float(2 * m[0, 1].real), float(-2 * m[0, 1].imag), float((m[0, 0] - m[1, 1]).real)]


# Qubit layout for the exact (deferred-measurement) circuits:
#   q0 = Alice's data qubit (the state to teleport), q1 = Alice's half of the pair,
#   q2 = Bob's half, q3 = tag qubit (E3/E4 only).
def teleport_deferred(qc, src=0, a=1, b=2, send_classical=True):
    """Teleport src -> b. Measurements are deferred, which is equivalent to measuring and
    applying classically controlled X/Z (the principle of deferred measurement)."""
    bell_pair(qc, a, b)
    bell_measure_basis(qc, src, a)
    if send_classical:
        qc.cx(a, b)  # X correction controlled by Alice's second bit
        qc.cz(src, b)  # Z correction controlled by Alice's first bit


# ----------------------------------------------------------------------------- E1
def e1_teleport_fidelity(n=200):
    fids = []
    for _ in range(n):
        th, ph = random_state()
        qc = QuantumCircuit(3)
        prep(qc, 0, th, ph)
        teleport_deferred(qc)
        bob = partial_trace(DensityMatrix(qc), [0, 1])
        ref = QuantumCircuit(1)
        prep(ref, 0, th, ph)
        fids.append(state_fidelity(bob, Statevector(ref)))

    # Dynamic circuit: real mid-circuit measurement, classically controlled corrections,
    # then shots in X, Y, Z bases to estimate Bob's Bloch vector.
    dyn = []
    for _ in range(3):
        th, ph = random_state()
        ideal = [math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)]
        est = []
        for basis in "XYZ":
            q = QuantumRegister(3)
            m = ClassicalRegister(2, "m")
            out = ClassicalRegister(1, "out")
            qc = QuantumCircuit(q, m, out)
            prep(qc, 0, th, ph)
            bell_pair(qc, 1, 2)
            bell_measure_basis(qc, 0, 1)
            qc.measure(0, m[0])
            qc.measure(1, m[1])
            with qc.if_test((m[1], 1)):
                qc.x(2)
            with qc.if_test((m[0], 1)):
                qc.z(2)
            if basis == "X":
                qc.h(2)
            elif basis == "Y":
                qc.sdg(2)
                qc.h(2)
            qc.measure(2, out[0])
            shots = 8000
            counts = SIM.run(transpile(qc, SIM), shots=shots, seed_simulator=7).result().get_counts()
            ones = sum(c for k, c in counts.items() if k.split()[0] == "1")
            est.append(1 - 2 * ones / shots)
        dyn.append({"ideal_bloch": [round(x, 3) for x in ideal], "measured_bloch": [round(x, 3) for x in est],
                    "max_abs_error": round(max(abs(a - b) for a, b in zip(ideal, est)), 3)})
    return {"states": n, "min_fidelity": round(min(fids), 12), "mean_fidelity": round(float(np.mean(fids)), 12),
            "dynamic_circuit_shots_8000": dyn}


# ----------------------------------------------------------------------------- E2
def e2_no_classical_bits(n=200):
    fids, bobs = [], []
    for _ in range(n):
        th, ph = random_state()
        qc = QuantumCircuit(3)
        prep(qc, 0, th, ph)
        teleport_deferred(qc, send_classical=False)
        bob = partial_trace(DensityMatrix(qc), [0, 1])
        bobs.append(bob.data)
        ref = QuantumCircuit(1)
        prep(ref, 0, th, ph)
        fids.append(state_fidelity(bob, Statevector(ref)))
    max_dist_from_mixed = max(0.5 * np.abs(np.linalg.eigvalsh(b - np.eye(2) / 2)).sum() for b in bobs)
    return {"states": n, "mean_fidelity_without_bits": round(float(np.mean(fids)), 6),
            "max_trace_distance_from_I_over_2": float(f"{max_dist_from_mixed:.2e}"),
            "meaning": "Bob's qubit is I/2 for every input: 0 bits reach him until the classical message does."}


# ----------------------------------------------------------------------------- E3 / E4
def tagged_input(qc, th):
    """Data q0 entangled with tag q3: cos(th/2)|0>_D|0>_T + sin(th/2)|1>_D|1>_T."""
    qc.ry(th, 0)
    qc.cx(0, 3)


def target_bob_tag(th):
    t = QuantumCircuit(2)  # qubit 0 = Bob's data, qubit 1 = tag
    t.ry(th, 0)
    t.cx(0, 1)
    return Statevector(t)


def bob_and_tag(qc):
    return partial_trace(DensityMatrix(qc), [0, 1])  # keep q2 (Bob) and q3 (tag)


def e3_e4_tags():
    rows = []
    for th in [math.pi / 2, math.pi / 3, math.pi / 6]:
        target = target_bob_tag(th)

        qc = QuantumCircuit(4)
        tagged_input(qc, th)
        teleport_deferred(qc)
        kept = bob_and_tag(qc)

        qr = QuantumCircuit(4)
        tagged_input(qr, th)
        # "Read the tag": copy its Z value into a record qubit that is never brought back.
        # Tracing out the record is exactly a Z measurement whose result is kept elsewhere.
        qr2 = QuantumCircuit(5)
        qr2.compose(qr, qubits=[0, 1, 2, 3], inplace=True)
        qr2.cx(3, 4)  # copy the tag's Z value into a record qubit = a measurement
        teleport_deferred(qr2)
        read = partial_trace(DensityMatrix(qr2), [0, 1, 4])

        coh = lambda rho: float(abs(rho.data[0, 3]))  # |00><11| coherence of the Bob/tag pair
        rows.append({
            "theta_deg": round(math.degrees(th)),
            "tag_kept_coherent": {"fidelity": round(state_fidelity(kept, target), 9), "coherence": round(coh(kept), 4)},
            "tag_read_first": {"fidelity": round(state_fidelity(read, target), 4), "coherence": round(coh(read), 4),
                               "purity": round(float(np.real(np.trace(read.data @ read.data))), 4)},
        })
    return rows


# ----------------------------------------------------------------------------- E5
def holevo(states, probs=None):
    probs = probs or [1 / len(states)] * len(states)
    rhos = [np.outer(s, s.conj()) for s in states]
    avg = sum(p * r for p, r in zip(probs, rhos))
    return entropy_bits(avg) - sum(p * entropy_bits(r) for p, r in zip(probs, rhos))


def e5_capacity():
    rows = []
    for k in [1, 2, 3, 4, 6]:
        n = 2 ** k
        # spread n tag values as evenly as possible over the Bloch sphere (spiral points)
        states = []
        for i in range(n):
            z = 1 - 2 * (i + 0.5) / n
            th, ph = math.acos(z), i * math.pi * (3 - math.sqrt(5))
            states.append(np.array([math.cos(th / 2), np.exp(1j * ph) * math.sin(th / 2)]))
        rows.append({"tag_bits_packed": k, "tag_values": n, "holevo_bound_bits_recoverable": round(holevo(states), 4)})

    # Superdense coding: 2 bits per transmitted qubit, using one pre-shared Bell pair.
    ok = 0
    for msg in ["00", "01", "10", "11"]:
        qc = QuantumCircuit(2, 2)
        bell_pair(qc, 0, 1)
        if msg[1] == "1":
            qc.x(0)
        if msg[0] == "1":
            qc.z(0)
        qc.cx(0, 1)
        qc.h(0)
        qc.measure([0, 1], [0, 1])
        counts = SIM.run(transpile(qc, SIM), shots=1000, seed_simulator=3).result().get_counts()
        decoded = max(counts, key=counts.get)
        # msg = (z bit, x bit); Qiskit prints c1c0 = (x bit, z bit)
        ok += int(decoded == msg[::-1])
    return {"single_qubit_tags": rows,
            "superdense_coding": {"messages_decoded_correctly": f"{ok}/4", "bits_per_qubit_sent": 2,
                                  "cost": "1 pre-shared entangled pair per 2 bits"}}


# ----------------------------------------------------------------------------- E6
def e6_ledger():
    q = QuantumCircuit(3)
    teleport_deferred(q)
    ops = dict(q.count_ops())
    return {"per_teleported_qubit": {"entangled_pairs_consumed": 1, "classical_bits_sent": 2,
                                     "gates_in_protocol": ops, "logical_operations_on_the_data": 0},
            "meaning": "Teleportation relocates a state. It applies no function to it; any computation "
                       "must be a separate algorithm run before or after."}


def main():
    results = {
        "E1_teleport_fidelity": e1_teleport_fidelity(),
        "E2_without_classical_bits": e2_no_classical_bits(),
        "E3_E4_tagged_states": e3_e4_tags(),
        "E5_tag_capacity": e5_capacity(),
        "E6_resource_ledger": e6_ledger(),
    }
    with open("teleport_tags_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
