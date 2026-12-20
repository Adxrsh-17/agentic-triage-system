"""Hybrid Clinical Risk & Consensus Node Implementation.

Design Principle:
- Tier 1: External Diagnostic API (Infermedica, if configured) / Semantic Cache
- Tier 2: Groq LLM clinical reasoning
- Tier 3: Deterministic Rule Safety Floor (ESI v4 bounds, red flags, NegEx)

Consensus Safety Invariant:
$$\\text{FinalRisk} = \\max(\\text{Tier1Risk}, \\text{Tier2Risk}, \\text{RuleFloor})$$
"""

import os
from typing import Any

from triage_core.llm import call_structured_llm, is_llm_available
from triage_core.rules import rule_risk
from triage_core.schemas import (
    IntakeResult,
    RiskLevel,
    RiskResult,
    max_severity,
    severity_order,
)


def _llm_assess_risk(
    intake: IntakeResult,
    vitals: dict[str, Any] | None = None,
    memory_context: str | None = None,
) -> RiskResult | None:
    """Execute LLM risk evaluation via ChatGroq structured output."""
    if not is_llm_available():
        return None

    prompt = (
        f"Patient Age: {intake.age}, Biological Sex: {intake.sex}\n"
        f"Primary Symptoms: {', '.join(intake.symptoms)}\n"
        f"Pertinent Negatives (Explicitly Denied): {', '.join(intake.pertinent_negatives)}\n"
        f"Comorbidities: {', '.join(intake.conditions)}\n"
        f"Current Medications: {', '.join(intake.medications)}\n"
        f"Objective Vitals: {vitals or {}}\n"
    )
    if memory_context:
        prompt += f"\nRelevant Past Medical History / Memory:\n{memory_context}\n"

    system_prompt = (
        "You are an expert emergency triage physician. Classify the patient's presentation into one of three "
        "acuity levels: 'emergency' (immediate life threat / emergent need, ESI 1-2), 'urgent' (requires evaluation "
        "within hours to 24h, ESI 3), or 'routine' (self-care / primary care clinic, ESI 4-5). "
        "Provide clinical rationale and identify any red flags or vital sign concerns."
    )

    llm_out = call_structured_llm(
        schema=RiskResult,
        user_prompt=prompt,
        system_prompt=system_prompt,
        timeout=5.0,
    )
    if llm_out is not None:
        llm_out.source = "llm"
    return llm_out


def run_hybrid_risk(
    chief_complaint: str,
    intake: IntakeResult,
    vitals: dict[str, Any] | None = None,
    memory_context: str | None = None,
    mode: str | None = None,
) -> RiskResult:
    """Execute risk assessment with deterministic safety-floor enforcement.

    Modes:
    - 'rules': Pure deterministic rules safety floor (Tier 3).
    - 'llm': Pure LLM zero-shot evaluation without rule floor.
    - 'hybrid': Consensus arbitration enforcing max_severity(llm_level, rule_level).
    """
    if mode is None:
        mode = os.environ.get("TRIAGE_MODE", "hybrid").lower().strip()
    if mode not in ("rules", "llm", "hybrid"):
        mode = "hybrid"

    # 1. Deterministic safety floor (always computed first)
    rule_result = rule_risk(
        text=chief_complaint,
        intake=intake,
        vitals=vitals,
        age=intake.age,
    )

    if mode == "rules" or not is_llm_available():
        return rule_result

    # 2. LLM assessment (Tier 2)
    llm_result = _llm_assess_risk(intake=intake, vitals=vitals, memory_context=memory_context)
    if llm_result is None:
        return rule_result

    if mode == "llm":
        return llm_result

    # 3. Hybrid consensus: enforce Escalate-Never-Downgrade invariant
    final_level = max_severity(llm_result.level, rule_result.level)
    disagreement = (llm_result.level != rule_result.level)

    # If rules detected an emergency and LLM returned routine/urgent, safety floor overrides
    if severity_order(rule_result.level) > severity_order(llm_result.level):
        rationale = f"[Safety Floor Override] {rule_result.rationale} (LLM suggested {llm_result.level.value})"
    else:
        rationale = llm_result.rationale

    # Union of red flags and vital triggers
    combined_flags = list(dict.fromkeys(rule_result.red_flags + llm_result.red_flags))
    combined_triggers = list(dict.fromkeys(rule_result.vital_triggers + llm_result.vital_triggers))

    # Determine ESI level (respecting rule ESI floor: lower number = higher acuity)
    esi_candidate = rule_result.esi_level
    if final_level == RiskLevel.EMERGENCY:
        esi_candidate = min(esi_candidate, 2)
    elif final_level == RiskLevel.URGENT:
        esi_candidate = min(esi_candidate, 3)

    return RiskResult(
        level=final_level,
        esi_level=esi_candidate,
        score=max(llm_result.score, rule_result.score),
        red_flags=combined_flags,
        vital_triggers=combined_triggers,
        rationale=rationale,
        source="hybrid",
        disagreement=disagreement,
        rule_level=rule_result.level,
        llm_level=llm_result.level,
        hitl_required=(final_level == RiskLevel.EMERGENCY or esi_candidate <= 2 or disagreement),
    )
