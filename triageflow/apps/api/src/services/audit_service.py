"""Audit Service providing cryptographic ledger verification."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.repositories.audit_repository import AuditRepository


class AuditService:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
        self.repo = AuditRepository(db, tenant_id)

    async def verify_integrity(self) -> dict[str, Any]:
        """Verify the complete SHA-256 hash chain for this tenant."""
        is_intact, total_records, errors = await self.repo.verify_chain()
        return {
            "tenant_id": self.tenant_id,
            "chain_intact": is_intact,
            "total_records_verified": total_records,
            "tamper_detected": not is_intact,
            "anomalies": errors,
        }

    async def get_encounter_audit(self, encounter_id: str) -> list[dict[str, Any]]:
        entries = await self.repo.get_chain_for_encounter(encounter_id)
        return [
            {
                "id": e.id,
                "action": e.action,
                "actor_id": e.actor_id,
                "prev_hash": e.prev_hash,
                "curr_hash": e.curr_hash,
                "payload": e.payload_json,
                "timestamp": e.timestamp.isoformat(),
            }
            for e in entries
        ]
