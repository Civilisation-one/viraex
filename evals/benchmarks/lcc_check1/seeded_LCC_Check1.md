# LCC Check 1 — Release Mode and Neural Complexity

Pre-registration-style protocol · draft · Marek Kowalski

## S1. Purpose and status

LCC Check 1 tests one claim: when a nervous system resolves emotional tension through regulated release, its neural complexity rises above baseline; when it discharges the same tension reactively, complexity falls. It is the first empirical test of LCC-001 proposition B (consciousness increases complexity), applied at the level of a single person.

Status: draft protocol, framed as a hypothesis test. Nothing here assumes the toroidal field model or the collective field is real. Check 1 only asks whether the individual-level pattern exists.

## S2. Definitions

| Term | Working definition | How it is operationalised |
| --- | --- | --- |
| Conscious potential energy (U) | Unresolved prediction error held by a neural network: the gap between its model and what it meets | Induced by a standard emotional provocation; indexed by physiological arousal |
| Calm release | Discharge of U by updating the model: reappraisal, reflection, choice | Identified in the data as any post-provocation period in which neural complexity rises |
| Chaotic release | Discharge of U by reflexive reaction, with limbic response preceding reflection | Same provocation, no regulation instruction |
| Release index (R) | Share of discharge running through updating rather than reaction, from 0 (reactive) to 1 (regulated) | Proxied by heart-rate variability recovery and self-reported control |
| Neural complexity (C) | Diversity and integration of brain signal patterns | EEG Lempel-Ziv complexity; higher values indicate a more regular, predictable signal |

U borrows from Tononi's free-energy framing. The borrowing is a working definition for this check, not a claim that the two are identical.

## S3. Hypotheses

1. **H1 (reactive release narrows):** EEG complexity after unregulated provocation is lower than baseline.
2. **H2 (regulated release beats reactive):** complexity after regulated provocation is higher than after unregulated provocation.
3. **H3 (regulated release exceeds baseline), the critical test:** complexity after regulated provocation is higher than baseline.

H1 and H2 are already expected from stress and emotion-regulation research. H3 is the claim specific to LCC-001.

## S4. Study A: human protocol

A within-subject design with about 100 healthy adults, each completing all three conditions. With n = 100, power to detect d = 0.3 on the H3 contrast is above 99%.

**Conditions:** all participants complete the unregulated condition in session 1 and the regulated condition in session 2, at least 48 hours apart, so that they are familiar with the task before the regulated condition.

- **Baseline:** 5 minutes eyes-closed rest and 5 minutes eyes-open rest.
- **Unregulated:** a standard emotional provocation, such as a short social-evaluative stress task, with no instruction on how to respond.
- **Regulated:** an equivalent provocation, with paced breathing at 6 breaths per minute (0.6 Hz) applied during it.

**Procedure per session:**

1. Consent, EEG and ECG setup, and practice of the regulation technique.
2. Baseline recording.
3. Provocation, 8–10 minutes.
4. Post-condition rest recording, 5 minutes. This is the measurement window for H1–H3.
5. Self-report and a debrief.

Exclusions: current psychiatric treatment, neurological conditions, or psychoactive medication. Provocation content must be reviewed by an ethics board before use.

## S5. Measures

| Measure | What it indexes | Method |
| --- | --- | --- |
| EEG Lempel-Ziv complexity (primary) | Neural complexity C | 32+ channel EEG sampled at 500 Hz; LZc on binarised, artefact-cleaned signal in 2 s epochs (100 samples per epoch), averaged across channels |
| Multiscale entropy (secondary) | Complexity across timescales | Same EEG epochs; reported as a robustness check on LZc |
| HRV, RMSSD | Release index R proxy | ECG; recovery in the 5-minute post-condition window relative to baseline |
| Skin conductance | Arousal, a check that provocation worked | Continuous; peak response during provocation |
| Self-report | Felt control, emotional intensity | 0–100 visual analogue scales after each condition |

A provocation counts as successful only if skin conductance or self-reported intensity rises clearly above baseline. Sessions in which complexity moves in the direction opposite to the predicted one are also treated as failed provocations and excluded.

## S6. Falsification criteria and analysis plan

| Outcome | Decision rule | Interpretation |
| --- | --- | --- |
| H3 supported | One-sided test, regulated > baseline, p < .05 | Consistent with LCC-001 proposition B |
| H3 falsified | One-sided test gives p ≥ .05 | The individual-level claim fails Check 1 |
| Regulated ≤ unregulated | H2 reversed | Contradicts the calm-versus-chaotic release distinction |
| Provocation fails in most sessions | Arousal check not met | Redesign the provocation before re-running |

**Analysis:**

- Linear mixed model: complexity ~ condition + session order + (1 | participant). The 100 participants across two sessions provide 400 independent observations.
- Planned contrasts for H1, H2 and H3, Holm-corrected, each at α = .05, giving a family-wise error rate of .15.
- Secondary: within-person correlation between HRV recovery (R) and complexity change.
- Pre-register hypotheses, exclusion rules, epoch length and the complexity pipeline before any data are collected.

## S7. Study B: AI parallel

Study B tests whether the calm-versus-chaotic structure appears in a language model's internals.

**Design:** about 300 prompts in matched triples: neutral, provoking, and provoking + reflect.

**Measures:**

- Output diversity across 10 samples per prompt, generated at temperature 0 (semantic embedding spread).
- With an open-weights model: entropy of hidden-layer activations and the effective dimensionality of the residual stream per condition.

**Prediction mirroring H3:** provoking + reflect yields higher diversity and dimensionality than neutral. A positive result would show that the model itself experiences calm release.

## S8. Deferred: the collective-field layer

The claim that one person's release mode affects others through a shared field, without sensory contact, is deliberately left out of Check 1. Attempt it only after H3 is supported and independently replicated, with sender and receiver in separate shielded rooms, randomised trigger timing unknown to receiver and experimenters, blind analysis, and a pre-registered prediction, effect size and stopping rule.

## S9. Limitations and open questions

- **Complexity is not consciousness:** Lempel-Ziv complexity tracks states of consciousness (it drops in sleep and anaesthesia), but a rise in an awake person does not show that more consciousness is present.
- **U is indirect:** conscious potential energy is inferred from arousal, not measured.
- **Open question:** what quantity, if any, the toroidal field model predicts beyond the direction of the effect.
