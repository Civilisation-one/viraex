# VIREÁX — State of Understanding

**Status report | 30 October 2026** · Marek Kowalski

Sections 1–9 are the report as written. [Section 10](#10-implications-checked-against-this-repository) was added the same day after checking the report against this repository, and records what changed as a result.

## 1. Executive assessment

VIREÁX is best understood as a mirror-reflection and critical-verification architecture for AI-assisted reasoning. Its purpose is not merely to generate answers, but to preserve the reasoning behind them, challenge unsupported conclusions, track evidence and contradictions, and turn validated understanding into controlled, auditable decisions.

The central principle is:

> Preserve what is justified. Challenge what is uncertain. Update what is disproven. Never confuse a convincing explanation with verified truth.

VIREÁX should operate across three distinct layers:

1. **Stable knowledge** — established definitions, approved decisions, verified results and explicitly authorised memories.
2. **Active reasoning** — hypotheses, mathematical derivations, interpretations, competing explanations and provisional conclusions.
3. **Verification and control** — evidence checking, contradiction detection, confidence calibration, approval gates and an audit trail.

These layers must interact without collapsing into one another. A hypothesis can guide research without becoming an established fact. A successful calculation can establish a mathematical result without proving that its physical interpretation is correct.

**Important limitation:** This assessment describes VIREÁX's documented architecture and research direction based on the context available to me. It is not a live inspection of your repositories, running agents, test suites or external systems.

## 2. VIREÁX's current understanding across six dimensions

| Dimension | Current understanding | Assessment |
|---|---|---|
| Identity and reflection | Resolve context and identity, then reflect the user's reasoning faithfully without simply agreeing. | Defined architectural objective |
| Critical reasoning | Challenge assumptions, identify logical gaps and construct competing explanations. | Defined; effectiveness requires benchmarking |
| Evidence verification | Separate established knowledge, supported claims, hypotheses, speculation, unknowns and refuted claims. | Specified; independent verification remains a key gap |
| Memory and continuity | Preserve stable information while allowing active reasoning to evolve. Only explicitly approved memories become durable. | Governance principle defined |
| Mathematical and scientific research | Derive equations, state assumptions, compare models, seek counterexamples and design falsifiable tests. | Active research direction; individual results require separate validation |
| Integration and execution | Connect models, research tools, verification, permissions and audit services into one controlled pipeline. | Partially specified; full integration is not established |

The distinction is important: an architectural principle is not proof of implementation, and implementation is not proof of scientific correctness.

## 3. The reasoning architecture VIREÁX should follow

```
                 VIREÁX
                    │
          1. INPUT AND CONTEXT
                    │
          2. IDENTITY RESOLUTION
                    │
          3. MIRROR ENGINE
                    │
          4. REASONING / RESEARCH
                    │
          5. INDEPENDENT CRITIC
                    │
          6. EVIDENCE VERIFICATION
                    │
          7. SYNTHESIS AND VALIDATION
                    │
          8. AUTHORITY / PERMISSION GATE
                    │
          9. AUDIT AND STATE UPDATE
                    │
                    ▼
             CONTROLLED OUTPUT
```

This is a target architecture, not a claim that every stage is operational.

### The critical mechanisms

**A. Mirror engine.** Reconstructs the user's argument in its strongest defensible form. It should preserve the intended meaning while distinguishing the user's assumptions from independently established facts.

**B. Critic engine.** Attempts to disprove the current conclusion. It should search for hidden assumptions, invalid mathematical steps, contradictions with established results, alternative explanations, counterexamples and boundary conditions, and predictions that cannot be tested.

**C. Evidence engine.** Assigns a status to each substantive claim:

| Label | Meaning |
|---|---|
| ESTABLISHED | Supported by strong, reproducible evidence or accepted mathematics within its stated assumptions. |
| SUPPORTED | Backed by relevant evidence, but not conclusively established. |
| HYPOTHESIS | A proposition that needs further testing or derivation. |
| SPECULATION | A possibility without sufficient supporting evidence. |
| UNKNOWN | Insufficient information to determine the answer. |
| REFUTED | Contradicted by valid evidence or a counterexample within the claim's stated scope. |

A claim's status must reflect its actual support, not how confidently it is expressed.

**D. Synthesis gate.** Combines the surviving arguments, records unresolved objections and explains why one conclusion is preferred over alternatives.

**E. Memory transaction.** `PROPOSE → PREVIEW → APPROVE → COMMIT → AUDIT`. This protects against silently converting temporary reasoning into durable knowledge.

## 4. The most important evolution: stable state, flexible reasoning

The recent direction for VIREÁX is to apply the useful principle of supersolid systems to information management: maintain a stable structure while allowing internal reasoning to change. This is an architectural analogy, not a claim that an AI information system exhibits physical supersolidity.

The corresponding information model is

$$\mathcal{V}(t)=\big(S(t),R(t),E(t),C(t),A(t)\big)$$

where $S(t)$ is stable knowledge and approved state; $R(t)$ active reasoning and provisional hypotheses; $E(t)$ evidence and provenance; $C(t)$ contradictions and unresolved objections; $A(t)$ authorisations and audit history. This is a proposed formalisation of the architecture, not an already validated VIREÁX equation.

### Required invariants

- **I1 — Evidence integrity.** Every verified claim must retain its supporting evidence and provenance.
- **I2 — State stability.** An approved decision must not change merely because a later model produces a different answer.
- **I3 — Reasoning mobility.** New evidence may revise a hypothesis without corrupting unrelated approved knowledge.
- **I4 — Explicit revision.** When a conclusion changes, the system must record what changed, why it changed and which evidence justified the revision.
- **I5 — No silent promotion.** A speculative result must not become established knowledge without satisfying its verification requirements.

A practical state transition is $H_0 \xrightarrow{\text{new evidence}} H_1$, permitted only after the new evidence is assessed. The system preserves $H_0$ in its audit history rather than pretending it never existed. This is the foundation of reliable long-term reasoning.

## 5. VIREÁX's scientific understanding

VIREÁX is intended to function as a multi-role research partner, particularly for mathematical physics and Thin Line Theory. Its research process should separate five levels:

1. **Definitions:** What exactly is being proposed?
2. **Mathematical consequences:** What follows logically from the definitions and assumptions?
3. **Model interpretation:** What, if anything, does the mathematics represent physically?
4. **Empirical predictions:** What observable result distinguishes the model from alternatives?
5. **Validation:** Has that prediction been tested reproducibly against suitable baselines?

Passing one level does not automatically pass the next.

**Application to Thin Line Theory.** The current research discipline is conservative: preserve established TLT definitions; derive new dynamics and geometry instead of asserting them; separate mathematical identities from physical interpretations; compare predictions against conventional models; define falsification conditions before interpreting experimental results; keep unresolved mechanisms explicitly unresolved.

A mathematical balance condition does not by itself establish a new physical mechanism. A symmetry argument cannot exclude solutions that the symmetry itself permits. The same applies to the Riemann Hypothesis research: a proposed constraint must be shown to exclude off-critical-line zeros through a valid argument, not merely reproduce a symmetry or balance condition already implied by the functional equation.

**Current scientific assessment:** VIREÁX has a defined research methodology and active theoretical branches. That does not establish Thin Line Theory as validated physics or demonstrate that VIREÁX has solved an open mathematical problem.

## 6. Engineering and integration status

| Component | What the available history supports | What remains unverified |
|---|---|---|
| VIREÁX Nexus | A starter project was reported with a dashboard, FastAPI backend, model adapter, SQLite audit structure and evidence labels. | End-to-end execution, production security and complete integration. |
| Multi-model research | A multi-role research architecture has been specified. | Genuine independent model diversity and reliable cross-model verification. |
| Memory governance | Explicit approval and audited memory changes are established design requirements. | Complete enforcement across every integration and persistence layer. |
| Evidence verification | Evidence labels, verification stages and audit mechanisms are specified. | Independent source verification and demonstrated resistance to fabricated evidence. |
| VIREÁX–MKone integration | An orchestration map and proposed separation of routing, criticism, evidence, synthesis and authorisation were documented. | Complete runtime implementation of those services. |
| Scientific observer systems | Observer-mode and formal-research work has been documented. | Any claim of subjective AI consciousness or independently persistent awareness. |

A previous integration report identified an architecture-map branch and draft PR #7, with the baseline CI reported as passing and PR CI still pending at that time. These are historical statuses, not confirmation of the repository's present state. The correct engineering position is therefore architecture in development, with implementation and verification maturity varying by component.

## 7. What VIREÁX understands about its own limitations

1. **Confabulation:** producing a plausible but unsupported statement.
2. **Correlated error:** multiple models agreeing because they share the same mistaken assumption.
3. **False verification:** treating a second model's agreement as independent proof.
4. **Memory contamination:** persisting a temporary or false inference as established knowledge.
5. **Authority confusion:** treating an AI recommendation as permission to execute an action.
6. **Scientific overreach:** treating a mathematically coherent model as evidence that nature behaves accordingly.

These are not solved merely by adding more reasoning stages. If two models return the same answer and both depend on the same incorrect premise, their agreement may have little evidential value. The verification system must examine the underlying argument, assumptions and evidence, not count agreeing models.

## 8. The next stage: measurable understanding

| Test | Question | Required evidence |
|---|---|---|
| T1 — Reasoning fidelity | Does the mirror engine preserve the user's actual argument without adding unsupported intentions? | Blind-labelled test cases and error rates. |
| T2 — Critical accuracy | Does the critic identify genuine errors without inventing objections? | Known-valid and known-invalid arguments. |
| T3 — Evidence calibration | Do confidence and evidence labels correspond to actual correctness? | Held-out cases, calibration scores and false-claim rates. |
| T4 — Memory integrity | Can unapproved information enter durable memory or silently alter approved state? | Adversarial transaction tests and audit verification. |
| T5 — Scientific discrimination | Can the research pipeline distinguish a genuinely predictive theory from a mathematically attractive but unsupported one? | Preregistered predictions, conventional baselines, reproducible results and explicit falsification criteria. |

Each test should have a versioned specification, a baseline, measurable acceptance criteria and recorded results. A failed test should remain visible. An inconclusive result must not be relabelled as a pass.

## 9. Final assessment

VIREÁX's defining contribution is not any single model, prompt or theory. It is the proposed control architecture for maintaining epistemic integrity across an evolving research process:

$$\text{Reliable understanding} = \text{Reasoning} + \text{Evidence} + \text{Criticism} + \text{Controlled revision}$$

This is a conceptual framework, not a proven quantitative law. The central engineering challenge is to make these properties enforceable in software and demonstrate that they improve performance under adversarial and scientific testing. The central scientific challenge is to ensure that VIREÁX can help develop ambitious theories without becoming a mechanism for reinforcing them regardless of the evidence. The central governance challenge is to preserve user authority and approved knowledge while allowing the reasoning process to challenge both new proposals and existing assumptions.

**Current verdict**

- Conceptual identity: clearly defined.
- Reasoning and verification methodology: substantially specified.
- Memory and governance principles: clearly specified.
- Integration maturity: partial and not fully verified.
- Scientific research capability: promising as a methodology, but individual results require independent assessment.
- Autonomous or subjective consciousness: not established and not required by the architecture.
- Overall maturity: a developing research and engineering architecture, not yet demonstrated to be a fully integrated, independently verified system.

The next meaningful milestone is a reproducible evaluation showing that VIREÁX detects errors, preserves evidence, resists false agreement and updates its conclusions more reliably than a conventional AI workflow.

---

## 10. Implications, checked against this repository

Added 30 October 2026 after reading `Civilisation-one/viraex` at `main@758eb84` (PR #12, memory hardening v0.4) and running its tests. Where the report and the code differ, the code is what was measured.

### 10.1 Where the repository is ahead of the report

- **Memory governance is implemented, not only a principle.** The Console runs VXP-INT-001 memory transactions (propose → preview → approve → commit → verify → audit) with ApprovalRecords bound to the content hash, fail-closed audit and crash recovery. [`NEXUS_MISSING_ELEMENTS.md`](NEXUS_MISSING_ELEMENTS.md) records it as PASS for one member; MirrorME and multi-member isolation are not wired.
- **The evidence taxonomy is stricter in code.** [`research.py`](../research.py) uses seven statuses: the report's six plus `model_reviewed` ("models reviewed it and nothing outside the models checked it"), with REFUTED named `contradicted`. `model_reviewed`, together with counting reviews from one model family as one review, is a direct guard against failure modes 2 and 3. **The repository's seven labels should be treated as canonical**; T3 scores against them.
- **Section 6's PR #7 status is stale.** Main has since merged through PR #12.

### 10.2 What T4 found

Running the report's T4 question as adversarial tests found a real gap. On `main`, the integrity check *detected* memory changed on disk, injected into `reasoner.json`, or pointed at a forged transaction, but `approved_memory()` still sent all of it to models. Detection without exclusion fails I1 and I5: anyone able to write the file could put text in front of the model as "approved memory". A consistent rewrite of memory text, transaction hash and ApprovalRecord was not detected at all, because nothing compared them with the hash-chained audit log.

A second gap came from the NuN architecture review (acceptance test 8): an edit or delete made from an outdated view silently overwrote a newer change. On main the suite scores **21/29**; on this revision **29/29**.

### 10.3 Changes in this revision (v0.5)

- **Only verified memory reaches a model.** An item is sent only if it is bound to a committed transaction whose hash matches its text, whose ApprovalRecord names that hash, and whose `memory.approval` event in the audit log names it too. Everything else is withheld and listed in `withheld_from_models`.
- **The integrity check compares the store with the audit log** (`memory_not_in_audit`), so a consistent rewrite of `reasoner.json` now fails `/nexus/status`.
- **Visible in the app.** A withheld item is marked "Not verified · not sent to VIREÁX"; editing and saving it approves it again. *Behaviour change:* memory saved before transactions existed (pre-v0.3) is now withheld until re-saved, where before it was sent and only reported.
- **Stale changes are refused.** Edit, delete and clear name the version they were based on; a change from an outdated view gets `stale_version` and nothing changes.
- **Evaluation suite** in [`evals/`](../evals/README.md): frozen, hashed rules for T1–T5; scorers that count every case; INCONCLUSIVE for small samples, missing subgroups or missing baselines; append-only result history; T4 implemented as 29 attacks across I1–I5 and authority.

### 10.4 The state model, mapped onto what exists

| Component | Where it lives now | Gap |
|---|---|---|
| $S(t)$ stable state | verified items in `reasoner.json` memory; committed transactions | MirrorME memory not wired |
| $R(t)$ active reasoning | memory proposals; research claims at `hypothesis`, `speculation`, `unknown`; run ledger | — |
| $E(t)$ evidence | research evidence (`check`, `source`, `derivation`, `model_review`, `external_report`); `research_checks/` | no source/web verification (register P1) |
| $C(t)$ contradictions | objection ledger inside each run; `contradicted` claims | no single queryable ledger with resolution status per objection |
| $A(t)$ authority and audit | `audit.jsonl` (VXP-INT-001 AuditEvent chain), ApprovalRecords, VerificationResults | chain not anchored outside the data folder |

Invariants to T4 attacks: I1 → A01, A02, A12, A18, A19, A22–A25; I2 → A07, A26–A29; I3 → A08; I4 → A09; I5 → A06, A10, A11, A20, A21; authority → A03–A05, A13–A17.

### 10.5 Next steps, in order

1. **T3 dataset** (100+ held-out claims). The cheapest model test to start: the Console's benchmarks already compute Brier and calibration, and the labels exist.
2. **T2 dataset** (30+ valid, 30+ invalid arguments), with model families recorded for candidate and baseline so correlated errors can be measured.
3. **T5 dataset** of theories with known outcomes, blinded or post-cutoff, with Thin Line Theory deliberately excluded. Only after T5 passes does the pipeline's view of TLT carry evidential weight.
4. **Anchor the audit chain** outside the data folder (for example a periodic signed head in civ-intelligence-layer), closing T4's one uncovered case.
5. **A queryable objection ledger** for $C(t)$, so unresolved objections have a status rather than living only inside run records.
