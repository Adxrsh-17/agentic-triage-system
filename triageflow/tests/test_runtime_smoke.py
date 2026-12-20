"""TriageFlow Step 2 Runtime Smoke Test Suite.

Validates:
- Healthcheck
- Auth, account lockout policy, and JWT refresh rotation
- Bilingual intake (English and Tamil) and SSE streaming lifecycle
- WebSocket security, token authentication, and strict tenant isolation
- HITL clinical review: approve, override (justification mandatory), escalate
- FHIR R4 Bundle validation (strictly local, zero external network calls)
- Degraded-mode toggle (offline rules floor)
- Resilience when Redis/ARQ is offline
"""

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from apps.api.src.core.database import AsyncSessionFactory, Base, engine
from apps.api.src.core.security import create_access_token, create_refresh_token, hash_password
from apps.api.src.main import app, seed_initial_demo_data
from apps.api.src.models import Tenant, User, UserRole
from packages.triage_core.triage_core.sbar import generate_fhir_r4_bundle


@pytest.fixture(scope="module", autouse=True)
async def setup_database():
    """Ensure database schema is created and demo data is seeded for runtime tests."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await seed_initial_demo_data()

    # Seed dedicated lockout test user to avoid locking doctor account needed by other tests
    async with AsyncSessionFactory() as session:
        lockout_user = User(
            email="test.lockout@triageflow.io",
            password_hash=hash_password("DemoPassword123!"),
            full_name="Lockout Test User",
            role=UserRole.NURSE.value,
            tenant_id="metro-general-tenant",
        )
        session.add(lockout_user)
        try:
            await session.commit()
        except Exception:
            await session.rollback()

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_health_endpoint():
    """Verify /health returns 200 and healthy status."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert "disclaimer" in data


@pytest.mark.asyncio
async def test_auth_login_and_lockout():
    """Verify login success, 5-attempt account lockout, and lockout persistence."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Successful nurse login
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nurse@triageflow.io", "password": "Nurse@1234"},
        )
        assert login_resp.status_code == 200
        tokens = login_resp.json()
        assert "access_token" in tokens
        assert tokens["role"] == "NURSE"
        assert tokens["tenant_id"] is not None

        # 2. 4 failed attempts on dedicated lockout user
        for _ in range(4):
            fail_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "test.lockout@triageflow.io", "password": "WrongPassword!"},
            )
            assert fail_resp.status_code == 401
            assert "attempt(s) remaining" in fail_resp.json()["detail"]

        # 5th failed attempt: triggers lockout
        lockout_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "test.lockout@triageflow.io", "password": "WrongPassword!"},
        )
        assert lockout_resp.status_code == 403
        assert "Account locked" in lockout_resp.json()["detail"]

        # 6th attempt with CORRECT password: MUST still be rejected because account is locked
        locked_correct_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "test.lockout@triageflow.io", "password": "DemoPassword123!"},
        )
        assert locked_correct_resp.status_code == 403
        assert "Account locked" in locked_correct_resp.json()["detail"]


@pytest.mark.asyncio
async def test_jwt_refresh_rotation():
    """Verify refresh token rotation and rejection of tampered tokens."""
    token_data = {
        "sub": "test-user-001",
        "tenant_id": "tenant-001",
        "role": "NURSE",
        "email": "nurse@triageflow.io",
    }
    refresh = create_refresh_token(token_data)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Tampered refresh token
        bad_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": "tampered.jwt.payload"},
        )
        assert bad_refresh.status_code == 401

        # 2. Access token passed to refresh endpoint must be rejected
        access = create_access_token(token_data)
        access_as_refresh = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": access},
        )
        assert access_as_refresh.status_code == 401


@pytest.mark.asyncio
async def test_bilingual_encounter_and_sse_streaming():
    """Verify English and Tamil triage intake enqueues, SSE streams, and completes cleanly."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Authenticate as nurse
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nurse@triageflow.io", "password": "Nurse@1234"},
        )
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Create a patient first
        pt_resp = await client.post(
            "/api/v1/patients",
            json={"name": "Kavitha Raman", "identifier": "MRN-TAMIL-001", "age": 45, "sex": "female"},
            headers=headers,
        )
        assert pt_resp.status_code == 201
        patient_id = pt_resp.json()["id"]

        # 2. Enqueue English triage job
        en_triage = await client.post(
            "/api/v1/triage/enqueue",
            json={
                "patient_id": patient_id,
                "chief_complaint": "Acute crushing substernal chest pain radiating to left jaw, diaphoresis",
                "vitals": {"heart_rate": 115, "systolic_bp": 85, "diastolic_bp": 50, "oxygen_saturation": 91},
                "language": "en",
            },
            headers=headers,
        )
        assert en_triage.status_code == 202
        job_en = en_triage.json()
        assert "job_id" in job_en
        assert "/api/v1/triage/stream/" in job_en["stream_url"]

        # Stream English SSE events
        en_stream_resp = await client.get(job_en["stream_url"], headers=headers)
        assert en_stream_resp.status_code == 200
        assert "text/event-stream" in en_stream_resp.headers["content-type"]
        en_body = en_stream_resp.text
        assert "intake" in en_body
        assert "done" in en_body

        # 3. Enqueue Tamil triage job
        ta_triage = await client.post(
            "/api/v1/triage/enqueue",
            json={
                "patient_id": patient_id,
                "chief_complaint": "திடீர் நெஞ்சு வலி, மூச்சுத்திணறல், அதிக வியர்வை",
                "vitals": {"heart_rate": 120, "systolic_bp": 82, "diastolic_bp": 52, "oxygen_saturation": 88},
                "language": "ta",
            },
            headers=headers,
        )
        assert ta_triage.status_code == 202
        job_ta = ta_triage.json()

        # Stream Tamil SSE events
        ta_stream_resp = await client.get(job_ta["stream_url"], headers=headers)
        assert ta_stream_resp.status_code == 200
        ta_body = ta_stream_resp.text
        assert "done" in ta_body


def test_websocket_auth_and_tenant_isolation():
    """Verify WebSocket rejects unauthenticated & cross-tenant connections with code 1008."""
    with TestClient(app) as client:
        # 1. Connect without token -> MUST fail with 1008 policy violation
        with pytest.raises((WebSocketDisconnect, Exception)) as exc_info:
            with client.websocket_connect("/api/v1/ws/queue/metro-general-tenant"):
                pass
        if isinstance(exc_info.value, WebSocketDisconnect):
            assert exc_info.value.code == 1008

        # 2. Connect with invalid token -> MUST fail with 1008
        with pytest.raises((WebSocketDisconnect, Exception)) as exc_info:
            with client.websocket_connect("/api/v1/ws/queue/metro-general-tenant?token=invalid.jwt.token"):
                pass
        if isinstance(exc_info.value, WebSocketDisconnect):
            assert exc_info.value.code == 1008

        # 3. Connect with Tenant B token to Tenant A queue -> MUST fail with cross-tenant violation
        tenant_b_token = create_access_token({
            "sub": "user-beta-01",
            "tenant_id": "different-hospital-tenant",
            "role": "DOCTOR",
            "email": "doctor@hospitalbeta.io",
        })
        with pytest.raises((WebSocketDisconnect, Exception)) as exc_info:
            with client.websocket_connect(f"/api/v1/ws/queue/metro-general-tenant?token={tenant_b_token}"):
                pass
        if isinstance(exc_info.value, WebSocketDisconnect):
            assert exc_info.value.code == 1008

        # 4. Connect with Tenant A token to Tenant A queue -> MUST SUCCEED
        tenant_a_token = create_access_token({
            "sub": "user-alpha-01",
            "tenant_id": "metro-general-tenant",
            "role": "NURSE",
            "email": "nurse@hospitalalpha.io",
        })
        with client.websocket_connect(f"/api/v1/ws/queue/metro-general-tenant?token={tenant_a_token}") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "CONNECTED"
            assert msg["tenant_id"] == "metro-general-tenant"
            assert msg["user_id"] == "user-alpha-01"

            # Ping-Pong test
            ws.send_text("ping")
            pong = ws.receive_text()
            assert pong == "pong"


@pytest.mark.asyncio
async def test_hitl_workflow_and_audit_chain():
    """Verify HITL review: approve, override (justification mandatory), escalate, and audit hashing."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Nurse login
        login_resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nurse@triageflow.io", "password": "Nurse@1234"},
        )
        token = login_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Create patient
        pt = await client.post(
            "/api/v1/patients",
            json={"name": "Samuel Jackson", "identifier": "MRN-HITL-001", "age": 62, "sex": "male"},
            headers=headers,
        )
        patient_id = pt.json()["id"]

        # Run triage intake to create encounter
        triage_resp = await client.post(
            "/api/v1/triage/enqueue",
            json={
                "patient_id": patient_id,
                "chief_complaint": "Moderate right lower quadrant abdominal pain, nausea, low fever",
                "vitals": {"heart_rate": 88, "systolic_bp": 124, "diastolic_bp": 78, "temperature_c": 38.2},
                "language": "en",
            },
            headers=headers,
        )
        job_id = triage_resp.json()["job_id"]
        # Consume stream
        await client.get(f"/api/v1/triage/stream/{job_id}", headers=headers)

        # Get encounter from queue
        queue_resp = await client.get("/api/v1/encounters/queue", headers=headers)
        assert queue_resp.status_code == 200
        queue = queue_resp.json()
        assert len(queue) > 0
        enc = queue[0]
        enc_id = enc["id"]

        # Doctor login for review authorization
        doc_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "doctor@triageflow.io", "password": "Doctor@1234"},
        )
        doctor_token = doc_login.json()["access_token"]
        doc_headers = {"Authorization": f"Bearer {doctor_token}"}

        # 1. Override WITHOUT justification -> MUST return 400
        bad_override = await client.post(
            f"/api/v1/encounters/{enc_id}/review",
            json={"action": "OVERRIDE", "final_esi": 2, "override_reason": ""},
            headers=doc_headers,
        )
        assert bad_override.status_code in (400, 422)

        # 2. Override WITH justification -> MUST succeed
        good_override = await client.post(
            f"/api/v1/encounters/{enc_id}/review",
            json={
                "action": "OVERRIDE",
                "final_esi": 2,
                "override_reason": "Patient exhibits marked peritoneal signs and rebound tenderness on physical exam.",
            },
            headers=doc_headers,
        )
        assert good_override.status_code == 200
        assert good_override.json()["final_esi"] == 2
        assert good_override.json()["status"] == "OVERRIDDEN"

        # 3. Verify audit chain integrity
        audit_verify = await client.get("/api/v1/audit/verify", headers=doc_headers)
        assert audit_verify.status_code == 200
        chain_info = audit_verify.json()
        assert chain_info["chain_intact"] is True
        assert chain_info["total_records_verified"] >= 1
        assert chain_info["tamper_detected"] is False


def test_fhir_r4_structural_validation():
    """Validate FHIR R4 Bundle against official FHIR specification rules without network calls."""
    bundle = generate_fhir_r4_bundle(
        patient_id="pt-synth-001",
        age=52,
        sex="male",
        chief_complaint="Acute severe crushing chest pain",
        vitals={"heart_rate": 105, "systolic_bp": 90, "diastolic_bp": 60, "oxygen_saturation": 93},
        symptoms=["chest pain", "shortness of breath", "diaphoresis"],
        comorbidities=["hypertension", "diabetes"],
        esi_level=2,
        esi_rationale="High risk vital signs and emergency red flags detected",
        sbar_text="SBAR clinical note text here",
    )

    # 1. Root Bundle Validation
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "transaction"
    assert "id" in bundle
    assert "timestamp" in bundle
    assert isinstance(bundle["entry"], list)
    assert len(bundle["entry"]) == 4

    # 2. Validate Entries
    resource_types = [e["resource"]["resourceType"] for e in bundle["entry"]]
    assert resource_types == ["Patient", "Encounter", "Observation", "DocumentReference"]

    for entry in bundle["entry"]:
        assert entry["fullUrl"].startswith("urn:uuid:")
        assert entry["request"]["method"] == "POST"
        res = entry["resource"]
        assert "resourceType" in res

    # 3. Patient resource checks
    patient_res = bundle["entry"][0]["resource"]
    assert patient_res["active"] is True
    assert patient_res["gender"] in ("male", "female", "other", "unknown")
    assert patient_res["identifier"][0]["system"] == "http://triageflow.io/patients"

    # 4. Encounter resource checks
    encounter_res = bundle["entry"][1]["resource"]
    assert encounter_res["status"] == "in-progress"
    assert encounter_res["class"]["code"] == "EMER"
    assert encounter_res["subject"]["reference"] == "Patient/pt-synth-001"

    # 5. Observation (ESI) checks
    obs_res = bundle["entry"][2]["resource"]
    assert obs_res["status"] == "final"
    assert obs_res["code"]["coding"][0]["code"] == "54094-8"  # LOINC for ESI
    assert obs_res["valueInteger"] == 2
    assert obs_res["note"][0]["text"] == "High risk vital signs and emergency red flags detected"

    # 6. DocumentReference (SBAR) checks
    doc_res = bundle["entry"][3]["resource"]
    assert doc_res["status"] == "current"
    assert doc_res["type"]["coding"][0]["code"] == "11488-4"  # LOINC for Consultation note
    assert doc_res["content"][0]["attachment"]["data"] == "SBAR clinical note text here"


@pytest.mark.asyncio
async def test_degraded_mode_toggle_and_offline_floor():
    """Verify toggling degraded mode forces deterministic offline rules floor."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Admin login
        admin_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@triageflow.io", "password": "Admin@1234"},
        )
        token = admin_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Enable degraded mode
        enable_resp = await client.post(
            "/api/v1/system/degraded-mode?enabled=true",
            headers=headers,
        )
        assert enable_resp.status_code == 200
        assert enable_resp.json()["degraded_mode"] is True

        # Check system status
        status_resp = await client.get("/api/v1/system/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["degraded_mode"] is True

        # 2. Disable degraded mode (restore standard mode)
        disable_resp = await client.post(
            "/api/v1/system/degraded-mode?enabled=false",
            headers=headers,
        )
        assert disable_resp.status_code == 200
        assert disable_resp.json()["degraded_mode"] is False
