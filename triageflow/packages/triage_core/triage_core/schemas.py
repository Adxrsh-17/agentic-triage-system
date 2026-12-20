"""Pydantic Schemas for TriageCore Clinical Engine.

Standardized clinical data structures for intake extraction, risk assessment,
consensus reconciliation, event streaming, and HL7 FHIR handoffs.
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class RiskLevel(StrEnum):
    """Standardized three-tier categorical clinical triage urgency."""
    ROUTINE = "routine"      # Clinic visit / primary care within days (ESI 4-5)
    URGENT = "urgent"        # Urgent care / ED evaluation within hours (ESI 3)
    EMERGENCY = "emergency"  # Immediate emergency department resuscitation (ESI 1-2)


def severity_order(level: RiskLevel) -> int:
    """Ordinal rank for risk levels to enforce safety floors (higher = more acute)."""
    mapping = {
        RiskLevel.ROUTINE: 1,
        RiskLevel.URGENT: 2,
        RiskLevel.EMERGENCY: 3,
    }
    return mapping.get(level, 1)


def max_severity(level_a: RiskLevel, level_b: RiskLevel) -> RiskLevel:
    """Return the higher acuity level between two evaluations (conservative safety invariant)."""
    return level_a if severity_order(level_a) >= severity_order(level_b) else level_b


def esi_to_risk_level(esi_level: int) -> RiskLevel:
    """Map Emergency Severity Index (1-5) to 3-tier RiskLevel."""
    if esi_level in (1, 2):
        return RiskLevel.EMERGENCY
    elif esi_level == 3:
        return RiskLevel.URGENT
    return RiskLevel.ROUTINE


def risk_level_to_default_esi(level: RiskLevel) -> int:
    """Map 3-tier RiskLevel to a conservative default ESI level."""
    if level == RiskLevel.EMERGENCY:
        return 2
    elif level == RiskLevel.URGENT:
        return 3
    return 5


class IntakeResult(BaseModel):
    """Structured extraction of symptoms, profile, and temporal attributes."""
    symptoms: list[str] = Field(default_factory=list, description="Primary clinical symptoms identified")
    duration: str | None = Field(None, description="Reported duration of symptoms")
    duration_days: float = Field(0.0, description="Normalized duration in days")
    severity_hint: str | None = Field(None, description="Extracted severity descriptor (mild, moderate, severe)")
    age: int | None = Field(None, ge=0, le=125, description="Patient age in years")
    sex: str | None = Field("unknown", description="Biological sex")
    conditions: list[str] = Field(default_factory=list, description="Known chronic medical comorbidities")
    medications: list[str] = Field(default_factory=list, description="Current home medications")
    pertinent_negatives: list[str] = Field(default_factory=list, description="Symptoms explicitly denied by patient")
    missing_info: list[str] = Field(default_factory=list, description="Critical information missing for complete assessment")
    source: str = Field("regex", description="Intake extraction source: 'llm' | 'infermedica' | 'regex'")


class RiskResult(BaseModel):
    """Standardized output of the clinical risk and consensus engine."""
    level: RiskLevel = Field(..., description="Categorical clinical urgency level")
    esi_level: int = Field(5, ge=1, le=5, description="Associated Emergency Severity Index level (1-5)")
    score: float = Field(0.0, ge=0.0, le=1.0, description="Continuous risk probability score [0.0, 1.0]")
    red_flags: list[str] = Field(default_factory=list, description="Red flag clinical keywords detected")
    vital_triggers: list[str] = Field(default_factory=list, description="Vital signs exceeding danger-zone safety bounds")
    rationale: str = Field(..., description="Explainable clinical justification for acuity level")
    source: str = Field("rules", description="Scoring source: 'infermedica' | 'llm' | 'rules' | 'fast_path'")
    disagreement: bool = Field(False, description="Flag indicating whether LLM and rule floor disagreed")
    rule_level: RiskLevel | None = Field(None, description="Underlying deterministic rule assessment")
    llm_level: RiskLevel | None = Field(None, description="Underlying LLM assessment if available")
    hitl_required: bool = Field(False, description="Whether Human-in-the-Loop clinician review is mandated")


class Vitals(BaseModel):
    """Standardized physiological vital signs."""
    heart_rate: int | None = Field(default=None, ge=0, le=300, description="BPM")
    systolic_bp: int | None = Field(default=None, ge=0, le=300, description="mmHg")
    diastolic_bp: int | None = Field(default=None, ge=0, le=200, description="mmHg")
    oxygen_saturation: int | None = Field(default=None, ge=0, le=100, description="SpO2 percentage")
    respiratory_rate: int | None = Field(default=None, ge=0, le=80, description="Breaths per minute")
    temperature_c: float | None = Field(default=None, ge=25.0, le=45.0, description="Degrees Celsius")


class TriageRequest(BaseModel):
    """Clinical payload for executing a triage decision-support assessment."""
    patient_id: str = Field(..., description="Anonymized patient UUID or internal identifier")
    age: int | None = Field(default=None, ge=0, le=125)
    sex: str | None = Field(default="unknown")
    chief_complaint: str = Field(..., min_length=2, description="Narrative chief complaint description")
    vitals: Vitals = Field(default_factory=Vitals)
    comorbidities: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    nurse_notes: str | None = None
    language: str = Field("en", description="Intake narrative language code ('en' or 'ta')")


class NodeProgressEvent(BaseModel):
    """Real-time event emitted during node-by-node pipeline execution."""
    step: str = Field(..., description="Pipeline node name (e.g., 'intake', 'risk', 'consensus')")
    status: str = Field("completed", description="'started' | 'running' | 'completed' | 'failed' | 'bypassed'")
    latency_ms: float = Field(0.0, description="Duration of this step in milliseconds")
    details: dict[str, Any] = Field(default_factory=dict, description="Diagnostic payload or step summary")
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())


class TriageResponse(BaseModel):
    """Complete output of the triage evaluation pipeline."""
    patient_id: str
    esi_level: int = Field(..., ge=1, le=5)
    risk_level: RiskLevel
    intake: IntakeResult
    risk: RiskResult
    red_flags: list[str] = Field(default_factory=list)
    vital_triggers: list[str] = Field(default_factory=list)
    sbar_note: str = Field(..., description="Standardized clinical handoff documentation")
    fhir_bundle: dict[str, Any] = Field(default_factory=dict, description="HL7 FHIR R4 JSON Transaction Bundle")
    fallback_tier_used: str = Field("rules", description="'infermedica' | 'llm' | 'rules' | 'fast_path'")
    hitl_required: bool = False
    disclaimer: str = Field(
        "CLINICAL DECISION SUPPORT ONLY. Not a medical diagnosis. Clinician must verify all recommendations.",
        description="Mandatory medical legal disclaimer"
    )
    execution_time_ms: float = 0.0
    progress_trace: list[NodeProgressEvent] = Field(default_factory=list)
