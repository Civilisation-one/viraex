# QUSL quantum-information protocols — E1–E7

## Evidence provenance

The values below are recorded results supplied in the project record on 11 December 2026. They are not independently re-executed by this documentation change. Reproduction requires the original circuit source, dependency lock, simulator settings, raw outputs and per-case definitions.

## QUSL-QEXP-001 — E1–E6

### E1–E4 run configuration
- Source: `teleport_tags.py`.
- RNG: NumPy `default_rng(20261211)`.
- Simulator: AerSimulator default method.
- State set: 200 Haar-random input states.
- E1 dynamic circuit: 8,000 shots per basis, simulator seed 7.
- E1–E4 exact state calculations: `DensityMatrix` / `Statevector`, deferred measurement, no shots and no noise.
- Tag-angle cases: 90°, 60° and 30°.

### E7 run configuration
- Source: `e7_correlation_compute.py`.
- Qiskit Aer; seeds 11, 23 and 37; 4,000 shots.
- BV hidden strings generated with NumPy `default_rng(2026)`.
- Transpilation optimisation level 0; transpiler seed follows each run seed.
- Noise sweep: p = 0, 0.002, 0.005, 0.01, 0.02 and 0.05; depolarising p on CX/CZ, p/10 on one-qubit gates and symmetric readout error p.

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

The corrected run reports a Holevo value of **1.0 bit** for each of three ensembles: 2 orthogonal states; 4 tetrahedral states; and 6 octahedral states. The 4-state and 6-state ensembles are symmetric but **not orthogonal**. The first run used non-orthogonal spiral ensembles and reported 0.9277/0.9894/1/1/1 bits for 2/4/8/16/64 labels. Keep those as historical outputs from a different ensemble construction. Holevo information is an upper bound on accessible classical information; do not describe it as the number of bits actually decoded. The separate superdense-coding test decoded 4/4 messages, reaching 2 bits per transmitted qubit using one pre-shared Bell pair per 2 bits.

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
Recorded n values: 4, 6, 8; seeds 11/23/37; 4,000 shots.
- Classical baseline A: 100% success, n queries.
- Quantum no-tag baseline B: 100% success, one query.
- C-kept success: 0.0612 (n=4), 0.0165 (n=6), 0.0045 (n=8), near chance levels 0.0625, 0.0156 and 0.0039. D (tag measured) is also at chance level.
- Disentangled-tag condition: 100% success, one query, with 2n additional gates.
- At 1% noise (n=6): B 0.9167, C-uncomputed 0.8660, C-kept 0.0164.
- At 5% noise (n=6): B 0.6427, C-uncomputed 0.4964, C-kept 0.0174.

### Distributed-CNOT
- Measured/classical-link conditions A and D: fidelity 0.5.
- Local/coherent-link conditions B and C: fidelity 1.0 in the recorded ideal comparison.
- At 5% noise: coherent-link C 0.8246, local B 0.9601.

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
