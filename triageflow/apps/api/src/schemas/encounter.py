"""Encounter Schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class EncounterReviewRequest(BaseModel):
    """Payload for Clinician HITL Review."""
    action: str = Field(..., description="'APPROVE' | 'OVERRIDE' | 'ESCALATE'")
    final_esi: int | None = Field(None, ge=1, le=5, description="Required when action is OVERRIDE or ESCALATE")
    override_reason: str | None = Field(None, description="Mandatory when clinician overrides AI recommendation")
    notes: str | None = None


class EncounterResponse(BaseModel):
    id: str
    tenant_id: str
    patient_id: str
    nurse_id: str | None
    doctor_id: str | None
    chief_complaint: str
    vitals: dict[str, Any]
    symptoms: list[str]
    comorbidities: list[str]
    ai_esi: int
    final_esi: int
    status: str
    override_reason: str | None
    rationale: str
    red_flags: list[str]
    fallback_tier_used: str
    created_at: datetime
    updated_at: datetime
