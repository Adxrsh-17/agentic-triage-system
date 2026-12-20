"""Clinical Encounter Model representing intake, triage scoring, and HITL disposition."""

import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from apps.api.src.core.database import Base


class EncounterStatus(StrEnum):
    TRIAGED = "TRIAGED"
    REVIEW_PENDING = "REVIEW_PENDING"
    APPROVED = "APPROVED"
    OVERRIDDEN = "OVERRIDDEN"


class Encounter(Base):
    __tablename__ = "encounters"
    __table_args__ = (
        Index("ix_encounters_tenant_esi_created", "tenant_id", "final_esi", "created_at"),
        Index("ix_encounters_tenant_status", "tenant_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    nurse_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    doctor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    chief_complaint: Mapped[str] = mapped_column(Text, nullable=False)
    vitals_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    symptoms_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    comorbidities_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    # AI Acuity vs Final Acuity
    ai_esi: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    final_esi: Mapped[int] = mapped_column(Integer, default=5, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(50), default=EncounterStatus.REVIEW_PENDING.value, nullable=False, index=True)
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    red_flags_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    fhir_bundle_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    fallback_tier_used: Mapped[str] = mapped_column(String(50), default="rules", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="encounters")
    patient = relationship("Patient", back_populates="encounters")
    audit_logs = relationship("AuditLogEntry", back_populates="encounter", cascade="all, delete-orphan")
