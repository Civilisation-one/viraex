# QUSL benchmark register — evidence baseline

**Project:** C1-QUSL-VIREAX-E8-001  
**Reference date:** 11 December 2026  
**Evidence provenance:** results supplied in the project record as executed Qiskit Aer runs.  
**Repository status:** documented record; independent reproduction is still required.

## 1. QUSL-QEXP-001 — E1–E6

**Recorded environment:** Qiskit Aer; seed `20261211`; 200 Haar-random input states; dynamic sampling at 8,000 shots per basis where specified; tag angles 90°, 60° and 30°.

| Test | Recorded result | Correct interpretation / status |
|---|---|---|
| E1 — state-transfer/reference fidelity | Minimum and mean fidelity 1.0 over 200 Haar states. Dynamic 8,000 shots/basis; maximum Bloch-coordinate errors 0.008, 0.005 and 0.006. | Recorded ideal-reference simulator result. Finite-shot Bloch errors must be reported separately from ideal state fidelity. |
| E2 — withheld classical information | Mean receiver-state fidelity 0.5; maximum trace distance from I/2: 3.33×10⁻¹⁶. | Consistent with a maximally mixed reduced receiver state when the required classical bits are withheld, for the tested construction. |
| E3 — coherent tag evolution | At tag angles 90°/60°/30°, coherent-tag fidelity 1.0; reported coherence values 0.5/0.433/0.25. | Recorded simulator output. Preserve the angle-to-value mapping and state definition in reproduction artifacts. |
| E4 — read-first/decohered comparison | At 90°/60°/30°, read-first fidelity 0.5/0.625/0.875; coherence 0; purity 0.5/0.625/0.875. | Recorded comparison. Do not equate fidelity, purity and coherence; report each observable independently. |
| E5 — tag capacity / information bound | Earlier output reported Holevo values 0.9277/0.9894/1/1/1 bits for 2/4/8/16/64 labels; superdense-coding output 4/4, 2 bits/qubit, one pre-shared Bell pair per 2 bits. | **Approved correction:** orthogonal tag capacity is exactly 1 bit, including 2/4/6 tag values. The Holevo quantity is an upper bound for the specified ensemble, not proof that the receiver recovers that many bits. The earlier numeric series must be retained as historical output, not used as the corrected capacity claim. |
| E6 — teleportation resource accounting | Earlier deferred-ledger output: one pair, two classical bits, CX=3, H=2, CZ=1, zero logical data operations. | **Approved corrected circuit:** real teleportation circuit with 2 H, 2 CX, 2 measurements, 2 classically controlled gates, circuit depth 6, and zero data operations. The corrected circuit specification supersedes the earlier gate ledger. |

### QUSL-QEXP-001 evidence status

- Original simulator results: **RECORDED**.
- Independent reproduction from pinned source, dependencies, seeds and circuit definitions: **NOT ESTABLISHED BY THIS DOCUMENTATION COMMIT**.
- E5 orthogonal capacity correction: **APPROVED CORRECTION**.
- E6 real-circuit correction: **APPROVED CORRECTION**.
- Hardware validation: **NOT CLAIMED**.

## 2. QUSL-QEXP-002 — E7

**Recorded environment:** Qiskit Aer.  
**Recorded scope:** Bernstein–Vazirani (BV), n=4, 6, 8; distributed-CNOT comparisons.

### Bernstein–Vazirani

- Classical baseline A: 100% success, n queries.
- Quantum no-tag baseline B: 100% success, one query.
- Coherent-tag condition C: reported chance range 0.4–6%.
- Disentangled-tag condition: 100% success, one query, with 2n additional gates.
- At 1% noise: B 92% versus tag condition 87%.
- At 5% noise: B 64% versus tag condition 50%.

### Distributed-CNOT

- Measured/classical-link conditions A and D: fidelity 0.5.
- Local/coherent-link conditions B and C: fidelity 1.0 in the recorded ideal comparison.
- At 5% noise: coherent link C 0.82 versus local B 0.96.

**Recorded conclusion:** no tag-reasoning advantage was established. Coherence is a networking/interconnect resource for the tested distributed operation, not a demonstrated reasoning advantage.

**Scope limit:** conclusions apply only to the recorded circuits, configurations and noise models. They do not establish a general nonlocal-computation advantage or physical-hardware performance.

## 3. E8-04 — synthetic optimisation

A classical-versus-quantum/quantum-inspired optimisation comparison has been discussed as a proposed research benchmark. The detailed comparator set (OR-Tools, classical heuristic, simulated annealing, quantum-inspired solver, QAOA p=1–3 and hybrid solver) is recorded in `protocols/E8-04-optimisation.md` as **PROPOSED / PENDING APPROVAL**, not as a fully approved benchmark decision.

No optimisation run is claimed here.

## 4. Operational E8 gates

E8-01 through E8-08 are tracked as integration-test concerns. Their presence in the register does not mean they have passed. E8-05 remains blocked until human-approved numeric error/disparity thresholds and a labelled evaluation set exist. E8-08 remains blocked until the outcome metric, baseline and minimum practically meaningful effect are approved.

## 5. Evidence vocabulary

- `RECORDED`: run results are present in the project record; independent reproduction not implied.
- `REPRODUCED`: independently repeated from pinned artifacts with matching provenance.
- `APPROVED CORRECTION`: explicit correction supersedes an earlier construction or interpretation.
- `PROPOSED / PENDING APPROVAL`: not approved.
- `PASS`: all frozen acceptance criteria met with complete provenance.
- `FAIL`: a required criterion was violated.
- `INCONCLUSIVE`: valid run but insufficient precision or separation.
- `INCOMPLETE`: missing required data, configuration or provenance.
- `NOT RUN`: no execution evidence.
- `BLOCKED`: approval or dependency prevents valid evaluation.

A recorded simulator result is not independent reproduction. A valid QUSL record is not a valid authorisation. A software test is not a scientific benchmark result.
