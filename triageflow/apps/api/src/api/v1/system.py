"""System Admin and Degraded-Mode Controls."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from apps.api.src.api.deps import require_roles
from apps.api.src.core.config import settings
from apps.api.src.models.user import User

router = APIRouter(prefix="/system", tags=["System Controls & Degraded Mode"])


@router.post("/degraded-mode")
async def toggle_degraded_mode(
    current_user: Annotated[User, Depends(require_roles("ADMIN", "DOCTOR"))],
    enabled: bool = Query(..., description="Set True to simulate external API outage / forced deterministic fallback"),
) -> dict[str, Any]:
    """Toggle simulated degraded mode for live demonstrations and fault tolerance testing."""
    settings.DEGRADED_MODE = enabled
    return {
        "status": "success",
        "degraded_mode": settings.DEGRADED_MODE,
        "message": "Degraded mode enabled: System will bypass external APIs and use deterministic safety floor."
        if enabled
        else "Degraded mode disabled: Full multi-tier hybrid inference active.",
    }


@router.get("/status")
async def get_system_status() -> dict[str, Any]:
    """Check system operational status and active inference tiers."""
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.ENV,
        "degraded_mode": settings.DEGRADED_MODE,
        "triage_mode": settings.TRIAGE_MODE,
        "disclaimer": "Clinical Decision Support Only. Not a medical device.",
    }
