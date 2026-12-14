# QUSL quantum-information protocols — E1–E7

## Evidence provenance

The values below are recorded results supplied in the project record on 11 December 2026. They are not independently re-executed by this documentation change. Reproduction requires the original circuit source, dependency lock, simulator settings, raw outputs and per-case definitions.

## QUSL-QEXP-001 — E1–E6

### Shared run configuration
- Simulator: Qiskit Aer.
- Seed: `20261211`.
- State set: 200 Haar-random input states.
- Dynamic sampling: 8,000 shots per basis where specified.
- Tag-angle cases: 90°, 60° and 30°.

### Recorded outputs

| Test | Recorded values |
|---|---|
| E1 | Minimum/mean fidelity 1.0; maximum Bloch-coordinate errors 0.008, 0.005, 0.006. |
| E2 | Mean receiver-state fidelity 0.5; maximum trace distance from I/2 = 3.33×10⁻¹⁶. |
| E3 | Coherent-tag fidelity 1.0 at 90°/60°/30°; coherence 0.5/0.433/0.25. |
| E4 | Read-first fidelity 0.5/0.625/0.875 at 90°/60°/30°; coherence 0; purity 0.5/0.625/0.875. |
| E5 | Historical reported Holevo values for 2/4/8/16/64 labels: 0.9277/0.9894/1/1/1 bits. Superdense coding: 4/4, 2 bits/qubit, one pre-shared Bell pair per 2 bits. |
| E6 | Historical deferred ledger: one pair, two classical bits, CX=3, H=2, CZ=1, zero logical data operations. |

### Approved E5 correction

The orthogonal tag capacity is exactly **1 bit**, including cases with 2, 4 or 6 orthogonal tag values. The Holevo quantity is an upper bound for the specified ensemble; it must not be reported as information actually recovered unless a receiver measurement and decoding experiment establish that result. Preserve the earlier numeric series as historical output, not as the corrected capacity claim.

### Approved E6 correction

Use the real teleportation circuit:
- 2 Hadamard gates;
- 2 CNOT gates;
- 2 measurements;
- 2 classically controlled gates;
- circuit depth 6;
- zero logical data operations.

This corrected circuit specification supersedes the earlier deferred gate ledger. Resource counts must be regenerated from the circuit and pinned transpilation settings when the suite is reproduced.

## QUSL-QEXP-002 — E7

### Bernstein–Vazirani
Recorded n values: 4, 6, 8.
- Classical baseline A: 100% success, n queries.
- Quantum no-tag baseline B: 100% success, one query.
- Coherent-tag condition C: reported chance 0.4–6%.
- Disentangled-tag condition: 100% success, one query, with 2n additional gates.
- At 1% noise: B 92%, tag condition 87%.
- At 5% noise: B 64%, tag condition 50%.

### Distributed-CNOT
- Measured/classical-link conditions A and D: fidelity 0.5.
- Local/coherent-link conditions B and C: fidelity 1.0 in the recorded ideal comparison.
- At 5% noise: coherent-link C 0.82, local B 0.96.

### Recorded conclusion
No tag-reasoning advantage was established. Coherence behaved as a networking/interconnect resource in the tested distributed operation. This is not evidence of a general reasoning advantage or general nonlocal computation advantage.

## Reproduction requirements

Before calling a result REPRODUCED, publish:
1. Exact circuit source and immutable commit/hash.
2. Qiskit, Aer, Python and dependency versions.
3. Simulator method, precision, shots, seed, transpiler settings, basis gates, coupling map and noise model.
4. Raw counts and/or state vectors/density matrices as appropriate.
5. Definitions and derivations for fidelity, trace distance, purity, coherence and Holevo quantity.
6. Per-case results, uncertainty, failed/null cases and exact E1–E7 mapping.
7. A comparison report against the recorded values above.

Ideal and noisy results must remain separate. Simulator evidence applies only to the tested simulator, circuit and noise configuration; it is not hardware evidence.
