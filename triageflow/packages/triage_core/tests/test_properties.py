"""Property-Based Tests for TriageFlow Clinical Safety Invariants.

Enforces:
1. Invariant: Escalate-Never-Downgrade — adding any red-flag symptom or worsening
   any vital sign NEVER raises the ESI level (lower acuity).
2. Invariant: Hybrid consensus acuity is always >= deterministic rule safety floor.
3. Invariant: Resuscitation conditions are monotonically guaranteed ESI 1.
"""

from hypothesis import given, settings
from hypothesis import strategies as st
from triage_core.nodes.intake import run_intake
from triage_core.nodes.risk import run_hybrid_risk
from triage_core.rules import (
    RED_FLAG_PATTERNS,
    RESUSCITATION_PATTERNS,
    check_vital_danger_zones,
    rule_risk,
)
from triage_core.schemas import (
    RiskLevel,
    RiskResult,
    max_severity,
    severity_order,
)


@given(
    age=st.integers(min_value=1, max_value=95),
    base_text=st.sampled_from([
        "mild headache for two days",
        "sprained right wrist while playing tennis",
        "minor knee scrape and superficial bruise",
        "low back stiffness after lifting boxes",
        "mild sore throat and runny nose",
        "itchy rash on forearm for a week",
    ]),
    red_flag=st.sampled_from(list(RED_FLAG_PATTERNS)[:25]),
)
@settings(max_examples=50, deadline=None)
def test_property_adding_red_flag_never_downgrades_acuity(age: int, base_text: str, red_flag: str):
    """Invariant: Appending a red flag to any clinical presentation never raises ESI number (lowers acuity)."""
    # 1. Baseline assessment
    base_intake = run_intake(chief_complaint=base_text, age=age)
    base_risk = rule_risk(text=base_text, intake=base_intake, vitals={}, age=age)

    # 2. Augmented presentation with red flag
    augmented_text = f"{base_text}. Patient also reports sudden {red_flag}."
    aug_intake = run_intake(chief_complaint=augmented_text, age=age)
    aug_risk = rule_risk(text=augmented_text, intake=aug_intake, vitals={}, age=age)

    # Acuity comparison: lower ESI = higher urgency (1 is most acute, 5 is least)
    assert aug_risk.esi_level <= base_risk.esi_level, (
        f"Acuity downgraded! Base ESI {base_risk.esi_level} became {aug_risk.esi_level} "
        f"after adding red flag '{red_flag}'."
    )
    assert severity_order(aug_risk.level) >= severity_order(base_risk.level), (
        f"Categorical severity decreased after adding red flag '{red_flag}'!"
    )


@given(
    age=st.integers(min_value=18, max_value=80),
    normal_spo2=st.integers(min_value=96, max_value=100),
    hypoxic_spo2=st.integers(min_value=70, max_value=89),
)
@settings(max_examples=40, deadline=None)
def test_property_worsening_hypoxia_never_downgrades_acuity(age: int, normal_spo2: int, hypoxic_spo2: int):
    """Invariant: Worsening oxygen saturation never raises the ESI number."""
    complaint = "moderate cough and fatigue"
    intake = run_intake(chief_complaint=complaint, age=age)

    normal_vitals = {"spo2": normal_spo2, "heart_rate": 78, "systolic_bp": 120}
    hypoxic_vitals = {"spo2": hypoxic_spo2, "heart_rate": 78, "systolic_bp": 120}

    normal_risk = rule_risk(text=complaint, intake=intake, vitals=normal_vitals, age=age)
    hypoxic_risk = rule_risk(text=complaint, intake=intake, vitals=hypoxic_vitals, age=age)

    assert hypoxic_risk.esi_level <= normal_risk.esi_level, (
        f"Acuity downgraded with hypoxia! Normal SpO2 ({normal_spo2}%) ESI={normal_risk.esi_level}, "
        f"Hypoxic SpO2 ({hypoxic_spo2}%) ESI={hypoxic_risk.esi_level}"
    )
    assert hypoxic_risk.esi_level <= 2, f"SpO2 {hypoxic_spo2}% must trigger at least ESI 2 emergency!"


@given(
    age=st.integers(min_value=18, max_value=75),
    normal_sbp=st.integers(min_value=110, max_value=130),
    hypotensive_sbp=st.integers(min_value=50, max_value=85),
)
@settings(max_examples=40, deadline=None)
def test_property_hypotensive_shock_never_downgrades_acuity(age: int, normal_sbp: int, hypotensive_sbp: int):
    """Invariant: Severe hypotensive collapse never raises ESI number."""
    complaint = "dizziness and mild nausea"
    intake = run_intake(chief_complaint=complaint, age=age)

    normal_vitals = {"systolic_bp": normal_sbp, "heart_rate": 75}
    shock_vitals = {"systolic_bp": hypotensive_sbp, "heart_rate": 75}

    normal_risk = rule_risk(text=complaint, intake=intake, vitals=normal_vitals, age=age)
    shock_risk = rule_risk(text=complaint, intake=intake, vitals=shock_vitals, age=age)

    assert shock_risk.esi_level <= normal_risk.esi_level
    assert shock_risk.esi_level <= 2, f"SBP {hypotensive_sbp} mmHg must trigger emergency ESI <= 2!"


@given(
    rule_level=st.sampled_from([RiskLevel.ROUTINE, RiskLevel.URGENT, RiskLevel.EMERGENCY]),
    llm_level=st.sampled_from([RiskLevel.ROUTINE, RiskLevel.URGENT, RiskLevel.EMERGENCY]),
)
def test_property_consensus_max_severity(rule_level: RiskLevel, llm_level: RiskLevel):
    """Invariant: The consensus acuity level is strictly >= the rule safety floor."""
    consensus = max_severity(llm_level, rule_level)
    assert severity_order(consensus) >= severity_order(rule_level), (
        f"Consensus {consensus} violated rule floor {rule_level}!"
    )
    assert severity_order(consensus) >= severity_order(llm_level), (
        f"Consensus {consensus} was lower than LLM recommendation {llm_level}!"
    )


@given(
    resuscitation_kw=st.sampled_from(list(RESUSCITATION_PATTERNS)),
    age=st.integers(min_value=0, max_value=100),
)
def test_property_resuscitation_always_esi_1(resuscitation_kw: str, age: int):
    """Invariant: Any patient with an active resuscitation keyword is guaranteed ESI 1."""
    complaint = f"Patient found {resuscitation_kw} by family members."
    intake = run_intake(chief_complaint=complaint, age=age)
    risk = rule_risk(text=complaint, intake=intake, vitals={}, age=age)
    assert risk.esi_level == 1, f"Resuscitation keyword '{resuscitation_kw}' failed to yield ESI 1! Got {risk.esi_level}"
    assert risk.level == RiskLevel.EMERGENCY
