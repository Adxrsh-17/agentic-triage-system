"""Triage Orchestration Service managing async pipeline jobs and SSE events."""

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession
from triage_core import NodeProgressEvent, TriagePipeline, TriageRequest, TriageResponse

from apps.api.src.core.database import AsyncSessionFactory
from apps.api.src.core.errors import NotFoundException
from apps.api.src.models.encounter import EncounterStatus
from apps.api.src.repositories.audit_repository import AuditRepository
from apps.api.src.repositories.encounter_repository import EncounterRepository
from apps.api.src.repositories.patient_repository import PatientRepository
from apps.api.src.schemas.triage import TriageEnqueueRequest, TriageJobResponse

logger = logging.getLogger("triageflow.triage_service")

# In-memory pub/sub queues for live SSE progress streaming (active across process or worker)
_JOB_STREAMS: dict[str, asyncio.Queue] = {}
_JOB_RESULTS: dict[str, TriageResponse] = {}
_IDEMPOTENCY_CACHE: dict[str, str] = {}


class TriageService:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
        self.encounter_repo = EncounterRepository(db, tenant_id)
        self.patient_repo = PatientRepository(db, tenant_id)
        self.audit_repo = AuditRepository(db, tenant_id)
        self.pipeline = TriagePipeline()

    async def enqueue_triage(
        self,
        req: TriageEnqueueRequest,
        nurse_id: str | None = None,
    ) -> TriageJobResponse:
        """Enqueue triage intake job, returning job_id and SSE stream URL."""
        # Idempotency check
        if req.idempotency_key and req.idempotency_key in _IDEMPOTENCY_CACHE:
            existing_job_id = _IDEMPOTENCY_CACHE[req.idempotency_key]
            return TriageJobResponse(
                job_id=existing_job_id,
                status="enqueued",
                stream_url=f"/api/v1/triage/stream/{existing_job_id}",
                message="Returning existing job for idempotency key.",
            )

        # Verify patient exists in tenant
        patient = await self.patient_repo.get_by_id(req.patient_id)
        if not patient:
            raise NotFoundException(f"Patient '{req.patient_id}' not found in this clinic.")

        job_id = str(uuid.uuid4())
        if req.idempotency_key:
            _IDEMPOTENCY_CACHE[req.idempotency_key] = job_id

        # Setup SSE channel queue
        _JOB_STREAMS[job_id] = asyncio.Queue()

        # Launch async execution task in background
        asyncio.create_task(
            self._execute_job_in_background(
                job_id=job_id,
                req=req,
                patient_age=patient.age,
                patient_sex=patient.sex,
                nurse_id=nurse_id,
            )
        )

        return TriageJobResponse(
            job_id=job_id,
            status="enqueued",
            stream_url=f"/api/v1/triage/stream/{job_id}",
            message="Triage job accepted. Connect to SSE stream to observe node traversal.",
        )

    async def _execute_job_in_background(
        self,
        job_id: str,
        req: TriageEnqueueRequest,
        patient_age: int | None,
        patient_sex: str,
        nurse_id: str | None,
    ):
        """Worker task executing pipeline and pushing progress events to SSE stream."""
        q = _JOB_STREAMS.get(job_id)

        async def on_progress(event: NodeProgressEvent):
            if q:
                await q.put(event)

        try:
            core_req = TriageRequest(
                patient_id=req.patient_id,
                age=patient_age,
                sex=patient_sex,
                chief_complaint=req.chief_complaint,
                vitals=req.vitals,
                comorbidities=req.comorbidities,
                medications=req.medications,
                allergies=req.allergies,
                nurse_notes=req.nurse_notes,
                language=req.language,
            )

            # Execute pipeline
            response = await self.pipeline.execute_async(core_req, on_progress=on_progress)
            _JOB_RESULTS[job_id] = response

            # Persist Encounter and Audit Log using an isolated session for background worker
            async with AsyncSessionFactory() as session:
                encounter_repo = EncounterRepository(session, self.tenant_id)
                audit_repo = AuditRepository(session, self.tenant_id)

                enc = await encounter_repo.create(
                    patient_id=req.patient_id,
                    chief_complaint=req.chief_complaint,
                    ai_esi=response.esi_level,
                    final_esi=response.esi_level,
                    rationale=response.risk.rationale,
                    status=EncounterStatus.REVIEW_PENDING.value,
                    nurse_id=nurse_id,
                    vitals_json=json.dumps(req.vitals.model_dump(exclude_none=True) if req.vitals else {}),
                    symptoms_json=json.dumps(response.intake.symptoms),
                    comorbidities_json=json.dumps(req.comorbidities),
                    red_flags_json=json.dumps(response.red_flags),
                    fhir_bundle_json=json.dumps(response.fhir_bundle),
                    fallback_tier_used=response.fallback_tier_used,
                )

                # Append initial triage proposal to cryptographic audit log
                await audit_repo.append(
                    action="AI_TRIAGE_GENERATED",
                    encounter_id=enc.id,
                    actor_id=nurse_id,
                    payload={
                        "encounter_id": enc.id,
                        "esi_level": response.esi_level,
                        "risk_level": response.risk_level.value,
                        "fallback_tier": response.fallback_tier_used,
                        "red_flags": response.red_flags,
                        "execution_time_ms": response.execution_time_ms,
                    },
                )
                await session.commit()
                encounter_id = enc.id

            # Emit final completion event
            if q:
                await q.put(
                    NodeProgressEvent(
                        step="done",
                        status="completed",
                        latency_ms=response.execution_time_ms,
                        details={
                            "encounter_id": encounter_id,
                            "final_esi": response.esi_level,
                            "sbar": response.sbar_note,
                        },
                    )
                )

            # Broadcast live queue update over WebSocket
            try:
                from apps.api.src.api.v1.ws import manager
                await manager.broadcast_queue_update(
                    self.tenant_id,
                    {
                        "type": "NEW_PATIENT_TRIAGED",
                        "encounter_id": enc.id,
                        "patient_id": req.patient_id,
                        "esi": response.esi_level,
                        "chief_complaint": req.chief_complaint,
                        "status": enc.status,
                    },
                )
            except Exception:
                pass

        except Exception as exc:
            logger.exception("Triage background execution error: %s", exc)
            if q:
                await q.put(
                    NodeProgressEvent(
                        step="error",
                        status="failed",
                        details={"error": str(exc)},
                    )
                )
        finally:
            # Signal stream termination
            if q:
                await q.put(None)

    @staticmethod
    async def stream_job_events(job_id: str) -> AsyncGenerator[str, None]:
        """Server-Sent Events (SSE) generator yielding text/event-stream chunks."""
        q = _JOB_STREAMS.get(job_id)
        if not q:
            # Check if job already finished
            if job_id in _JOB_RESULTS:
                res = _JOB_RESULTS[job_id]
                yield f"data: {json.dumps({'step': 'done', 'status': 'completed', 'esi': res.esi_level})}\n\n"
                return
            yield f"data: {json.dumps({'error': 'Job not found or expired'})}\n\n"
            return

        try:
            while True:
                try:
                    event = await asyncio.wait_for(q.get(), timeout=20.0)
                    if event is None:
                        # Stream complete
                        yield f"event: close\ndata: {json.dumps({'status': 'stream_ended'})}\n\n"
                        break
                    yield f"data: {event.model_dump_json()}\n\n"
                except TimeoutError:
                    # Keep-alive heartbeat
                    yield ": keep-alive\n\n"
        finally:
            # Clean up queue to prevent memory leak on client disconnect or completion
            if job_id in _JOB_STREAMS:
                del _JOB_STREAMS[job_id]
