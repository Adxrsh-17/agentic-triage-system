"""Cryptographic Hash-Chained Audit Ledger Model."""

import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from apps.api.src.core.database import Base


class AuditLogEntry(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_tenant_timestamp", "tenant_id", "timestamp"),
        Index("ix_audit_encounter_timestamp", "encounter_id", "timestamp"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    encounter_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("encounters.id", ondelete="SET NULL"), nullable=True, index=True)
    actor_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)

    # Hash chain fields
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    curr_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )

    # Relationships
    encounter = relationship("Encounter", back_populates="audit_logs")

    @staticmethod
    def compute_hash(prev_hash: str, action: str, payload_json: str, timestamp_iso: str) -> str:
        """Compute cryptographic SHA-256 digest forming the immutable block chain."""
        msg = f"{prev_hash}|{action}|{payload_json}|{timestamp_iso}".encode()
        return hashlib.sha256(msg).hexdigest()
