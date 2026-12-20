"""Triage API request and response schemas."""

from pydantic import BaseModel, Field
from triage_core.schemas import Vitals


class TriageEnqueueRequest(BaseModel):
    """Payload to enqueue an asynchronous triage job."""
    patient_id: str
    chief_complaint: str = Field(..., min_length=2)
    vitals: Vitals | None = Field(default_factory=Vitals)
    comorbidities: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    nurse_notes: str | None = None
    language: str = Field("en", description="'en' or 'ta'")
    idempotency_key: str | None = None


class TriageJobResponse(BaseModel):
    job_id: str
    status: str = "enqueued"
    stream_url: str
    message: str = "Triage job enqueued. Connect to stream_url for live node execution events."
