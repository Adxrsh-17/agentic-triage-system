# ADR 0002: "Escalate-Never-Downgrade" Consensus and Deterministic Safety Floor

## Status
Accepted

## Context
Large Language Models (LLMs) and external diagnostic APIs can experience hallucinations, catastrophic forgetting, or network latency spikes. In an emergency department, misclassifying an acute myocardial infarction or stroke as routine non-urgent care poses catastrophic patient safety risks. 

Traditional consensus mechanisms that rely on arithmetic averaging or majority voting can fail when an external service or statistical model improperly lowers an acuity score.

## Decision
We enforce an absolute **"Escalate-Never-Downgrade"** consensus invariant across all triage classification outputs:

$$\text{FinalRisk} = \max(\text{ExternalAPIRisk}, \text{LLMRisk}, \text{DeterministicRuleFloor})$$

With an ordinal safety hierarchy:
$$\text{EMERGENCY (3)} > \text{URGENT (2)} > \text{ROUTINE (1)}$$

## Rationale
1. **Deterministic Rule Floor Primacy**: The deterministic rule engine evaluates ESI v4 pediatric and adult physiological vital sign boundaries (e.g., $SpO_2 < 90\%$, Systolic BP $< 90$, Heart Rate $> 130$) and high-lethality clinical red-flag patterns with windowed NegEx negation handling. If the rule engine flags an EMERGENCY, no probabilistic model or external API is allowed to downgrade the patient.
2. **Safe LLM Augmentation**: The LLM is permitted to detect nuanced clinical context and *escalate* acuity (e.g., recognizing subtle systemic shock or atypical presentations that rules missed), but it can never overrule a hard physiological danger zone.
3. **Disagreement Auditing**: Whenever the probabilistic model suggests a lower acuity than the rule floor, a `disagreement=True` flag is raised, automatically mandating Human-in-the-Loop (HITL) physician review and logging the discrepancy for offline model evaluation.

## Consequences
- Guarantees 100% emergency recall against rule-defined physiological red flags.
- Biases errors toward conservative over-triage rather than dangerous under-triage, aligning with standard clinical emergency medicine protocols.
