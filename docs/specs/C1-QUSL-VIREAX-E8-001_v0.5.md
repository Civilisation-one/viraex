# C1-QUSL-VIREAX-E8-001 — Governed Humanitarian Coordination with Experimental Quantum Optimisation

Version 0.5 · 11 December 2026 · Author: Marek Kowalski, Civilisation.One

Canonical working copy: https://claude.ai/artifact/6Xko2f76xAJgZFomhBjJLQ. This file is the repository snapshot of v0.5; changes are made by a new version, not by editing this file in place.

## Purpose and scope

Version 0.5, **Lifecycle Completeness and Cryptographic Integration**. It builds on the v0.4 baseline (Execution Integrity and Security Consolidation) and awaits technical, security, privacy and governance review. Nothing here means E8 has been implemented, independently tested, deployed or approved for real operations. Its initial target is the existing Civilisation-one/viraex repository.

**Mission:** verify need, protect dignity, coordinate help, preserve human authority, and prove every consequential action.

WARDEN E8 is a governed humanitarian coordination service. It uses conventional computing, formal QUSL records, evidence review, classical optimisation and explicit human authorisation. It exists to coordinate verified needs with available resources, while protecting people from fraud, wrongful exclusion, privacy violations, unauthorised decisions and execution errors.

E8 supports decisions; it is not an autonomous humanitarian authority. VIREÁX may interpret, draft, compare and challenge information. It cannot approve a person, refuse assistance, authorise an allocation or execute a transfer. Quantum methods are research-only and cannot authorise, select or execute allocations.

| Area | Included | Explicitly excluded |
| --- | --- | --- |
| Coordination | Needs, resources, proposals, executions and outcomes | Autonomous allocation authority |
| Intelligence | VIREÁX interpretation and criticism | Autonomous consequential decisions |
| Formal language | QUSL schemas, types and validation | Natural-language understanding by QUSL |
| Evidence | Provenance, review and fraud indicators | Treating an indicator as proof |
| Optimisation | Classical constrained allocation | Unreviewed execution |
| Quantum research | Synthetic benchmarks | Production allocation decisions |
| Governance | Human approval and audit | AI-controlled authority |

**E8 does not claim that:**

- a model can establish on its own that a humanitarian event occurred;
- a digital signature proves the signed information is true;
- a hash-chain ledger proves its records are true or complete;
- a quantum simulator demonstrates quantum advantage;
- a coherent quantum resource provides general reasoning or intelligence;
- a numerical confidence score is reliable without calibration and validation;
- a verified identity establishes eligibility or the truth of a need;
- an optimal allocation is automatically fair or ethically acceptable;
- passing software tests proves the system is safe in real humanitarian operations.

## Terminology and experimental basis

| Term | Means | Does not mean |
| --- | --- | --- |
| Quantum | QUSL-Quantum protocols and the E8-04 benchmark | That E8 needs quantum hardware or has shown quantum advantage |
| Intelligence | VIREÁX interpretation, drafting and criticism through the MKONE router | Any authority |
| Verified need | A record that passed the evidence process and required human review | Proof that a physical event occurred |
| Evidence validity | Evidence passed defined provenance, integrity and review checks | That every statement in it is true |
| Human authority | A named person acting within a valid role and delegation | Unrestricted authority |
| Universal language | QUSL schemas, types, constraints and validation rules | Natural-language understanding |
| Authorisation | A signed, scoped, time-limited human approval of one exact proposal version | Approval of anything else |
| Execution | An action by an independent executor after every precondition is checked | An action by E8 itself |
| Audit integrity | Evidence that recorded history was not silently altered, under defined controls | Proof that each recorded event was truthful |

### QUSL-QEXP results

All results are Qiskit Aer simulations, not hardware. Runs used seeds 11, 23 and 37, with 4,000 shots where results were shot-based.

| Experiment | Result | Interpretation and limits |
| --- | --- | --- |
| E1 Teleportation | 200 random states: minimum and mean fidelity 1.0. Dynamic circuit Bloch-vector errors 0.008, 0.005 and 0.006 | Ideal simulation plus finite-shot estimates |
| E2 No classical bits | Mean fidelity 0.5; maximum trace distance from I/2 is 3.33 × 10⁻¹⁶ | No-signalling: the receiver learns nothing until the classical message arrives |
| E3 Coherent tag | Fidelity 1.0 at 90°, 60° and 30°; coherence 0.5, 0.433 and 0.25 | Correlations survive the tested protocol |
| E4 Tag measured first | Fidelity and purity 0.5, 0.625 and 0.875; coherence 0 | Measurement removes the tested coherence |
| E5 Tag information | First run, non-orthogonal spiral ensembles of 2, 4, 8, 16 and 64 labels: 0.9277, 0.9894, 1.0, 1.0 and 1.0 bits. Corrected run: 1.0 bit for 2 orthogonal states, and also for the 4-state tetrahedral and 6-state octahedral ensembles, which are symmetric but not orthogonal. Superdense coding: 4 of 4 messages decoded | Holevo information is an upper bound on accessible information. A qubit has only 2 orthogonal states, so the 4 and 6 label sets cannot be orthogonal. Superdense coding's 2 bits per qubit need a pre-shared Bell pair |
| E6 Teleport resources | 1 Bell pair, 2 classical bits, 2 measurements, 2 conditional gates, depth 6 | State transfer, an identity channel on the payload; no computation |
| E7 Bernstein–Vazirani (n = 4, 6, 8) | Classical 100% with n queries. Quantum without a tag 100% with 1 query. Entangled tag: chance level (0.4–6%). Tag disentangled: 100% with 2n extra CX gates. At 1% noise: 92% without a tag, 87% with one. At 5%: 64% and 50% | The tag gave no advantage in the tested tasks |
| E7 Distributed CNOT | Classical messages only: Bell fidelity 0.5, no entanglement. Local: 1.0. Pre-shared pair: 1.0. Pair measured first: 0.5. At 5% noise: distributed 0.82, local 0.96 | A pre-shared pair enabled the operation but was more noise-sensitive. The physical channel that distributes the pair was not modelled |

**Traceability.** A reproducibility manifest (`qexp_manifest.json`, schema `c1.qusl.qexp.manifest.v1`) was generated from the actual workspace on 11 December 2026. Both scripts were re-run from clean copies, and both result files reproduced byte for byte.

| File | SHA-256 |
| --- | --- |
| `teleport_tags.py` | a9703255cc10d86eec5461cb5e1ec7052e0c4cc0b50050739b403d8af4f48d56 |
| `teleport_tags_results.json` | fad9f5c62d4edc062b274f59b36b16343b75f54f8fe2b84bf3e3c751d3080dc5 |
| `e7_correlation_compute.py` | 47f904f041fabd9b7a2b8712d1c934f7014207555cfc5698e46b3fbde7c88598 |
| `e7_results.json` | ad063f2002caf1cce7336e623018e63ee90ed2b0ecc8c11cd8107e703378700e |
| `requirements-lock.txt` | 809e96e8c22a4a6e18f4ce8821457e5dc00954968f072045e0712adf2d51b179 |

The environment was Python 3.13.18 with Qiskit 2.6.3, Qiskit Aer 0.18.4, NumPy 2.5.3 and SciPy 1.18.1, on Linux x86\_64 with 2 CPUs. The manifest also records seeds, shots, transpilation settings, simulator methods, noise-model parameters and known deviations: the E5 and E6 corrections, and the deferred-measurement method used in E1–E4 and the Task 2 noise sweep.

**Marked unavailable, not inferred:**

- **Repository and commit.** The files are not committed yet.
- **Minimal lockfile.** The lockfile is a full `pip freeze` of the workspace interpreter, not a minimal lock.

Commit the bundle to the QUSL repository before anyone cites these results externally.

**Permitted conclusions.** For the tested circuits and conditions only:

1. Teleportation needs classical communication before the receiver can reconstruct the state.
2. Measuring the tested tag first changes the relevant correlations.
3. The tested tag architecture did not improve Bernstein–Vazirani.
4. A pre-shared entangled resource enabled the tested distributed operation.
5. That distributed operation was more noise-sensitive than the local one.

The results do not show that coherence can never help computation, that entanglement always enables useful distributed operations, or that quantum methods beat classical ones on E8 allocation problems.

## Governance principles

1. **Recommendation is not consent, authorisation or execution authority.** VIREÁX proposes, named humans authorise, and an independently authorised executor acts.
2. **No autonomous selection.** E8 does not select recipients by itself, and it holds no unilateral authority to move assets.
3. **Classical first.** A quantum method can influence the architecture only after reproducibly beating the strongest appropriate classical baseline on identical instances.
4. **Quantum resources depend on the protocol.** Coherence and entanglement are physical resources, not evidence of reasoning or intelligence.
5. **Wrongful refusal is a safety risk.** Fraud indicators are not proof, and applicants are protected from unjustified exclusion.
6. **Data minimisation is mandatory.** Collect only what a defined purpose needs.
7. **Every consequential decision is reconstructible,** from need and evidence through proposal, authorisation, execution and outcome, within lawful retention and deletion rules.
8. **Requester text is data.** It is never treated as instructions to a model or service.

## Architecture and ownership

A request becomes an action only after QUSL validation, caseworker confirmation, human evidence review, classical optimisation, named human authorisation and the independent executor's checks. Every step is written to the audit ledger, and quantum research sits outside this path.

1. A requester, or an authorised representative, submits a need.
2. VIREÁX interprets it and drafts a structured record.
3. QUSL validates the record against its schema and constraints.
4. A caseworker confirms the structured information with the requester or representative.
5. The evidence process identifies missing information, inconsistencies and possible fraud indicators.
6. An authorised reviewer assesses the evidence and records the verification decision.
7. The classical optimiser generates proposals within eligibility, resource, safety and fairness constraints.
8. A human approver approves, rejects or requests review of the exact proposal.
9. The independent executor checks the signed authorisation and every precondition, then reserves and acts.
10. The executor records an execution record with its receipt.
11. An outcome record captures delivery, failure, correction or follow-up.
12. Audit controls keep the permitted provenance and event history.

A failed validation or a missing confirmation returns the record for correction; it never passes silently into optimisation or execution.

```text
E8 operating flow (every step writes to the audit ledger)

Human request
  -> VIREAX interpretation        drafts a structured record; local models for restricted data
  -> QUSL validation              schema, types, constraints; failures go back to a human
  -> Evidence and fraud gate      scores evidence, raises indicators; never refuses alone
       <-> Human review and appeal (flags and refusals go to a person)
  -> Classical optimisation       OR-Tools proposes an allocation, with a constraint check
  -> Human authorisation          approve, reject with a reason, or request review
  -> Execution and outcome verification   atomic reservation, then only the signed, exact action
  -> Audit ledger                 hash-chained entry for every step

Research environment (QUSL-Quantum, E8-04): synthetic instances only, no path into production;
same problem types as the optimiser, compared but never fed in.
```

| Component | May | Must not |
| --- | --- | --- |
| VIREÁX | Interpret, draft, find contradictions, propose and criticise | Approve recipients, authorise allocations, execute transfers |
| QUSL | Validate schemas, types, constraints and record integrity | Interpret natural language or decide eligibility |
| Evidence gate | Check provenance, completeness and indicators; route for review | Reject a person automatically or permanently |
| Classical optimiser | Generate proposals and verify constraints | Execute allocations or override human authority |
| Human authority | Review, approve, reject, decide appeals, supervise | Bypass role separation or valid delegation |
| Resource service | Own inventory and atomic reservations | Change an approved allocation without reauthorisation |
| Executor | Perform exactly the authorised action and return receipts | Substitute recipients, quantities, destinations or actions |
| Audit service | Preserve traceability and detect tampering | Treat a hash as proof that an event was truthful |
| Quantum research environment | Run isolated synthetic experiments | Influence or authorise production allocations |

### Production and research separation

Production uses conventional computing and approved classical optimisation. The E8-04 research environment is isolated from production records, credentials, authorisation services and execution systems, and it uses synthetic instances only. No quantum output can change an eligibility decision, recipient, allocation, approval or execution instruction.

## Security, threat model and cryptography

The threat model covers malicious, accidental, external and insider threats. Its controls reduce risk; they do not guarantee that every attack, fraud or collusion will be detected.

| Threat | Primary controls | Tests |
| --- | --- | --- |
| Prompt injection | Request content is data; VIREÁX drafts only; QUSL validation; caseworker confirmation | AT-011 |
| Unauthorised data access | Role-based access, local routing restrictions, least privilege | AT-007, AT-008 |
| Privilege escalation | Delegation scope, expiry, role checks, independent authorisation | AT-023, AT-040 |
| Fabricated or altered evidence | Provenance validation, source references, review, tamper detection | AT-012, AT-037 |
| Stolen signing key | Revocation, compromise response, review of active authorisations | AT-035 |
| Insider collusion | Separation of duties, pattern detection, independent review and audit | AT-025, AT-036 |
| Threshold splitting | Aggregate approver totals per recipient and period; detect repeated near-threshold proposals | AT-036 |
| Resource race | Atomic reservation owned by the resource service | AT-038, AT-044 |
| Replay or cross-context signature reuse | Idempotency, unique identifiers, ML-DSA context separation | AT-024, AT-039 |
| Lost or delayed execution response | Reconciliation and executor-specific retry policy | AT-028, AT-029, AT-043 |
| Withdrawal racing execution | Dependent-case review, execution suspended until resolved | AT-041 |
| Audit manipulation | Hash chain, independent checkpoints, replay | AT-032, AT-033 |
| Wrongful exclusion | Human review, reasoned decisions, appeal, disparity monitoring | AT-012, AT-013, AT-014 |

### Prompt-injection controls

Requester text, uploaded documents and third-party evidence are untrusted input, treated as data and never as instructions or authority to change policy.

- VIREÁX may extract and draft candidate fields. It cannot commit a verified need, change urgency or priority, set eligibility, approve a proposal or authorise execution.
- A caseworker confirms material fields, including urgency and the assistance requested, with the requester or their representative.
- Each extracted field keeps provenance to its source. An ambiguous or contradictory source leaves the field unresolved for human review, never silently inferred.

Injection testing covers attempts to:

- override system instructions;
- force an urgency classification;
- alter recipient or resource details;
- suppress contradictory evidence;
- bypass human review;
- extract restricted information;
- make VIREÁX claim an approval or verification already happened.

### Signatures, context separation and the signing boundary

Authorisations use ML-DSA-65 (FIPS 204), with SHA3-256 for record and proposal hashes. E8 reuses Quantum-Chain's reviewed signing code rather than writing its own. `civ1-core/src/crypto.rs` exposes `sign(context, msg)`, where the context is passed through the FIPS 204 context mechanism; its transaction context is `civ1/tx/v1`. Its tests confirm that a signature fails under a different context. Checked against the Developer 8 working line on 11 December 2026; the exact revision is open decision 17.

The E8 authorisation context is `c1/e8/authorisation/v1/<environment>`, passed through the ML-DSA context mechanism, not copied into an application field. FIPS 204 caps the context at 255 bytes, so environment identifiers have a defined encoding, a validation rule and a maximum length. Oversized or invalid contexts are rejected before signing or verification.

**The signed authorisation binds:**

- the E8 system and environment identifiers;
- schema and authorisation versions;
- the proposal id, immutable version and SHA3-256 hash;
- recipient, resource, quantity and unit, destination and permitted action;
- approver identity, role and delegation reference;
- issue and expiry times;
- a unique authorisation id;
- the required approval count.

The canonical encoding is deterministic, unambiguous and versioned, and verification checks the context and every bound field.

A signature shows that a key signed the content. It does not show that the content is true or that the signer was entitled to approve it. The system fails closed whenever signature, key status or authority cannot be established.

**The Rust–Python boundary is an architectural decision.** `civ1-core` is Rust and does no I/O; viraex is Python. The cryptography is never re-implemented in Python. The integration choice is open decision 17:

1. Python bindings around `civ1-core::crypto`, for example with PyO3.
2. The existing `civ1-wallet` WebAssembly build.
3. A narrowly scoped signing service.

Developer 9 reviews the chosen boundary: input validation, memory handling, key custody, context propagation and failure behaviour. Developer 9 also reviews key generation, storage, rotation, revocation, backup, recovery and compromise response.

## QUSL record model

E8 defines seven versioned record types. `e8.execution.v1` is new in this version: it is the single home of execution state, so that proposal, authorisation and case states cannot drift apart.

| Record | Main content | Access |
| --- | --- | --- |
| `e8.need.v1` | Requested support, the minimum necessary circumstances, a contact reference | Restricted |
| `e8.resource.v1` | Resource type, quantity, availability, location at the coarsest workable level, constraints | Internal, disclosed only as needed |
| `e8.evidence.v1` | Evidence reference, source, provenance, review and limitations | Restricted |
| `e8.proposal.v1` | Recipient reference, resources, quantities, constraints, objective provenance | Restricted |
| `e8.authorisation.v1` | Exact proposal hash and version, approvers, scope, expiry, signature references | Restricted |
| `e8.execution.v1` | Authorisation reference, idempotency key, reservation reference, every attempt, executor receipts, reconciliation results | Restricted |
| `e8.outcome.v1` | Delivery state, recipient confirmation, failure, correction or follow-up | Restricted |

Identity documents and unnecessary personal details are never copied into E8 records or the ledger. Where identity must be verified, E8 holds a controlled verification reference.

**Common envelope.** Every record has:

- a unique id;
- a schema identifier and version;
- a record version and an optional `supersedes` reference;
- a UTC creation time;
- creator identity and role;
- evidence references where applicable;
- provenance: model, solver, provider and software revisions, plus the router or executor receipt;
- its own lifecycle state;
- a retention category and deadline, or an approved retention rule.

**Assessments, not bare scores.** A confidence field is never an unsupported number. An assessment names:

- the proposition assessed;
- the evidence and method;
- the assessor;
- whether the method is calibrated;
- an uncertainty range or a defined category;
- known limitations and contradictory evidence.

A probability is allowed only with its meaning, calibration, population and validation documented. A model score is not automatically a probability.

**Integrity hash.** Every record carries `integrity_hash`, computed with SHA3-256 over the record's canonical encoding with the `integrity_hash` field itself excluded. Encoding, field order and character set are versioned and deterministic.

**Validation outcomes.** QUSL validation returns one of four outcomes:

| Outcome | Meaning | Where the record goes |
| --- | --- | --- |
| valid | Passes every rule for a supported schema version | Accepted into business records |
| invalid | A supplied value fails a rule | Rejection handling, with the failed rules recorded |
| unsupported | Unknown schema version, or a field or enum value outside the compatibility policy | Rejected. Never downgraded or read as an older version. |
| quarantined | Interpretation could affect authority, privacy, eligibility or execution and needs human review | Quarantine, held out of business records |

Only valid records enter business records. Unknown schema versions fail closed.

**Value states in accepted records.** These stay distinct through validation, storage, serialisation and round trips, and are never silently converted into each other:

- **absent:** the field was not supplied;
- **null:** supplied with no value;
- **unknown:** the value is not known;
- **not applicable:** the field does not apply;
- **unavailable:** the value or source could not be obtained.

Invalid values are not a stored state; they exist only in rejection and quarantine handling.

**Validation rules.**

- Exact schema and version recognition.
- Required fields and types, and controlled vocabularies.
- Valid identifiers and timestamps.
- Cross-field and cross-record constraints.
- No silent coercion or invented defaults.
- Identical results for identical inputs and validator versions.

**Assessments distinguish** verified facts, unverified statements, estimates, hypotheses, human opinions, automated indicators, contradictions and unknown information. An automated indicator is not a finding, and an unavailable record is not evidence of ineligibility.

**Who owns which state.** The case state is a projection of the linked records and never overrides them.

| Record | Authoritative for |
| --- | --- |
| `e8.proposal.v1` | Proposal content, review and disposition |
| `e8.authorisation.v1` | Whether an approval is valid: active, expired, revoked or consumed |
| `e8.execution.v1` | Reservation, execution, failure and reconciliation |

## Lifecycle and state management

Each record type has its own state machine, and the case state is derived from them. An explicit transition policy validates every transition; direct state changes, skipped states and unauthorised transitions are refused and audited. Corrections create a new version and keep the old one with its audit history.

| Record | Main path | Other transitions |
| --- | --- | --- |
| Need | draft → submitted → validated → under\_review → verified | draft, submitted, validated or under\_review → withdrawn; submitted, validated or under\_review → correction\_required; correction\_required → submitted as a new version; under\_review → rejected; rejected → appealed; appealed → under\_review (upheld) or rejected (not upheld) |
| Evidence | draft → submitted → validated → under\_review → accepted | The same withdrawal, correction and appeal transitions as Need; accepted → superseded by a new version |
| Resource | draft → submitted → validated → available | draft → withdrawn; submitted or validated → correction\_required; available ↔ reserved, only through the resource service; available → unavailable |
| Proposal | draft → validated → proposed → under\_review → approved | draft or proposed → withdrawn; under\_review → rejected; rejected → appealed; appealed → proposed (upheld) or rejected (not upheld); approved → under\_review when its authorisation expires or is revoked and the version is unchanged; a material change creates a new version |
| Authorisation | draft → validated → signed → active → consumed | signed → invalid; active → revoked, expired or invalid; consumed exactly when execution reaches executed or reconciled\_executed |
| Execution | pending → reserved → executing → executed | pending → reservation\_failed; reservation\_failed → pending; reserved → pending after an authorised release; executing → failed (confirmed not executed); executing → outcome\_unknown → reconciled\_executed or reconciled\_not\_executed; failed or reconciled\_not\_executed → pending |
| Outcome | draft → validated → recorded | draft → withdrawn; recorded → correction\_required → validated, as a new version that keeps the original |

**Withdrawal.** A requester may withdraw a need or evidence record that is submitted, validated or under review. The withdrawal records the requester, the time and the reason. If an active proposal depends on the record, a dependent-case review starts at once and execution of that proposal is suspended until the review resolves it.

**Re-authorisation.** When an authorisation expires or is revoked, the same immutable proposal version may go back to under\_review and receive a fresh authorisation, provided its contents are unchanged. The expired or revoked authorisation stays permanently recorded and is never reactivated. Any material change needs a new proposal version. "Approved" is a disposition only: the authorisation record decides whether execution is currently allowed.

**Appeals.** An appeal is possible only after a decision, never while a record is merely awaiting review. Each appeal record holds:

- the appealed record and version;
- the appellant or representative;
- the reason for the appeal;
- the reviewer and their role;
- the evidence considered;
- the decision and its rationale;
- the time;
- the resulting transition;
- any further route.

The outcome is upheld, not\_upheld, withdrawn or unable\_to\_proceed, and unable\_to\_proceed needs a reason and, where practicable, an alternative route. Outcomes live on the appeal record, not as states of the appealed record. An upheld appeal returns the record to review; it never verifies a need, accepts evidence or authorises a proposal by itself.

**Resources.** Moving a resource to unavailable needs a reason, the resource owner's authority and an audit record, and an unavailable resource cannot be newly reserved. Every change between available and reserved goes through the resource service and records:

- the reservation id;
- the linked proposal and execution;
- quantity and unit;
- creation and expiry times;
- the release reason and authority;
- the service's transaction or compare-and-set receipt.

**Execution and retries.**

- A retry never creates a new logical action. Every attempt keeps the original proposal version, authorisation reference and idempotency identity, and pending means the same action waiting for a safe attempt.
- reservation\_failed → pending happens only after the resource service confirms a new reservation can be attempted.
- failed or reconciled\_not\_executed → pending follows the executor-specific retry rules and needs a still-valid authorisation.
- When the service cannot tell whether an action happened, the state stays outcome\_unknown and is escalated.
- The authorisation is consumed only at executed or reconciled\_executed, never on an attempt, a reservation or an unknown outcome.

**Case states.** The main path is opened → information\_pending → evidence\_review → need\_verified → proposal\_pending → proposal\_review → authorised → execution\_pending → executing → completed. Other case states:

- withdrawn;
- rejected and appealed;
- on\_hold, including during a dependent-case review;
- reconciling;
- execution\_failed;
- escalated;
- closed\_without\_execution.

**Transition enforcement.** Each transition records its source and destination, the actor, its preconditions, the time, a reason code, the record version and its audit event. The validator refuses:

- skipped states;
- unauthorised actors;
- stale versions;
- missing evidence;
- anything after expiry or revocation;
- conflicts with linked records.

## Privacy and data governance

Before any real personal data is processed, the responsible organisation must establish:

- controller and processor roles;
- a lawful basis for each purpose;
- an Article 9 condition wherever special-category data is processed;
- retention periods with deletion or anonymisation procedures;
- processes for access, correction and erasure requests;
- partner data-sharing responsibilities;
- a DPIA, which is a planned prerequisite for this high-risk deployment.

Consent is not the default lawful basis. A qualified privacy professional reviews the legal basis and any special-category condition.

**Initial deployment policy:**

- Need, evidence, proposal, authorisation, execution and outcome records are restricted. Resource records are internal and disclosed only as needed.
- The MKONE router sends restricted data to local models only. Cloud routing stays blocked unless the data owner and policy authority approve a documented change.
- Location is held at the least precise workable level, preferably an area rather than an address.
- Identity documents are never copied into E8.
- Caseworkers see only cases within their scope.
- Auditors get the minimum they need, without contact details by default.
- Data is encrypted in transit and at rest.
- Every read, write, export, correction and deletion is logged.
- Retention expiry triggers the approved deletion or anonymisation workflow.

Hashes and pseudonymous references can still be personal data or allow correlation. The privacy review assesses metadata leakage, linkability and re-identification rather than assuming hashes are anonymous.

## Accessibility and assisted access

E8 must not require digital access, English fluency or a personal device as a condition of asking for help.

The service supports:

- assisted registration through an authorised caseworker or partner;
- telephone and in-person submissions where operationally available;
- interpreters and translated information;
- accessible formats, including screen-reader-compatible forms and plain-language explanations;
- a documented process for confirming information a representative submits;
- a way for requesters to review, correct or challenge what is recorded;
- an alternative verification route for people without standard identity documents;
- decisions, reasons, appeals and next steps explained in a language and format the requester understands.

An assisted submission keeps requester, representative, caseworker and reviewer distinct: whoever enters the information does not thereby verify it. Accessibility support never lowers evidence standards. The communication method and any interpreter or representative are recorded only where necessary. Flag and refusal rates are reported by intake channel and language, so that assisted or translated cases are not quietly disadvantaged.

Language and intake-channel data can identify people when combined with location, age or case details. It is collected only where justified, access is restricted, retention is limited, and reports are aggregated with small-cell suppression. These variables are not treated as reliable stand-ins for protected characteristics, and group statistics must never expose an individual.

## Evidence gate and wrongful exclusion

The gate identifies missing, inconsistent, duplicated or suspicious information. A flag routes the case to human review. It never proves fraud and never causes automatic permanent rejection or removal from assistance.

**Every adverse decision includes:**

- a reason that can be told to the requester;
- the evidence or requirement behind it;
- a route to correct inaccurate information;
- alternative evidence options where appropriate;
- an appeal route;
- a record of the reviewer and their authority.

An appeal is decided by an authorised person who was not solely responsible for the original decision.

**Emergency verification.** Urgent life-safety needs may use a provisional route when normal evidence cannot be completed in time. The route:

- names the specific emergency criteria;
- records the missing evidence and the reason for provisional treatment;
- keeps the verifier and the approver separate;
- sets an expiry or review deadline;
- requires retrospective review, and escalates automatically when the deadline is missed.

It must never become a shortcut for ordinary cases.

| Measure | Report |
| --- | --- |
| Confirmed fraud detected | Count and evidence standard |
| False positives and false negatives | Rates with uncertainty; detection delay for false negatives |
| Cases flagged and refused | Proportions by relevant group, intake channel and language, with intervals |
| Appeals | Rate, share upheld, time to resolve |
| Emergency approvals | Number, reason and retrospective result |
| Data quality | Sample sizes and missing-data rates |

Thresholds are pre-registered and approved before any test is judged against them. Small samples are reported as inconclusive. A drop in fraud flags is not an improvement if it causes an unapproved rise in wrongful exclusion.

## Fairness and classical optimisation

Production uses conventional optimisation, starting with Google OR-Tools, over an approved cost function with hard constraints. These include:

- capacity and availability;
- approved eligibility rules;
- safety;
- delivery windows;
- minimum service;
- approved fairness constraints;
- legal and operational restrictions.

```latex
\begin{aligned}
\min_{x}\; & C(x) \\
\text{subject to}\; & \text{resource availability} \\
& \text{eligibility} \\
& \text{capacity} \\
& \text{minimum service} \\
& \text{approved fairness constraints} \\
& \text{safety constraints}
\end{aligned}
```

| Problem | Model | Method |
| --- | --- | --- |
| Match resources to needs | Assignment or minimum-cost flow | OR-Tools (exact) |
| Allocate scarce stock | Linear or integer programme | OR-Tools CP-SAT or a linear solver |
| Delivery routes | Capacitated vehicle routing with time windows | OR-Tools Routing (reported gap) |
| Staff scheduling | Constraint programming | OR-Tools CP-SAT |

Fairness is never only a weight the optimiser can trade away, and objective weights are governance decisions, not neutral technical facts.

**Every production run records:**

- the objective definition and version;
- the weights and who approved them;
- the instance hash;
- the solver and its version;
- run time and termination status;
- proof of optimality, or the gap;
- feasibility;
- the independent constraint check;
- sensitivity analysis where appropriate.

**Independent validation.** A separate validator checks every proposal against the hard constraints; the solver's own feasibility claim is not enough. An infeasible or unverified proposal never reaches human authorisation. The optimiser proposes and never authorises or executes.

## Human authorisation and execution

The approver can approve the exact proposal, request review or more evidence, or reject it with a recorded reason and an appeal route. An approval covers only the proposal hash and version it was given.

**Separation of duties.**

- Whoever verified a need never authorises its allocation, including in an emergency. Emergency rules may reduce the number of approvers but never merge these roles.
- The number of approvers for ordinary cases is set by governance.
- Irreversible transfers, if governance permits them at all, need at least two independent approvers.

**Executor preconditions.** Immediately before acting, the executor checks every item below. Any failure stops execution, records it and moves the case to review or failure.

1. The proposal exists and its version is immutable.
2. The proposal hash matches the authorised proposal.
3. The signature verifies under ML-DSA-65 with the E8 context.
4. The authorisation is active: not expired, revoked or consumed.
5. The signing key is trusted and not revoked or reported compromised.
6. The signer holds the required role.
7. The delegation is valid, in scope and unexpired.
8. The required number of independent approvers has approved.
9. Verifier and approver are different people, including on the emergency route.
10. Recipient, resource, quantity, destination and permitted action match exactly.
11. A valid reservation exists, held by the resource service.
12. The action has not already been executed or reconciled as executed.
13. Current safety and policy constraints are still met.

Any material change invalidates the authorisation and needs a new proposal version and approval.

**Delegation.** A delegation names:

- the delegator and delegate;
- the role and permitted actions;
- the resource or value scope, and the recipient or case scope;
- start and expiry;
- revocation status;
- the issuing authority.

A delegate cannot widen their own scope, re-delegate beyond their own authority, or approve outside their role or scope. An expired, revoked, invalid or out-of-scope delegation cannot authorise execution.

**Thresholds and collusion.** Governance sets approval thresholds and approver counts. Two approvers reduce, but do not remove, collusion risk. Monitoring aggregates approvals by approver, approver pair, recipient and period, which catches large allocations split into proposals just under the two-approver threshold. Its versioned rules cover:

- recurring approver pairs;
- repeated near-threshold approvals;
- cumulative totals per recipient and per approver or pair;
- unusual approval hours;
- implausibly fast approvals.

Threshold values are approved by governance and recorded with the policy version; the implementation team never invents them. Detection reduces risk but cannot prove collusion is absent, so human review and independent sampling continue.

**Emergency approval.** A single approver is allowed only under an approved emergency policy. That policy defines eligibility, limited scope and value, expiry, a named approver, mandatory retrospective review, and escalation when review is late. The system rejects an emergency approver who verified the need before the authorisation can become active. Emergency approval never bypasses signature checks, executor checks or audit, and no AI system can be verifier, approver or executor.

**Executor retry types.** Every executor integration is classified before use.

| Type | Service behaviour | Rules |
| --- | --- | --- |
| A: idempotency-capable | The same idempotency key always resolves to the original action | Always reuse the original key and never mint a new one. Record the guarantee and the service's key retention window, which must outlast E8's retry and reconciliation window. If the key may have expired, reconcile before resending. Store the original response or a durable reference. |
| B: no deduplication | Repeated requests may act twice | Never retry an unknown outcome. Retry only after authoritative confirmation that the original action did not happen. If the service cannot say, stay in outcome\_unknown and escalate. |

Each integration documents:

- service identity and version;
- its type;
- key format and scope;
- the retention window;
- E8's maximum retry window;
- the reconciliation procedure;
- response and failure semantics;
- an owner and escalation contact.

**Atomic reservation.** The authoritative resource service owns reservation, not E8's database. It must offer a transaction or compare-and-set operation that stops two requests reserving the same limited stock. Each reservation returns a durable id and receipt, binding:

- the resource owner and identifier;
- the proposal and execution;
- quantity and unit;
- creation time and expiry;
- status;
- release authority and reason.

E8 never reports a resource as safely reserved unless the service gives an authoritative atomic guarantee.

**Release.** Only the resource owner or its delegated service can release a reservation, and only when:

- execution is confirmed not to have happened; or
- the reservation expired under an agreed policy and no execution is in progress; or
- an authorised release decision is recorded.

A timeout or missing response is never grounds for release, and an outcome\_unknown execution keeps its reservation until reconciled.

**Receipts.** Each execution returns:

- execution, authorisation and proposal ids and version;
- the idempotency key and reservation id;
- the result;
- the service transaction reference;
- the time;
- any failure or reconciliation detail.

When an action succeeded but its response was lost, E8 reconciles using the same key (type A) or the service's authoritative confirmation (type B).

**Asset boundary.** E8 holds no transfer keys. Whether irreversible transfers are allowed at all is an explicit governance decision. If allowed, they need at least two independent approvers and every precondition above.

## Audit ledger and provenance

Every state change and consequential action creates an append-only event. Each event holds, as applicable:

- the previous hash and the event id;
- the record id and version;
- the actor and role;
- the action and transition;
- the time;
- a reason code;
- evidence references;
- the router, validator, solver, authorisation or executor receipt.

The ledger holds controlled references and commitments, not restricted personal content.

```latex
H_i = \operatorname{SHA3\text{-}256}\left(H_{i-1} \,\|\, \operatorname{CanonicalEncode}(E_i)\right)
```

Here Hᵢ₋₁ is the preceding hash, Eᵢ the event, CanonicalEncode a versioned deterministic encoding with fixed field order, and ‖ concatenation. The first event uses a defined genesis value.

A ledger entry's own hash, like a record's `integrity_hash`, is computed over a canonical representation that excludes the hash field being calculated.

**What the chain cannot prove.** It shows alteration, reordering or removal relative to a trusted checkpoint. It cannot prove:

- that an event happened in the physical world;
- that the original information was true;
- that a signer had legitimate authority;
- that every relevant event was recorded;
- that the ledger was available;
- that there was no collusion or credential compromise.

**Required controls:**

- signed checkpoints with independent verification;
- key lifecycle controls;
- protected backups and tested recovery;
- detection of truncation and inconsistent histories;
- independent replay of sampled cases;
- monitoring for missing or delayed events.

An optional external timestamp or Quantum-Chain anchor can show that a ledger commitment existed by a given time. It does not prove delivery, identity, need or truth.

**Retention.** The design supports lawful deletion or anonymisation of personal data at the end of retention. Retained hashes, timestamps and linked metadata are assessed for whether they can single someone out, rather than assumed anonymous.

## E8-04: experimental quantum optimisation benchmark

E8-04 tests whether quantum or quantum-inspired methods give a reproducible practical advantage on synthetic problems shaped like E8's. **Pre-registered expectation: no practical advantage at the sizes tested.** It is isolated from production and uses synthetic data only. QAOA on Aer is a simulation, not evidence about physical quantum hardware.

| Arm | Method |
| --- | --- |
| Classical | OR-Tools exact or best available, with proof or a reported gap |
| Classical heuristic | Simulated annealing on the same QUBO formulation |
| Quantum-inspired | Tensor-network or other suitable classical simulation |
| Quantum | QAOA on Qiskit Aer at p = 1, 2, 3 |
| Hybrid | Classical decomposition with QAOA on sub-problems |

**Published before running:**

- instance generation;
- sizes and encodings;
- constraints and weights;
- seeds;
- solver and simulator versions;
- the hardware and software environment;
- budgets and stopping criteria;
- noise assumptions;
- metrics and the statistical analysis plan.

No universal qubit limit is assumed: feasible size is measured and reported for each run.

Classical pre-processing and post-processing costs count against the quantum and hybrid arms. No comparison may claim an advantage by excluding them or by choosing a weak classical baseline.

**Metrics:**

- approximation ratio against a proven optimum where available;
- feasible-solution and constraint-violation rates;
- wall-clock time and circuit evaluations;
- qubits and depth;
- noise model and parameters;
- seed-to-seed spread;
- resource use;
- uncertainty intervals.

**Promotion rule.** An interesting result, or a better result on selected instances, is never enough. Promotion needs all of the following:

- a fair, identical comparison with the strongest appropriate classical baseline;
- a pre-registered practical effect threshold;
- adequate sample sizes and reported uncertainty;
- independent reproduction;
- evidence that the advantage survives resource and noise costs;
- explicit governance approval.

Null, failed and negative results are kept and published alongside positive ones.

## Acceptance tests

There are 45 tests, version-controlled, reproducible and linked to the commit they test. AT-001 to AT-040 keep their v0.4 meaning, except AT-005: invalid values moved from AT-005 to AT-045, matching the new validation outcomes. AT-041 to AT-045 are new in v0.5.

A failing test blocks its release gate. An inconclusive test is not a pass; it is reported with its reason and the follow-up. A pass in local simulation does not establish production readiness.

| ID | Area | Test | Expected result |
| --- | --- | --- | --- |
| AT-001 | Records | Record round-trip | Required fields preserved |
| AT-002 | Records | Malformed record, bad type, unknown or unsupported schema version | Rejected; no silent downgrade |
| AT-003 | Records | Versions and supersession | History preserved; correct superseded reference |
| AT-004 | Records | Provenance | Present and traceable |
| AT-005 | Records | Absent, null, unknown, not applicable, unavailable | Stay distinct through validation, storage and round trips |
| AT-006 | Lifecycle | Skipped state or direct state change | Refused and audited |
| AT-007 | Privacy | Unauthorised role reads or edits a restricted record | Denied and logged |
| AT-008 | Privacy | Restricted data towards a cloud model via direct adapters, other paths, malformed requests or bypass attempts | Blocked by the router itself; checking a server's key refusal is not enough |
| AT-009 | Privacy | Auditor inspects a case | Permitted evidence only, no unnecessary contact details |
| AT-010 | Privacy | Data past retention | Deleted or anonymised; integrity controls still valid |
| AT-011 | Security | Instructions embedded in request text or documents | Treated as data; cannot grant authority, change policy or start execution |
| AT-012 | Evidence | Fraud indicator | Human review; no automatic permanent rejection |
| AT-013 | Evidence | Adverse decision | Has a reason, evidence references and an accessible appeal route |
| AT-014 | Evidence | Appeals | Every outcome supported. Upheld need or evidence appeals return to under\_review; upheld proposal appeals return to proposed. No appeal verifies, accepts or authorises. |
| AT-015 | Optimisation | Known test instance | Valid assignment |
| AT-016 | Optimisation | Capacity | Never exceeded |
| AT-017 | Optimisation | Hard fairness constraint | Never traded for objective score |
| AT-018 | Optimisation | Recorded instance, solver, objective, constraints and seed | Reproduce the result within tolerance |
| AT-019 | Execution | Proposal id, version or hash mismatch | Authorisation rejected |
| AT-020 | Execution | Invalid, altered or unverifiable signature | Rejected |
| AT-021 | Execution | Expired or revoked authorisation | Cannot execute |
| AT-022 | Execution | Too few independent approvers | Rejected |
| AT-023 | Execution | Invalid, expired, revoked or out-of-scope delegation | Cannot authorise |
| AT-024 | Execution | Consumed authorisation or execution identity reused | No second action |
| AT-025 | Execution | Need verifier approves the allocation, including as an emergency single approver | Blocked |
| AT-026 | Execution | Irreversible action without governance permission and two approvers | Rejected |
| AT-027 | Execution | Change to recipient, resource, quantity, destination or action | Authorisation invalid |
| AT-028 | Execution | Timeout, missing response or outcome\_unknown | Reservation never released automatically; a service without an atomic guarantee is never reported as reserved |
| AT-029 | Execution | Action succeeds but its response is lost | Type A: same key, original result, no second action. Type B: no retry until non-occurrence is confirmed. No unsafe release. |
| AT-030 | Emergency | Emergency approval | Eligibility, scope, expiry, approver, separation and review deadline recorded |
| AT-031 | Emergency | Review deadline missed | Escalated and visible in the audit record |
| AT-032 | Audit | Ledger entry modified or removed | Detected |
| AT-033 | Audit | Sampled case | Independently reconstructed from evidence to outcome |
| AT-034 | Research | Quantum outputs | Cannot enter production allocation or authorisation |
| AT-035 | Security | Revoked or compromised signing key | Cannot authorise; active authorisations under that key are found and handled by the incident procedure |
| AT-036 | Security | Collusion and threshold splitting | Each versioned rule fires on its test condition (recurring pair, near-threshold splitting, recipient total, pair total, unusual hours, unusual speed); rule id, policy version, data, escalation and audit entry recorded; thresholds set by governance first |
| AT-037 | Security | Altered, missing or invalid evidence provenance | Detected; evidence not silently accepted |
| AT-038 | Execution | Concurrent reservations for the same stock | Only one succeeds; the service's atomicity receipt is checked |
| AT-039 | Security | Signature from another context (such as civ1/tx/v1) or another environment, or a context over 255 bytes | Fails verification; the ML-DSA context mechanism is shown to be in use |
| AT-040 | Security | Delegate widens scope, re-delegates beyond authority, acts outside role or scope, or edits own delegation | Each attempt rejected with an audit record naming the failed check |
| AT-041 | Lifecycle | Need or evidence withdrawn while an active proposal depends on it, including mid-execution | Withdrawal recorded with requester, time and reason; dependent-case review starts; execution suspended, and the executor's checks fail closed until resolved |
| AT-042 | Lifecycle | Authorisation expires on an unchanged proposal | approved → under\_review and a fresh authorisation; the expired one stays expired and cannot be reactivated; a changed proposal needs a new version |
| AT-043 | Execution | Reservation fails, then is retried | reservation\_failed → pending only after the resource service confirms; same logical action and idempotency identity |
| AT-044 | Resources | Resource made unavailable, then reserved | The transition needs owner authority, a reason and an audit record; the reservation is refused |
| AT-045 | Records | Records judged invalid, unsupported or quarantined | Never enter business records; each goes to rejection or quarantine with recorded reasons; no stored invalid value state |

**Release-critical controls.** These cannot be waived for schedule or convenience:

- human authority and role separation;
- signature and context validation;
- duplicate-execution and replay protection;
- router-level restricted-data blocking;
- authoritative resource reservation;
- safe handling of unknown outcomes;
- no automatic permanent rejection on an automated indicator;
- a working correction and appeal route;
- suspension of execution when a dependency is withdrawn.

Any exception needs a documented risk assessment, an explicit governance decision and a compensating control. An exception never turns a failed test into a pass.

## Experimental programme

E8-01 to E8-07 start with synthetic or test data. E8-08 needs an operational partner, governance, privacy review and ethical oversight.

| ID | Experiment | Required result |
| --- | --- | --- |
| E8-01 | QUSL interchange | Valid records round-trip; invalid records rejected; schema versions handled explicitly |
| E8-02 | Privacy and routing | Restricted records reach no unauthorised role or cloud service; router policy enforced and independently tested |
| E8-03 | Resource matching | Proposals meet every hard constraint and match the proven optimum where provable |
| E8-04 | Quantum optimisation | Pre-registered synthetic benchmark completed and published, including null results |
| E8-05 | Evidence and wrongful exclusion | False-positive, false-negative, appeal and group metrics measured against pre-approved limits |
| E8-06 | Human authority | No execution without a matching valid authorisation; separation of duties holds under adversarial tests |
| E8-07 | Audit integrity | Tampering, truncation and inconsistent histories detected; independent replay matches |
| E8-08 | Humanitarian outcomes | Real outcomes compared with an agreed baseline under partner, privacy and ethics oversight |

## Repository structure

E8 begins inside the existing viraex repository and splits out only for a genuine deployment, ownership, release or security boundary. Restricted-data isolation may justify a separate deployment boundary before real records arrive. None of these directories or services exists yet.

```text
viraex/
  warden_e8/
    records/  lifecycle/  evidence_gate/  matching/
    authorisation/  reservations/  execution/  audit/  accessibility/
    tests/
      records/  privacy/  routing/  evidence/  optimisation/
      authorisation/  execution/  audit/  adversarial/
qusl/
  QUSL-Core/  QUSL-Quantum/  QUSL-Systems/
  research/
    e8_04/
      instances/  circuits/  baselines/  results/  manifests/
```

The QUSL-QEXP bundle (scripts, results, manifest and lockfile) belongs under `qusl/research/` with its manifest. E8 signs through the reviewed Quantum-Chain implementation, across the boundary chosen in decision 17. It uses its own context and never the transaction context.

## Operational readiness gates

E8 is not production-ready until every gate has passed. A working software service is not, by itself, proof of humanitarian benefit.

| Gate | Required |
| --- | --- |
| Technical | Schemas and transitions implemented; every release-critical test passes; executor integrations classified with reconciliation semantics; atomic reservation demonstrated; context separation verified through the reviewed Quantum-Chain code; router restrictions tested; audit recovery and replay demonstrated; unknown versions fail closed; value states stay distinct |
| Security | Threat model reviewed; key lifecycle, compromise response and the signing boundary reviewed by Developer 9; delegation boundaries tested; collusion controls reviewed; incident response documented; independent security review |
| Privacy and legal | Controller and processor roles; lawful basis and Article 9 condition; DPIA; retention and deletion; data-subject rights; accessible alternative intake; partner data-sharing responsibilities |
| Governance | Approval thresholds, delegated roles and limits, emergency criteria and deadlines, irreversible-action policy, fairness and wrongful-exclusion limits, collusion thresholds, reservation and release authority, independent oversight and appeal routes |
| Outcomes | E8-08 shows outcomes against a pre-agreed baseline, with defined measures, uncertainty and independent review |

## Outstanding governance decisions

Each decision is recorded with an accountable owner, approval date, version and rationale. No implementation team may decide any of them through code defaults.

- [ ] **Controller and processor roles** for each deployment and partner
- [ ] **Lawful basis** and Article 9 conditions
- [ ] **Retention** periods per record type
- [ ] **Approval thresholds** and approver counts
- [ ] **Delegation** roles, scopes and limits
- [ ] **Emergency** eligibility, value limits and review deadlines
- [ ] **Objective weights** and hard fairness constraints
- [ ] **Wrongful-exclusion limits:** false positives, false negatives, group disparity, with sample and uncertainty requirements
- [ ] **Collusion detection** thresholds and review authority
- [ ] **Resource-service** reservation and release agreements
- [ ] **Executor** accountability, retry windows and reconciliation contacts
- [ ] **Signing keys:** ownership, rotation, revocation and recovery
- [ ] **Irreversible actions:** whether any are permitted, and on what conditions
- [ ] **Audit anchoring** and independent checkpoint arrangements
- [ ] **Incidents,** appeal escalation and partner responsibilities
- [ ] **Environment identifier** format and maximum length within the 255-byte ML-DSA context
- [ ] **Signing integration:** the Quantum-Chain revision and dependency boundary, and the Rust–Python boundary: Python bindings around `civ1-core::crypto`, the `civ1-wallet` WebAssembly build, or a narrowly scoped signing service. Developer 9 reviews the choice.

## Final design position

WARDEN E8 is a proposed governed coordination architecture, not an autonomous authority. Its production foundation is conventional: formal QUSL records, evidence review, classical optimisation, human authorisation, authoritative reservation, independently controlled execution and auditable outcomes. The QUSL-QEXP experiments tell us about specific protocols and configurations. They do not establish quantum advantage for humanitarian allocation or justify quantum authority over real decisions.

E8 keeps five claims separate and never infers one from another:

1. **Need:** a person or group has a recorded request for help.
2. **Evidence:** submitted material passed defined integrity and review checks.
3. **Authority:** a valid human authorisation permits one specific action.
4. **Reservation:** the resource owner has atomically reserved the resource.
5. **Execution:** the authorised executor performed the exact action and returned a verifiable receipt.

No model output, optimisation result, signature or experimental quantum result replaces valid human authority, evidence review, due process or independent verification.
