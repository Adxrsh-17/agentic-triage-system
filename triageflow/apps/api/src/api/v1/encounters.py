"""Encounter and Priority Queue endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.api.deps import (
    get_current_tenant_id,
    get_db,
    require_roles,
)
from apps.api.src.models.user import User
from apps.api.src.schemas.encounter import EncounterResponse, EncounterReviewRequest
from apps.api.src.services.encounter_service import EncounterService

router = APIRouter(prefix="/encounters", tags=["Encounters"])


@router.get("/queue", response_model=list[EncounterResponse])
async def get_priority_queue(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
    limit: int = Query(100, ge=1, le=200),
):
    """Retrieve active clinician priority queue sorted by ESI level (1 highest), then wait time."""
    service = EncounterService(db, tenant_id)
    return await service.list_priority_queue(limit=limit)


@router.get("/recent", response_model=list[EncounterResponse])
async def get_recent_encounters(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
    limit: int = Query(50, ge=1, le=100),
):
    """Retrieve recent encounters for history and audit views."""
    service = EncounterService(db, tenant_id)
    return await service.list_recent(limit=limit)


@router.get("/{encounter_id}", response_model=EncounterResponse)
async def get_encounter(
    encounter_id: str,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Retrieve specific encounter details."""
    service = EncounterService(db, tenant_id)
    return await service.get_encounter(encounter_id)


@router.get("/{encounter_id}/fhir")
async def export_encounter_fhir(
    encounter_id: str,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Export standardized HL7 FHIR R4 Transaction Bundle for this encounter."""
    service = EncounterService(db, tenant_id)
    enc = await service.encounter_repo.get_by_id(encounter_id)
    if not enc:
        from apps.api.src.core.errors import NotFoundException
        raise NotFoundException(f"Encounter '{encounter_id}' not found.")

    import json
    try:
        bundle = json.loads(enc.fhir_bundle_json)
    except Exception:
        bundle = {"resourceType": "Bundle", "id": enc.id, "entry": []}
    return bundle


@router.post("/{encounter_id}/review", response_model=EncounterResponse)
async def review_encounter(
    encounter_id: str,
    req: EncounterReviewRequest,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("DOCTOR", "ADMIN"))],
):
    """Human-in-the-Loop review: Doctor approves, overrides (with mandatory reason), or escalates."""
    service = EncounterService(db, tenant_id)
    return await service.review_encounter(
        encounter_id=encounter_id,
        doctor_id=current_user.id,
        review=req,
    )
