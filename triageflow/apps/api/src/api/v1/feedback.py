"""Clinician Override Feedback Loop and Model Evaluation Data Export."""

import csv
import io
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.api.deps import get_current_tenant_id, get_db, require_roles
from apps.api.src.models.encounter import Encounter, EncounterStatus
from apps.api.src.models.user import User

router = APIRouter(prefix="/feedback", tags=["Feedback Loop & Model Analytics"])


@router.get("/overrides", response_model=list[dict[str, Any]])
async def list_clinician_overrides(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("DOCTOR", "ADMIN"))],
    limit: int = Query(100, ge=1, le=500),
):
    """Retrieve all encounters where clinician overrode AI acuity recommendation."""
    stmt = (
        select(Encounter)
        .where(
            Encounter.tenant_id == tenant_id,
            Encounter.status == EncounterStatus.OVERRIDDEN.value,
        )
        .order_by(Encounter.updated_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    encounters = list(res.scalars().all())

    overrides = []
    for e in encounters:
        overrides.append({
            "encounter_id": e.id,
            "patient_id": e.patient_id,
            "chief_complaint": e.chief_complaint,
            "ai_esi": e.ai_esi,
            "clinician_esi": e.final_esi,
            "esi_delta": e.final_esi - e.ai_esi,
            "override_reason": e.override_reason or "Unspecified clinical rationale",
            "fallback_tier": e.fallback_tier_used,
            "timestamp": e.updated_at.isoformat(),
        })
    return overrides


@router.get("/export.csv")
async def export_overrides_csv(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("DOCTOR", "ADMIN"))],
):
    """Download CSV dataset of clinician overrides for offline evaluation and safety benchmarking."""
    stmt = (
        select(Encounter)
        .where(
            Encounter.tenant_id == tenant_id,
            Encounter.status == EncounterStatus.OVERRIDDEN.value,
        )
        .order_by(Encounter.updated_at.desc())
    )
    res = await db.execute(stmt)
    encounters = list(res.scalars().all())

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "encounter_id",
        "chief_complaint",
        "ai_esi",
        "clinician_esi",
        "esi_delta",
        "override_reason",
        "fallback_tier",
        "timestamp",
    ])

    for e in encounters:
        writer.writerow([
            e.id,
            e.chief_complaint,
            e.ai_esi,
            e.final_esi,
            e.final_esi - e.ai_esi,
            e.override_reason or "N/A",
            e.fallback_tier_used,
            e.updated_at.isoformat(),
        ])

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="triageflow_overrides_feedback.csv"'},
    )
