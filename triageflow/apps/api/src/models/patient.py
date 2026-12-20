"""Patient Model with AES-128-CBC + HMAC-SHA256 Fernet Encrypted PII at Rest."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from apps.api.src.core.database import Base


class Patient(Base):
    __tablename__ = "patients"
    __table_args__ = (
        Index("ix_patients_tenant_created", "tenant_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)

    # AES-128-CBC + HMAC-SHA256 Encrypted PII fields (Fernet)
    encrypted_name: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_identifier: Mapped[str] = mapped_column(Text, nullable=False)  # MRN / SSN
    encrypted_phone: Mapped[str] = mapped_column(Text, default="", nullable=False)

    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sex: Mapped[str] = mapped_column(String(20), default="unknown", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

    # Relationships
    tenant = relationship("Tenant", back_populates="patients")
    encounters = relationship("Encounter", back_populates="patient", cascade="all, delete-orphan")
