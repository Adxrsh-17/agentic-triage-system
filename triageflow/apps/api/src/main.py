"""TriageFlow Backend API Application Entrypoint."""

import uuid
from datetime import UTC, datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from apps.api.src.api.v1.analytics import router as analytics_router
from apps.api.src.api.v1.audit import router as audit_router
from apps.api.src.api.v1.auth import router as auth_router
from apps.api.src.api.v1.encounters import router as encounters_router
from apps.api.src.api.v1.feedback import router as feedback_router
from apps.api.src.api.v1.patients import router as patients_router
from apps.api.src.api.v1.system import router as system_router
from apps.api.src.api.v1.triage import router as triage_router
from apps.api.src.api.v1.ws import router as ws_router
from apps.api.src.core.config import settings
from apps.api.src.core.database import AsyncSessionFactory, Base, engine
from apps.api.src.core.errors import AppException, app_exception_handler
from apps.api.src.core.logging import logger, request_id_ctx
from apps.api.src.core.security import hash_password
from apps.api.src.models import Tenant, User, UserRole


async def seed_initial_demo_data():
    """Seed initial demo tenants and accounts (Nurse, Doctor, Admin) for immediate usability."""
    async with AsyncSessionFactory() as session:
        try:
            from sqlalchemy import select
            result = await session.execute(select(Tenant).limit(1))
            if result.scalar_one_or_none():
                return  # Database already seeded

            logger.info("Seeding initial demo healthcare tenants and credentials...")

            # 1. Main Hospital Tenant
            tenant = Tenant(
                name="Metropolitan General Hospital - ED",
                slug="metro-general-ed",
            )
            session.add(tenant)
            await session.flush()

            # 2. Demo Users
            # Nurse account
            nurse = User(
                tenant_id=tenant.id,
                email="nurse@triageflow.io",
                password_hash=hash_password("Nurse@1234"),
                full_name="Sarah Jenkins, RN",
                role=UserRole.NURSE.value,
            )
            # Doctor account
            doctor = User(
                tenant_id=tenant.id,
                email="doctor@triageflow.io",
                password_hash=hash_password("Doctor@1234"),
                full_name="Dr. Marcus Vance, MD",
                role=UserRole.DOCTOR.value,
            )
            # Admin account
            admin = User(
                tenant_id=tenant.id,
                email="admin@triageflow.io",
                password_hash=hash_password("Admin@1234"),
                full_name="Hospital Administrator",
                role=UserRole.ADMIN.value,
            )
            session.add_all([nurse, doctor, admin])
            await session.commit()
            logger.info("Demo credentials created: nurse@triageflow.io, doctor@triageflow.io, admin@triageflow.io")
        except Exception as exc:
            await session.rollback()
            logger.warning("Auto-seed skipped or encountered: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    logger.info("Starting up TriageFlow API...")
    # Create tables if not existing
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Seed default tenants and users
    await seed_initial_demo_data()
    yield
    logger.info("Shutting down TriageFlow API...")
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Full-stack clinical triage decision-support platform (ESI v4). Clinical Decision Support Only.",
    lifespan=lifespan,
)

# Exception handlers
app.add_exception_handler(AppException, app_exception_handler)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Inject or propagate X-Request-ID across the entire request context."""
    req_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    token = request_id_ctx.set(req_id)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        request_id_ctx.reset(token)


# Health check endpoint
@app.get("/health", tags=["System"])
async def health_check():
    """Liveness probe verifying API health, active mode, and degraded status."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(UTC).isoformat(),
        "app": settings.APP_NAME,
        "mode": settings.TRIAGE_MODE,
        "degraded_mode": settings.DEGRADED_MODE,
        "disclaimer": "Clinical Decision Support Only. Not a medical diagnosis.",
    }


# Mount API V1 Routers
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(patients_router, prefix=settings.API_V1_PREFIX)
app.include_router(encounters_router, prefix=settings.API_V1_PREFIX)
app.include_router(triage_router, prefix=settings.API_V1_PREFIX)
app.include_router(audit_router, prefix=settings.API_V1_PREFIX)
app.include_router(feedback_router, prefix=settings.API_V1_PREFIX)
app.include_router(ws_router, prefix=settings.API_V1_PREFIX)
app.include_router(ws_router)
app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)
app.include_router(system_router, prefix=settings.API_V1_PREFIX)
