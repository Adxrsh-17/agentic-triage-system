"""Patient Schemas."""

from datetime import datetime

from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    name: str = Field(..., min_length=1, description="Patient Full Legal Name")
    identifier: str = Field(..., min_length=1, description="Hospital MRN or National ID")
    age: int | None = Field(None, ge=0, le=125)
    sex: str = Field("unknown", description="'male' | 'female' | 'other' | 'unknown'")
    phone: str = Field(default="", description="Emergency contact phone number")


class PatientResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    identifier: str
    age: int | None
    sex: str
    phone: str
    created_at: datetime
