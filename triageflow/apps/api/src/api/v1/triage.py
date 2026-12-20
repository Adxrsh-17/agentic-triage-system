"""Triage Job Orchestration and Real-Time SSE Streaming endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.api.deps import (
    get_current_tenant_id,
    get_db,
    require_roles,
)
from apps.api.src.models.user import User
from apps.api.src.schemas.triage import TriageEnqueueRequest, TriageJobResponse
from apps.api.src.services.triage_service import TriageService

router = APIRouter(prefix="/triage", tags=["Triage AI"])


@router.post("/enqueue", response_model=TriageJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_triage_job(
    req: TriageEnqueueRequest,
    tenant_id: Annotated[str, Depends(get_current_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(require_roles("NURSE", "DOCTOR", "ADMIN"))],
):
    """Enqueue clinical triage intake job.

    Returns 202 Accepted immediately with stream_url for live node-by-node execution events.
    """
    service = TriageService(db, tenant_id)
    return await service.enqueue_triage(req=req, nurse_id=current_user.id)


@router.get("/stream/{job_id}")
async def stream_triage_progress(job_id: str):
    """Server-Sent Events (SSE) endpoint broadcasting pipeline node traversal events."""
    return StreamingResponse(
        TriageService.stream_job_events(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
