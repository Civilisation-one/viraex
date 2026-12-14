# Proposed protocol: E8-04 synthetic allocation and routing benchmark

**Approval status: PROPOSED / PENDING EXPLICIT APPROVAL.**  
This document is a research proposal, not an approved benchmark or production acceptance criterion. No run is claimed.

## Purpose

Compare classical, quantum-inspired and QAOA approaches on synthetic allocation/routing instances relevant to the E8 problem family. Determine whether any candidate provides a reproducible practical improvement over a strong classical baseline.

## Proposed instance family

- Synthetic weighted-assignment instances.
- Small capacitated-routing instances.
- Easy, boundary, infeasible and adversarial cases.
- Every instance labelled as having a proven optimum, a known bound, or an unknown optimum.
- No production, beneficiary, personal or identifiable data.

## Proposed comparator set

1. OR-Tools, using the strongest applicable exact/classical configuration.
2. A documented classical heuristic.
3. Simulated annealing.
4. Quantum-inspired solver.
5. QAOA at p=1, p=2 and p=3.
6. Hybrid solver.

The final comparator set, versions, configurations and budgets require explicit approval before preregistration.

## Fairness and metrics

All methods must receive the same mathematical objective, constraints and instances. Publish any method-specific encoding and any unavoidable budget mismatch. Record:
- feasibility and every hard-constraint violation;
- objective value and approximation ratio only when optimum is proven;
- wall-clock runtime and objective evaluations;
- qubit count, circuit depth and gate count for circuit-based methods;
- per-seed median, spread and worst case;
- noise sensitivity and degradation from ideal simulation;
- memory, software versions and execution environment.

## Preregistration gate

Before execution, freeze and hash the instance generator, data, seeds, objective, constraints, solver versions/settings, stopping budgets, metrics, statistical analysis, exclusions and baseline-selection rule. Changes after freeze require a new protocol version and disclosure.

## Proposed decision rule

Do not claim quantum advantage or adopt a quantum method unless it demonstrates a reproduced improvement over the strongest applicable classical baseline on the preregistered metric, while maintaining feasibility and resource constraints. Otherwise report no advantage, failure or inconclusive evidence.

## Isolation

Synthetic research only. No production credentials, live user records, beneficiary data or resource APIs. No solver output may authorise or trigger a production proposal, reservation or execution. Outputs must be labelled `SIMULATED` and `RESEARCH_ONLY`.

## Approval required

Project authority must approve the comparator set, instance family, metric hierarchy, resource/time budgets and statistical decision rule before this protocol is considered approved or executed.
