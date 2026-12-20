"""Audit and Forensics endpoints."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.api.deps import get_current_tenant_id, get_db, require_roles
from apps.api.src.models.user import User
from apps.api.src.services.audit_service import AuditService

router = APIRouter(prefix="/audit", tags=["Audit Ledger"])


@router.get("/verify")
async def verify_audit_ledger(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("DOCTOR", "ADMIN"))],
) -> dict[str, Any]:
    """Cryptographically verify the SHA-256 hash chain for the current facility."""
    service = AuditService(db, tenant_id)
    return await service.verify_integrity()


@router.get("/encounter/{encounter_id}", response_model=list[dict[str, Any]])
async def get_encounter_audit_trail(
    encounter_id: str,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Retrieve full immutable audit history for an individual encounter."""
    service = AuditService(db, tenant_id)
    return await service.get_encounter_audit(encounter_id)
