"""Unit and Integration Tests for TriageFlow API Services.

Validates:
- Multi-tenant data isolation (No cross-tenant leakage)
- AES-128-CBC + HMAC-SHA256 Fernet PII encryption at rest
- Cryptographic SHA-256 hash chain and tamper detection
- Account lockout policy after repeated failed logins
"""

import asyncio

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.src.core.database import Base
from apps.api.src.core.security import (
    decrypt_pii,
    encrypt_pii,
    hash_password,
)
from apps.api.src.models import (
    UserRole,
)
from apps.api.src.repositories.audit_repository import AuditRepository
from apps.api.src.repositories.tenant_repository import TenantRepository
from apps.api.src.repositories.user_repository import UserRepository
from apps.api.src.schemas.auth import LoginRequest
from apps.api.src.schemas.patient import PatientCreate
from apps.api.src.services.auth_service import AuthService
from apps.api.src.services.patient_service import PatientService


@pytest.fixture
def in_memory_db():
    """Create an isolated in-memory SQLite database session for testing."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)

    async def init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(init())
    yield session_factory

    async def teardown():
        await engine.dispose()

    asyncio.run(teardown())


def test_pii_encryption_roundtrip():
    """Verify Fernet encryption successfully secures sensitive patient identifiers."""
    raw_name = "Jane Doe"
    raw_mrn = "MRN-987654321"

    encrypted_name = encrypt_pii(raw_name)
    encrypted_mrn = encrypt_pii(raw_mrn)

    assert encrypted_name != raw_name
    assert encrypted_mrn != raw_mrn
    assert decrypt_pii(encrypted_name) == raw_name
    assert decrypt_pii(encrypted_mrn) == raw_mrn


def test_tenant_data_isolation(in_memory_db):
    """Verify strict tenant isolation: Hospital A cannot access Hospital B's patients."""
    async def run():
        async with in_memory_db() as session:
            tenant_repo = TenantRepository(session)
            # Create two independent hospital tenants
            hospital_a = await tenant_repo.create(name="Hospital Alpha", slug="hosp-a")
            hospital_b = await tenant_repo.create(name="Hospital Beta", slug="hosp-b")

            service_a = PatientService(session, hospital_a.id)
            service_b = PatientService(session, hospital_b.id)

            # Register patient in Hospital Alpha
            await service_a.create_patient(
                PatientCreate(name="Alice Walker", identifier="MRN-001", age=34, sex="female")
            )

            # Register patient in Hospital Beta
            pt_b = await service_b.create_patient(
                PatientCreate(name="Bob Smith", identifier="MRN-002", age=50, sex="male")
            )

            # Hospital Alpha queries
            pts_for_a = await service_a.list_patients()
            assert len(pts_for_a) == 1
            assert pts_for_a[0].name == "Alice Walker"

            # Hospital Beta queries
            pts_for_b = await service_b.list_patients()
            assert len(pts_for_b) == 1
            assert pts_for_b[0].name == "Bob Smith"

            # Cross-tenant direct access attempt MUST raise 404
            with pytest.raises(Exception):
                await service_a.get_patient(pt_b.id)

    asyncio.run(run())


def test_audit_hash_chain_tamper_detection(in_memory_db):
    """Verify cryptographic SHA-256 hash chaining detects manual row tampering."""
    async def run():
        async with in_memory_db() as session:
            tenant_repo = TenantRepository(session)
            tenant = await tenant_repo.create(name="City Hospital", slug="city-hosp")
            audit_repo = AuditRepository(session, tenant.id)

            # Append 3 legitimate audit log records
            await audit_repo.append(action="TRIAGE_SUBMITTED", payload={"esi": 2, "chief_complaint": "Chest pain"})
            e2 = await audit_repo.append(action="CLINICIAN_REVIEWED", payload={"doctor": "Dr. House", "approved": True})
            await audit_repo.append(action="BED_ASSIGNED", payload={"bed": "Trauma-1"})

            # Initial chain check: MUST be intact
            is_valid, count, errors = await audit_repo.verify_chain()
            assert is_valid is True
            assert count == 3
            assert len(errors) == 0

            # Simulate malicious database tampering on record 2 (e.g. altering clinician decision payload)
            e2.payload_json = '{"doctor": "Dr. Malicious", "approved": false}'
            await session.commit()

            # Re-verify chain: MUST catch digest corruption and broken link!
            is_valid_after, _, errors_after = await audit_repo.verify_chain()
            assert is_valid_after is False
            assert len(errors_after) > 0
            assert any("Corrupted digest" in err for err in errors_after)

    asyncio.run(run())


def test_account_lockout_policy(in_memory_db):
    """Verify user account locks out after 5 consecutive failed passwords."""
    async def run():
        async with in_memory_db() as session:
            tenant_repo = TenantRepository(session)
            tenant = await tenant_repo.create(name="Saint Jude Clinic", slug="st-jude")

            user_repo = UserRepository(session)
            await user_repo.create(
                tenant_id=tenant.id,
                email="nurse.lockout@triageflow.io",
                password_hash=hash_password("CorrectSecret@123"),
                full_name="Nurse Sarah",
                role=UserRole.NURSE.value,
            )

            auth_service = AuthService(session)

            # 4 failed attempts: should raise Unauthorized with remaining attempts message
            for i in range(4):
                with pytest.raises(Exception) as exc_info:
                    await auth_service.authenticate(
                        LoginRequest(email="nurse.lockout@triageflow.io", password="WrongPassword")
                    )
                assert "attempt(s) remaining" in str(getattr(exc_info.value, "detail", str(exc_info.value)))

            # 5th failed attempt: triggers account lockout
            with pytest.raises(Exception) as exc_info:
                await auth_service.authenticate(
                    LoginRequest(email="nurse.lockout@triageflow.io", password="WrongPassword")
                )
            assert "Account locked" in str(getattr(exc_info.value, "detail", str(exc_info.value)))

            # 6th attempt with CORRECT password: MUST still be rejected because account is locked
            with pytest.raises(Exception) as exc_info:
                await auth_service.authenticate(
                    LoginRequest(email="nurse.lockout@triageflow.io", password="CorrectSecret@123")
                )
            assert "Account locked" in str(getattr(exc_info.value, "detail", str(exc_info.value)))

    asyncio.run(run())
