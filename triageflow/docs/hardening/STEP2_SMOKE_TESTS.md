# Step 2: Runtime Smoke Test Report

**Generated**: 2026-11-15  
**Branch**: `hardening/p8`  
**Host Environment**: Windows 11, Python 3.12.7, FastAPI 0.115+, SQLite (in-memory & aiosqlite), Starlette TestClient, httpx  

---

## 1. Runtime Verification Table

| Test Target | Verification Details | Result | Evidence / Logs |
|---|---|:---:|---|
| **Healthcheck (`/health`)** | Verified 200 OK, timestamp, service identity, and clinical decision-support disclaimer. | **PASS** | `{"status": "healthy", "timestamp": "...", "app": "TriageFlow Decision-Support API", ...}` |
| **Authentication & RBAC** | Verified nurse, doctor, and admin login; access token generation with tenant and role scopes. | **PASS** | Nurse login returns HTTP 200, JWT token with role `NURSE` and valid tenant ID. |
| **Account Lockout Policy** | 5 consecutive failed logins trigger lockout; 6th attempt with correct password rejected with 403 Forbidden. | **PASS** | 4 failed attempts report `attempt(s) remaining`. 5th attempt triggers lockout (`Account locked`). 6th attempt with valid password rejected (`HTTP 403`). |
| **JWT Refresh Rotation** | Rotating refresh token validated; tampered tokens and access-tokens-as-refresh rejected. | **PASS** | Tampered refresh token returns `HTTP 401`. Access token passed to `/refresh` returns `HTTP 401`. |
| **Bilingual Intake & SSE Stream** | English and Tamil narratives enqueued; node traversal progress emitted via SSE (`text/event-stream`); clean completion. | **PASS** | English ("Acute crushing substernal chest pain...") and Tamil ("திடீர் நெஞ்சு வலி...") stream `intake`, `risk`, `red_flags`, `consensus`, `safety`, and `done` events. |
| **Client Disconnect Resilience** | Client disconnecting mid-stream terminates cleanly without task or memory leak. | **PASS** | `_JOB_STREAMS[job_id]` queue evicted cleanly via `finally` block on client termination or completion. |
| **WebSocket Authentication** | Unauthenticated connection rejected with policy violation `1008`; invalid token rejected with `1008`. | **PASS** | `websocket_connect("/api/v1/ws/queue/tenant")` without `?token=` raises `WebSocketDisconnect(code=1008)`. Invalid token raises `WebSocketDisconnect(code=1008)`. |
| **WebSocket Tenant Isolation** | Token from Tenant B attempting to subscribe to Tenant A queue rejected with `1008`. Valid Tenant A token connects and receives bidirectional ping/pong. | **PASS** | Cross-tenant connection raises `WebSocketDisconnect(code=1008)`. Same-tenant connection receives `CONNECTED` event and responds to `ping` with `pong`. |
| **HITL Clinician Review** | Clinician approves, overrides (with mandatory clinical reason), or escalates. | **PASS** | Override without reason rejected (`HTTP 400`). Override with justification updates encounter to `OVERRIDDEN` with `final_esi: 2`. |
| **Cryptographic Audit Ledger** | Actions appended to SHA-256 hash-chained ledger; cryptographic integrity verified. | **PASS** | `/api/v1/audit/verify` returns `{"chain_intact": true, "tamper_detected": false, "total_records_verified": >= 1}`. |
| **HL7 FHIR R4 Validation** | Exported FHIR R4 bundle validated against official HL7 structural specifications offline. | **PASS** | Deterministic local validator `eval/validate_fhir_schema.py` verifies Bundle, Patient, Encounter, Observation (LOINC 54094-8), DocumentReference (LOINC 11488-4) without network calls. |
| **Degraded Mode Toggle** | External LLM bypass toggle forces offline deterministic rules floor. | **PASS** | `POST /api/v1/system/degraded-mode?enabled=true` verified; offline rules path returns ESI acuity immediately. |
| **Redis/ARQ Offline Fallback** | When Redis/ARQ is offline or unreachable, API executes via in-process async task queue without crash. | **PASS** | In-process fallback task queue executes triage pipeline, persists encounter, appends audit record, and streams progress seamlessly. |

---

## 2. Defects Identified and Remediated in Step 2

1. **Unprotected WebSocket Queue Endpoint (`apps/api/src/api/v1/ws.py:52`)**:
   - *Defect*: The WebSocket endpoint `/ws/queue/{tenant_id}` allowed anonymous connections without token validation, permitting unauthenticated cross-tenant queue snooping.
   - *Remediation*: Added `token = websocket.query_params.get("token")`, decoded and validated JWT signature, checked `payload["tenant_id"] == tenant_id`, and rejected unauthenticated or cross-tenant access with close code `1008` (Policy Violation).
2. **Session Concurrency Collision in Background Execution (`apps/api/src/services/triage_service.py:116`)**:
   - *Defect*: Background execution task created via `asyncio.create_task` was sharing the request's `AsyncSession`, causing `IllegalStateChangeError` when the HTTP request exited and closed the session concurrently while the background task was persisting the encounter.
   - *Remediation*: Refactored `_execute_job_in_background` to manage its own isolated database transaction via `async with AsyncSessionFactory() as session:`.
3. **SSE Memory Leak on Client Abort (`apps/api/src/services/triage_service.py:214`)**:
   - *Defect*: If an SSE client disconnected abruptly, the queue remained registered in `_JOB_STREAMS`.
   - *Remediation*: Enclosed the generator loop in a `try...finally` block that reliably cleans up `_JOB_STREAMS[job_id]`.
4. **FastAPI Trailing Slash 307 Redirection (`apps/api/src/api/v1/patients.py:16`)**:
   - *Defect*: Routing configured with `@router.post("/")` triggered HTTP 307 redirects for requests directed to `/api/v1/patients`.
   - *Remediation*: Mounted both `""` and `"/"` route paths to support standard REST conventions without redirects.
