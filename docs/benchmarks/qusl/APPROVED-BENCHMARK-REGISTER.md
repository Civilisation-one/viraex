# QUSL benchmark register — evidence baseline

**Project:** C1-QUSL-VIREAX-E8-001  
**Reference date:** 11 December 2026  
**Evidence provenance:** results supplied in the project record as executed Qiskit Aer runs.  
**Repository status:** documented record; independent reproduction is still required.

## 1. QUSL-QEXP-001 — E1–E6

**E1–E4 source configuration:** `teleport_tags.py`; NumPy `default_rng(20261211)`; 200 Haar-random states; AerSimulator default; E1 dynamic circuit 8,000 shots per basis (simulator seed 7); E1–E4 exact density-matrix/statevector calculations use deferred measurement, no shots and no noise. Tag angles are 90°, 60° and 30°. **E7 source configuration:** `e7_correlation_compute.py`; Qiskit Aer; seeds 11, 23 and 37; 4,000 shots; transpilation optimisation level 0; noise sweep p = 0, 0.002, 0.005, 0.01, 0.02 and 0.05.

| Test | Recorded result | Correct interpretation / status |
|---|---|---|
| E1 — state-transfer/reference fidelity | Minimum and mean fidelity 1.0 over 200 Haar states. Dynamic 8,000 shots/basis; maximum Bloch-coordinate errors 0.008, 0.005 and 0.006. | Recorded ideal-reference simulator result. Finite-shot Bloch errors must be reported separately from ideal state fidelity. |
| E2 — withheld classical information | Mean receiver-state fidelity 0.5; maximum trace distance from I/2: 3.33×10⁻¹⁶. | Consistent with a maximally mixed reduced receiver state when the required classical bits are withheld, for the tested construction. |
| E3 — coherent tag evolution | At tag angles 90°/60°/30°, coherent-tag fidelity 1.0; reported coherence values 0.5/0.433/0.25. | Recorded simulator output. Preserve the angle-to-value mapping and state definition in reproduction artifacts. |
| E4 — read-first/decohered comparison | At 90°/60°/30°, read-first fidelity 0.5/0.625/0.875; coherence 0; purity 0.5/0.625/0.875. | Recorded comparison. Do not equate fidelity, purity and coherence; report each observable independently. |
| E5 — tag capacity / information bound | Earlier output reported Holevo values 0.9277/0.9894/1/1/1 bits for 2/4/8/16/64 labels; superdense-coding output 4/4, 2 bits/qubit, one pre-shared Bell pair per 2 bits. | **Approved correction:** the corrected run gives a Holevo value of 1.0 bit for 2 orthogonal states, 4 tetrahedral states and 6 octahedral states. The 4- and 6-state ensembles are symmetric but non-orthogonal. The Holevo quantity is an upper bound on accessible classical information, not proof that the receiver recovers that many bits. The earlier spiral-ensemble series remains historical output and must not be conflated with the corrected ensemble run. |
| E6 — teleportation resource accounting | Earlier deferred-ledger output: one pair, two classical bits, CX=3, H=2, CZ=1, zero logical data operations. | **Approved corrected circuit:** real teleportation circuit with 2 H, 2 CX, 2 measurements, 2 classically controlled gates, circuit depth 6, and zero data operations. The corrected circuit specification supersedes the earlier gate ledger. |

### QUSL-QEXP-001 evidence status

- Original simulator results: **RECORDED**.
- Independent reproduction from pinned source, dependencies, seeds and circuit definitions: **NOT ESTABLISHED BY THIS DOCUMENTATION COMMIT**.
- E5 ensemble correction: **APPROVED CORRECTION** (2 orthogonal states; 4 tetrahedral and 6 octahedral non-orthogonal states; Holevo value 1 bit for each tested ensemble).
- E6 real-circuit correction: **APPROVED CORRECTION**.
- Hardware validation: **NOT CLAIMED**.

## 2. QUSL-QEXP-002 — E7

**Recorded environment:** Qiskit Aer; seeds 11, 23, 37; 4,000 shots; BV n=4, 6, 8; distributed-CNOT comparisons. Noise model: depolarising p on CX/CZ, p/10 on one-qubit gates, symmetric readout error p.

### Bernstein–Vazirani

- Classical baseline A: 100% success, n queries.
- Quantum no-tag baseline B: 100% success, one query.
- Coherent tag kept (C-kept): 0.0612, 0.0165 and 0.0045 success for n=4,6,8, respectively, close to chance levels 0.0625, 0.0156 and 0.0039. The measured-tag condition D is also at chance level.
- Disentangled-tag condition: 100% success, one query, with 2n additional gates.
- At 1% noise (n=6): no-tag B 0.9167; C-uncomputed 0.8660; C-kept 0.0164.
- At 5% noise (n=6): no-tag B 0.6427; C-uncomputed 0.4964; C-kept 0.0174.

### Distributed-CNOT

- Measured/classical-link conditions A and D: fidelity 0.5.
- Local/coherent-link conditions B and C: fidelity 1.0 in the recorded ideal comparison.
- At 5% noise: distributed coherent link C 0.8246 versus local B 0.9601.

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


## 6. Source artifact provenance

The original source artifacts are present on the v0.5 evidence PR and merged repository baseline at `docs/specs/evidence/qusl-qexp/`. The v0.5 manifest records these SHA-256 values from the original workspace:

| Artifact | SHA-256 recorded in qexp_manifest.json |
|---|---|
| `teleport_tags.py` | `a9703255cc10d86eec5461cb5e1ec7052e0c4cc0b50050739b403d8af4f48d56` |
| `teleport_tags_results.json` | `fad9f5c62d4edc062b274f59b36b16343b75f54f8fe2b84bf3e3c751d3080dc5` |
| `e7_correlation_compute.py` | `47f904f041fabd9b7a2b8712d1c934f7014207555cfc5698e46b3fbde7c88598` |
| `e7_results.json` | `ad063f2002caf1cce7336e623018e63ee90ed2b0ecc8c11cd8107e703378700e` |
| `requirements-lock.txt` | `809e96e8c22a4a6e18f4ce8821457e5dc00954968f072045e0712adf2d51b179` |

The manifest records Python 3.13.18, Qiskit 2.6.3, Qiskit Aer 0.18.4, NumPy 2.5.3 and SciPy 1.18.1. It reports both scripts were rerun from clean copies on 11 December 2026 and both result files reproduced byte-for-byte. This is the original workspace reproduction claim; it is not a new independent rerun performed by PR #20. The lockfile is a whole-workspace `pip freeze`, not a minimal project lockfile.
