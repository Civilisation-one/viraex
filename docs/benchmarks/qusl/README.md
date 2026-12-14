# QUSL benchmark evidence and verification

This directory separates recorded research results from operational acceptance tests and proposed future experiments.

## Status rules
- **RECORDED** means results were supplied in the project record as an executed run; this repository commit does not independently reproduce them.
- **REPRODUCED** may be used only after the run is independently repeated from the published code, environment, seeds and data.
- **APPROVED CORRECTION** means an explicit project decision supersedes an earlier test construction or interpretation.
- **PROPOSED / PENDING APPROVAL** is not an approved benchmark or release gate.
- **NOT RUN**, **BLOCKED**, **INCOMPLETE**, **PASS**, **FAIL** and **INCONCLUSIVE** retain their ordinary evidence meanings.

## Files
- `APPROVED-BENCHMARK-REGISTER.md`: recorded QUSL-QEXP-001 and QUSL-QEXP-002 results; separates later corrections from the original output.
- `QUSL-VERIFICATION-CROSSWALK.md`: maps research evidence and integration tests to the QUSL v0.6 contract.
- `protocols/E1-E7-quantum-information.md`: reproducibility requirements and recorded values.
- `protocols/E8-04-optimisation.md`: proposed synthetic solver comparison; pending explicit approval of the benchmark protocol.
- `protocols/E8-acceptance-gates.md`: integration-test plan and unresolved approval dependencies.
- `manifests/approved-benchmarks.json`: machine-readable evidence status.

## Important limits
The original Qiskit Aer source, results, manifest and lockfile are present in `docs/specs/evidence/qusl-qexp/` on the merged v0.5 baseline. Its manifest records clean-copy reruns and byte-for-byte result reproduction on 11 December 2026. PR #20 documents that provenance but does not rerun the experiments. These remain simulator results, not physical hardware evidence. No benchmark result authorises a production allocation or execution. E8-05 numeric thresholds and E8-08 outcome criteria are not supplied here and must not be invented.
