"""Audit repository with SHA-256 hash chaining and tamper-evident verification."""

import asyncio
import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.models.audit import AuditLogEntry

# Per-tenant synchronization locks ensuring linearized hash-chain appends under concurrency
_tenant_audit_locks: dict[str, asyncio.Lock] = {}
_audit_lock_guard = asyncio.Lock()


async def _get_tenant_audit_lock(tenant_id: str) -> asyncio.Lock:
    async with _audit_lock_guard:
        if tenant_id not in _tenant_audit_locks:
            _tenant_audit_locks[tenant_id] = asyncio.Lock()
        return _tenant_audit_locks[tenant_id]


class AuditRepository:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id

    async def get_latest_entry(self) -> AuditLogEntry | None:
        """Fetch the most recent audit log entry for this tenant."""
        stmt = (
            select(AuditLogEntry)
            .where(AuditLogEntry.tenant_id == self.tenant_id)
            .order_by(AuditLogEntry.timestamp.desc())
            .limit(1)
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def append(
        self,
        action: str,
        payload: dict[str, Any],
        encounter_id: str | None = None,
        actor_id: str | None = None,
    ) -> AuditLogEntry:
        """Append an immutable, hash-chained record to the audit ledger with per-tenant serialization."""
        lock = await _get_tenant_audit_lock(self.tenant_id)
        async with lock:
            latest = await self.get_latest_entry()
            prev_hash = latest.curr_hash if latest else f"GENESIS-{self.tenant_id}"

            now = datetime.now(UTC)
            payload_str = json.dumps(payload, sort_keys=True)
            # Normalized ISO string without microsecond variations across DB engines
            norm_ts = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            curr_hash = AuditLogEntry.compute_hash(
                prev_hash=prev_hash,
                action=action,
                payload_json=payload_str,
                timestamp_iso=norm_ts,
            )

            entry = AuditLogEntry(
                tenant_id=self.tenant_id,
                encounter_id=encounter_id,
                actor_id=actor_id,
                action=action,
                prev_hash=prev_hash,
                curr_hash=curr_hash,
                payload_json=payload_str,
                timestamp=now,
            )
            self.db.add(entry)
            await self.db.commit()
            await self.db.refresh(entry)
            return entry

    async def get_chain_for_encounter(self, encounter_id: str) -> list[AuditLogEntry]:
        stmt = (
            select(AuditLogEntry)
            .where(
                AuditLogEntry.tenant_id == self.tenant_id,
                AuditLogEntry.encounter_id == encounter_id,
            )
            .order_by(AuditLogEntry.timestamp.asc())
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def verify_chain(self) -> tuple[bool, int, list[str]]:
        """Verify cryptographic integrity of the tenant's audit ledger.

        Returns:
            (is_valid, verified_count, error_alerts)
        """
        stmt = (
            select(AuditLogEntry)
            .where(AuditLogEntry.tenant_id == self.tenant_id)
            .order_by(AuditLogEntry.timestamp.asc())
        )
        res = await self.db.execute(stmt)
        entries = list(res.scalars().all())

        if not entries:
            return True, 0, []

        errors = []
        expected_prev_hash = f"GENESIS-{self.tenant_id}"

        for idx, entry in enumerate(entries):
            # Check link to previous hash
            if entry.prev_hash != expected_prev_hash:
                errors.append(
                    f"Broken link at entry {entry.id} (index {idx}): expected prev_hash {expected_prev_hash}, got {entry.prev_hash}"
                )

            # Recompute row digest using same normalized timestamp format
            norm_ts = (
                entry.timestamp.strftime("%Y-%m-%dT%H:%M:%SZ")
                if hasattr(entry.timestamp, "strftime")
                else str(entry.timestamp)[:19] + "Z"
            )
            recomputed = AuditLogEntry.compute_hash(
                prev_hash=entry.prev_hash,
                action=entry.action,
                payload_json=entry.payload_json,
                timestamp_iso=norm_ts,
            )
            if recomputed != entry.curr_hash:
                errors.append(
                    f"Corrupted digest at entry {entry.id} (index {idx}): recomputed {recomputed} != recorded {entry.curr_hash}"
                )

            expected_prev_hash = entry.curr_hash

        return len(errors) == 0, len(entries), errors
