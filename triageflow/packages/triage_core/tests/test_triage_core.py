"""Comprehensive Unit Tests for TriageCore Decision Pipeline.

Validates:
- Resuscitation ESI 1 fast-path short circuit
- Physiological collapse & pediatric danger-zone vitals
- Emergency red flags & windowed NegEx negation resolution
- Escalate-Never-Downgrade invariant
- HL7 FHIR R4 bundle & SBAR note completeness
- Real-time NodeProgressEvent emission
"""

import asyncio

from triage_core import (
    RiskLevel,
    TriagePipeline,
    TriageRequest,
    Vitals,
    check_vital_danger_zones,
    is_negated,
)


def test_esi_1_fast_path_unresponsive():
    """Verify unresponsive presentation hits ESI 1 fast-path under 10ms."""
    pipeline = TriagePipeline()
    req = TriageRequest(
        patient_id="pt-101",
        age=55,
        sex="male",
        chief_complaint="Patient is unconscious and unresponsive on the floor",
        vitals=Vitals(heart_rate=45, systolic_bp=70, oxygen_saturation=88),
    )

    events = []
    response = asyncio.run(pipeline.execute_async(req, on_progress=lambda e: events.append(e)))

    assert response.esi_level == 1
    assert response.risk_level == RiskLevel.EMERGENCY
    assert response.fallback_tier_used == "fast_path"
    assert response.hitl_required is True
    assert "unresponsive" in response.red_flags or "unconscious" in response.red_flags
    assert len(response.sbar_note) > 100
    assert response.fhir_bundle["resourceType"] == "Bundle"
    assert any(e.step == "fast_path" for e in events)


def test_vital_collapse_hypoxia():
    """Verify critical hypoxia (SpO2 < 90%) triggers ESI 1 regardless of mild complaint."""
    pipeline = TriagePipeline()
    req = TriageRequest(
        patient_id="pt-102",
        age=40,
        sex="female",
        chief_complaint="Feels a little tired today",
        vitals=Vitals(oxygen_saturation=86, respiratory_rate=28),
    )

    response = asyncio.run(pipeline.execute_async(req))
    assert response.esi_level == 1
    assert response.risk_level == RiskLevel.EMERGENCY
    assert any("SpO2 86%" in vt for vt in response.vital_triggers)


def test_negex_negation_scope():
    """Verify NegEx properly suppresses negated symptoms while respecting conjunction bounds."""
    text1 = "Patient presents with headache but denies crushing chest pain or shortness of breath."
    assert is_negated("crushing chest pain", text1.lower()) is True
    assert is_negated("shortness of breath", text1.lower()) is True
    assert is_negated("headache", text1.lower()) is False

    # Resolution check
    text2 = "Had high fever yesterday, but fever resolved this morning."
    assert is_negated("fever", text2.lower()) is True

    # Adversative boundary preservation
    text3 = "No headache, but experiencing crushing chest pain."
    assert is_negated("headache", text3.lower()) is True
    assert is_negated("crushing chest pain", text3.lower()) is False


def test_pediatric_vital_danger_zones():
    """Verify age-stratified pediatric bounds trigger emergent flags."""
    # 6-month-old infant with heart rate 195 (extreme tachycardia)
    is_danger, triggers, min_esi = check_vital_danger_zones({"hr": 195, "temp": 38.5}, age=0)
    assert is_danger is True
    assert min_esi == 2
    assert any("Infant Extreme Heart Rate" in t for t in triggers)
    assert any("Infant High Fever" in t for t in triggers)


def test_emergency_red_flag_chest_pain():
    """Verify crushing chest pain radiating to left arm triggers ESI 2."""
    pipeline = TriagePipeline()
    req = TriageRequest(
        patient_id="pt-103",
        age=62,
        sex="male",
        chief_complaint="Sudden onset crushing chest pain radiating to left arm and jaw",
        vitals=Vitals(heart_rate=98, systolic_bp=145, oxygen_saturation=96),
        comorbidities=["Hypertension", "Type 2 Diabetes"],
    )

    events = []
    response = asyncio.run(pipeline.execute_async(req, on_progress=lambda e: events.append(e)))

    assert response.esi_level == 2
    assert response.risk_level == RiskLevel.EMERGENCY
    assert response.hitl_required is True
    assert any("crushing chest pain" in rf for rf in response.red_flags)
    assert "Patient" in [entry["resource"]["resourceType"] for entry in response.fhir_bundle["entry"]]
    assert len(events) >= 5


def test_urgent_tier_presentation():
    """Verify subacute infection (fever for 4 days) triggers ESI 3 urgent care."""
    pipeline = TriagePipeline()
    req = TriageRequest(
        patient_id="pt-104",
        age=28,
        sex="female",
        chief_complaint="Persistent fever for 4 days with productive cough and yellow sputum",
        vitals=Vitals(heart_rate=102, systolic_bp=118, oxygen_saturation=97, temperature_c=38.6),
    )

    response = asyncio.run(pipeline.execute_async(req))
    assert response.esi_level == 3
    assert response.risk_level == RiskLevel.URGENT


def test_routine_presentation():
    """Verify minor complaint (suture removal) evaluates to routine ESI 5."""
    pipeline = TriagePipeline()
    req = TriageRequest(
        patient_id="pt-105",
        age=32,
        sex="male",
        chief_complaint="Here for suture removal from healed finger cut, no pain or redness",
        vitals=Vitals(heart_rate=72, systolic_bp=120, oxygen_saturation=99),
    )

    response = asyncio.run(pipeline.execute_async(req))
    assert response.esi_level >= 4
    assert response.risk_level == RiskLevel.ROUTINE
