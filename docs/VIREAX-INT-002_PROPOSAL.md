# VIREÁX-INT-002: Evidence-Driven Intelligence and Independent Verification Architecture

**Status:** specification proposed · not implemented · proposal dated 2026-11-24

## Decision record (2026-11-24)

- INT-002 does **not** replace the current five-stage pipeline by default. It replaces it only if a minimal INT-002 slice beats the current pipeline on a seeded-error benchmark, under a decision rule fixed before running: at least 15 percentage points more planted errors caught, with no more false alarms in clean control sections.
- First benchmark document: [`evals/benchmarks/lcc_check1/`](../evals/benchmarks/lcc_check1/README.md). The answer key and the unseeded LCC Check 1 protocol are held outside this repository until both arms have run.
- Review points to resolve before implementation:
  1. Build LCC Check 1's needs as a vertical slice first (locked claim records, sandboxed computation, cross-family challenger) instead of P0–P6 before P7.
  2. Language-model roles (proponent, challenger, verifier) are not independent verification even across model families; independence comes from executed computation, real data and human experts.
  3. Define each specialist engine by its tools (e.g. MNE-Python for EEG), not its discipline.
  4. Keep one set of verification contracts: civ-intelligence-layer already verifies outputs before they are treated as validated claims.
  5. The memory transaction in capability G should keep the existing **verify** step: propose → preview → approve → commit → verify → audit.

---

## Original proposal

### VIREÁX — Intelligence Architecture Evolution

Objective: Transform VIREÁX from a multi-stage AI reasoning system into a rigorous, evidence-driven intelligence and verification infrastructure for Civilisation.One.

The LCC Check 1 discussion exposes an important opportunity: VIREÁX should not merely analyse research proposals. It should be capable of examining their mathematics, identifying methodological weaknesses, constructing falsifiable experiments, validating data and independently assessing results.

I propose using LCC Check 1 as the first complete demonstration of this upgraded architecture.

### 1. The fundamental architectural change

The existing architecture has five principal stages:

* Mirror

* Critic

* Evidence

* Verification

* Synthesis

I would preserve these, but introduce a more powerful structure around them.

The central change:

VIREÁX must distinguish generating an explanation from establishing that the explanation is correct.

A model agreeing with another model is not independent verification. Five reasoning stages using the same underlying model and evidence can still reproduce the same mistake.

The upgraded system needs independent verification channels.

VIREÁX CENTRAL ORCHESTRATOR

Identity · Context · Routing · Permissions · Audit

01 · MIRROR

Reconstruct the actual claim

02 · CRITIC

Challenge assumptions and logic

03 · EVIDENCE

Retrieve and assess sources

04 · VERIFICATION

Independent mathematical and empirical checks

05 · SPECIALIST ENGINES

Physics · Mathematics · Biology · Neuroscience · Engineering · Statistics · Computing

06 · SYNTHESIS GATE

Evidence-backed conclusions · Uncertainty · Contradictions · Limitations

HUMAN AUTHORISATION

Approve · Reject · Revise · Publish

This is a hybrid architecture: local and external reasoning under explicit routing policies, with private information retained locally.

### 2. Seven new capabilities

I recommend adding seven capabilities to the existing system.

### A. Claim Intelligence Engine

Every research statement becomes an individually traceable claim.

Example:

Claim LCC-B-001

Conscious regulation of unresolved emotional prediction error increases post-resolution neural signal complexity above baseline.

Claim decomposition

| Component     | Requirement                             |
| ------------- | --------------------------------------- |
| Mechanism     | Model updating                          |
| Input         | Emotional perturbation                  |
| Observable    | EEG complexity                          |
| Prediction    | Regulated condition exceeds baseline    |
| Falsification | Prespecified meaningful effect excluded |
| Dependencies  | Regulation, arousal, signal processing  |

Hypothesis — unverified

The engine should automatically identify:

* Hidden assumptions.

* Undefined variables.

* Circular reasoning.

* Unsupported causal relationships.

* Contradictory claims.

* Missing measurements.

* Alternative explanations.

### B. Mathematical Verification Engine

VIREÁX should have a dedicated mathematical verification environment.

Capabilities:

* Symbolic algebra.

* Dimensional analysis.

* Numerical simulation.

* Statistical modelling.

* Sensitivity analysis.

* Boundary-condition testing.

* Reproducible calculations.

A crucial rule: the language model proposes equations, but a separate computational engine executes and checks them.

For LCC, it should verify the statistical model, Lempel-Ziv implementation, effective dimensionality calculations and power simulations.

### C. Experimental Design Engine

This is particularly important.

VIREÁX should convert a hypothesis into an executable research protocol.

Its workflow:

* Extract the hypothesis and define its variables.

* Identify measurable observables.

* Generate competing explanations.

* Construct control conditions.

* Calculate sample-size requirements.

* Define statistical analysis and exclusion criteria.

* Generate preregistration documents.

* Audit results against the original predictions.

The system must not silently modify hypotheses after seeing experimental results.

### D. Independent Adversarial Intelligence

Introduce three distinct analytical roles:

| Role                 | Responsibility                                |
| -------------------- | --------------------------------------------- |
| Proponent            | Develops the strongest defensible model       |
| Challenger           | Attempts to falsify the model                 |
| Independent verifier | Checks calculations, evidence and conclusions |

These roles should use independent evidence and, where appropriate, separate model families and computational methods.

Agreement is not a verification result.

### E. Evidence and Provenance Ledger

Every important conclusion must retain:

* Original source.

* Source date and version.

* Claim identifier.

* Evidence supporting the claim.

* Evidence contradicting the claim.

* Calculation or experiment identifier.

* Model and tool versions.

* Confidence and uncertainty.

* Reviewer decisions.

* Revision history.

Use content hashes and an auditable event chain.

An important improvement is to distinguish a stored hash chain from independently anchored tamper evidence. A hash chain alone does not prove that its entire history has not been rewritten.

### F. Contradiction and Uncertainty Engine

VIREÁX should never force agreement when evidence conflicts.

Each claim should have one of these states:

| State       | Meaning                                               |
| ----------- | ----------------------------------------------------- |
| ESTABLISHED | Supported by sufficiently strong independent evidence |
| SUPPORTED   | Evidence favours the claim                            |
| HYPOTHESIS  | Testable but not established                          |
| SPECULATION | Insufficient supporting evidence                      |
| UNKNOWN     | Insufficient information                              |
| REFUTED     | Contradicted by adequate evidence                     |

The system should also track confidence separately from claim status.

### G. Learning and Revision Engine

VIREÁX should learn from:

* Failed predictions.

* Incorrect calculations.

* Rejected hypotheses.

* Independent replication.

* New experimental observations.

* Previous verification errors.

But learning must not mean automatically rewriting approved knowledge.

Use the existing memory transaction:

`Propose → Preview → Approve → Commit → Audit`

This preserves the distinction between learning something new and changing the accepted knowledge base.

### 3. VIREÁX research operating cycle

I recommend a unified research lifecycle.

### VIREÁX Research Cycle

* DISCOVER

    Identify a research question or unexplained phenomenon.

* FORMALISE

    Convert the question into mathematical and operational definitions.

* CHALLENGE

    Search for contradictions, competing explanations and weaknesses.

* DESIGN

    Construct experiments, simulations and measurable predictions.

* EXECUTE

    Run approved calculations, simulations or experimental analyses.

* VERIFY

    Independently reproduce results and assess uncertainty.

* SYNTHESISE

    Produce conclusions with evidence, limitations and confidence.

* AUTHORISE

    Human approval for knowledge promotion and publication.

* LEARN

    Record outcomes and preserve the complete revision history.

### 4. Apply the architecture to LCC Check 1

LCC becomes the first research workflow supported by all these capabilities.

Research project: LCC-001

Hypothesis

### Check 1

Release Mode and Neural Complexity

VIREÁX processing requirements

| Engine       | Task                                 |
| ------------ | ------------------------------------ |
| Claim        | Formalise H1, H2, H3                 |
| Mathematics  | Define complexity metrics            |
| Neuroscience | Assess EEG methodology               |
| Statistics   | Power and mixed-model analysis       |
| Experimental | Design control conditions            |
| Challenger   | Identify alternative mechanisms      |
| Evidence     | Review existing literature           |
| Verification | Independently reproduce calculations |
| Synthesis    | Generate final research assessment   |

Release gates

* Definitions and operational variables accepted

* Confounds and controls resolved

* Statistical plan independently checked

* Preregistration approved

* Experimental data acquired

* Analysis reproduced

* Independent replication assessed

The important addition is that VIREÁX should maintain the original hypothesis unchanged while recording every subsequent refinement as a versioned revision.

### 5. Governance and security improvements

Intelligence without authority boundaries is dangerous.

VIREÁX must operate under explicit permissions.

| Capability         | VIREÁX authority                    |
| ------------------ | ----------------------------------- |
| Research           | Read and analyse                    |
| Mathematical tools | Execute within sandbox              |
| Evidence           | Retrieve and assess                 |
| Repository         | Inspect and propose changes         |
| Memory             | Propose changes                     |
| Knowledge base     | Propose updates                     |
| Publication        | Prepare, never autonomously approve |
| Governance         | Advise, never override              |
| Member nodes       | Respect individual sovereignty      |

Additional security requirements:

* Signed identity and authenticated node communication.

* Role-based and capability-based permissions.

* Prompt-injection and untrusted-source isolation.

* Resource and execution limits.

* Reproducible audit records.

* Approval for consequential external actions.

* Recovery and rollback procedures.

* Independent audit checkpoints.

This should integrate with the existing VXP-INT contracts and SOK-1 direction rather than introduce competing identity and authority systems.

### 6. Proposed implementation roadmap

I would not rebuild VIREÁX from scratch. I would evolve the existing architecture.

| Phase | Deliverable                          | Priority      |
| ----- | ------------------------------------ | ------------- |
| P0    | Unified claim/evidence contracts     | Critical      |
| P1    | Claim Intelligence Engine            | Critical      |
| P2    | Mathematical Verification Engine     | Critical      |
| P3    | Experimental Design Engine           | High          |
| P4    | Independent Adversarial Intelligence | High          |
| P5    | Provenance and Contradiction Engine  | Critical      |
| P6    | Learning and Revision Engine         | High          |
| P7    | LCC Check 1 integration              | Demonstration |

### Suggested repository structure

```text
vireax/
├── contracts/
│   ├── identity/
│   ├── claims/
│   ├── evidence/
│   ├── experiments/
│   ├── verification/
│   └── authority/
│
├── intelligence/
│   ├── mirror/
│   ├── critic/
│   ├── evidence/
│   ├── synthesis/
│   └── adversarial/
│
├── engines/
│   ├── claim-intelligence/
│   ├── mathematical/
│   ├── statistical/
│   ├── experimental-design/
│   ├── contradiction/
│   └── uncertainty/
│
├── research/
│   ├── protocols/
│   ├── simulations/
│   ├── datasets/
│   └── replication/
│
├── verification/
│   ├── deterministic/
│   ├── independent/
│   ├── provenance/
│   └── audit/
│
├── governance/
│   ├── permissions/
│   ├── approvals/
│   └── publication/
│
└── tests/
    ├── unit/
    ├── integration/
    ├── adversarial/
    └── reproducibility/
```

This is a proposed logical structure, not a report of existing repository contents.

### 7. The defining principle of VIREÁX

I would formalise its operational philosophy as:

**Intelligence ≠ Knowledge ≠ Truth ≠ Authority**

These four concepts must remain separate.

* Intelligence generates and evaluates possibilities.

* Knowledge stores claims with provenance and evidence.

* Truth is what survives rigorous testing, not what an AI declares.

* Authority determines who may approve or act.

And its central operational invariant:

**No claim promotion without verification**

Not every question needs an experiment, and not every claim can be experimentally established. The appropriate verification method must depend on the nature of the claim.

### 8. My final architectural recommendation

VIREÁX should become the intelligence and verification infrastructure of Civilisation.One.

Its role is to coordinate intelligence without owning the intelligence of its members, establish evidence without manufacturing certainty, and support decisions without assuming unrestricted authority.

I would lock three architectural principles:

* VIREÁX coordinates intelligence.

* Member nodes retain sovereignty.

* Evidence establishes confidence.

And add a fourth:

4. Verification determines what may become accepted knowledge.

Proposed next engineering milestone

### VIREÁX-INT-002

Evidence-Driven Intelligence and Independent Verification Architecture

Specification proposed · Not implemented

Scope:

* Unified research contracts.

* Independent verification architecture.

* Mathematical and experimental engines.

* Claim-level provenance.

* Contradiction and uncertainty management.

* Human-controlled knowledge promotion.

* LCC Check 1 as the first integration case.

My recommendation is to make evidence and verification the first implementation priority, not to expand the number of AI agents.

A larger collection of intelligent agents does not necessarily create greater intelligence. A system that can detect when its own intelligence is wrong is considerably more valuable.
