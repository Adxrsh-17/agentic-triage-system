"""Patient registration and lookup endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.api.deps import get_current_tenant_id, get_db, require_roles
from apps.api.src.models.user import User
from apps.api.src.schemas.patient import PatientCreate, PatientResponse
from apps.api.src.services.patient_service import PatientService

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.post("", response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", include_in_schema=False, response_model=PatientResponse, status_code=status.HTTP_201_CREATED)
async def create_patient(
    req: PatientCreate,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Register patient with encrypted PII at rest."""
    service = PatientService(db, tenant_id)
    return await service.create_patient(req)


@router.get("", response_model=list[PatientResponse])
@router.get("/", include_in_schema=False, response_model=list[PatientResponse])
async def list_patients(
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    """List patients for the active facility."""
    service = PatientService(db, tenant_id)
    return await service.list_patients(limit=limit, offset=offset)


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: str,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Retrieve patient record by ID."""
    service = PatientService(db, tenant_id)
    return await service.get_patient(patient_id)
