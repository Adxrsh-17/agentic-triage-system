"""Encounter Service handling Priority Queue and Clinician HITL reviews."""

import json

from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.core.errors import AppException, NotFoundException
from apps.api.src.models.encounter import Encounter, EncounterStatus
from apps.api.src.repositories.audit_repository import AuditRepository
from apps.api.src.repositories.encounter_repository import EncounterRepository
from apps.api.src.schemas.encounter import EncounterResponse, EncounterReviewRequest


class EncounterService:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
        self.encounter_repo = EncounterRepository(db, tenant_id)
        self.audit_repo = AuditRepository(db, tenant_id)

    def _to_response(self, enc: Encounter) -> EncounterResponse:
        try:
            vitals = json.loads(enc.vitals_json)
        except Exception:
            vitals = {}
        try:
            symptoms = json.loads(enc.symptoms_json)
        except Exception:
            symptoms = []
        try:
            comorbidities = json.loads(enc.comorbidities_json)
        except Exception:
            comorbidities = []
        try:
            red_flags = json.loads(enc.red_flags_json)
        except Exception:
            red_flags = []

        return EncounterResponse(
            id=enc.id,
            tenant_id=enc.tenant_id,
            patient_id=enc.patient_id,
            nurse_id=enc.nurse_id,
            doctor_id=enc.doctor_id,
            chief_complaint=enc.chief_complaint,
            vitals=vitals,
            symptoms=symptoms,
            comorbidities=comorbidities,
            ai_esi=enc.ai_esi,
            final_esi=enc.final_esi,
            status=enc.status,
            override_reason=enc.override_reason,
            rationale=enc.rationale,
            red_flags=red_flags,
            fallback_tier_used=enc.fallback_tier_used,
            created_at=enc.created_at,
            updated_at=enc.updated_at,
        )

    async def get_encounter(self, encounter_id: str) -> EncounterResponse:
        enc = await self.encounter_repo.get_by_id(encounter_id)
        if not enc:
            raise NotFoundException(f"Encounter '{encounter_id}' not found.")
        return self._to_response(enc)

    async def list_priority_queue(self, limit: int = 100) -> list[EncounterResponse]:
        encounters = await self.encounter_repo.list_priority_queue(limit=limit)
        return [self._to_response(e) for e in encounters]

    async def list_recent(self, limit: int = 50) -> list[EncounterResponse]:
        encounters = await self.encounter_repo.list_recent(limit=limit)
        return [self._to_response(e) for e in encounters]

    async def review_encounter(
        self,
        encounter_id: str,
        doctor_id: str,
        review: EncounterReviewRequest,
    ) -> EncounterResponse:
        """Process clinician HITL action (APPROVE, OVERRIDE, ESCALATE)."""
        enc = await self.encounter_repo.get_by_id(encounter_id)
        if not enc:
            raise NotFoundException(f"Encounter '{encounter_id}' not found.")

        action = review.action.upper()
        if action == "APPROVE":
            status = EncounterStatus.APPROVED.value
            final_esi = enc.ai_esi
            override_reason = None
        elif action in ("OVERRIDE", "ESCALATE"):
            if not review.final_esi:
                raise AppException(400, "Validation Error", f"final_esi (1-5) is required when performing {action}.")
            if action == "OVERRIDE" and not review.override_reason:
                raise AppException(400, "Validation Error", "Mandatory clinical justification required for overriding AI ESI level.")
            status = EncounterStatus.OVERRIDDEN.value
            final_esi = review.final_esi
            override_reason = review.override_reason or f"Clinician {action} to ESI {final_esi}"
        else:
            raise AppException(400, "Validation Error", f"Invalid clinician review action '{action}'.")

        updated = await self.encounter_repo.update_disposition(
            encounter=enc,
            doctor_id=doctor_id,
            status=status,
            final_esi=final_esi,
            override_reason=override_reason,
        )

        # Append to cryptographic audit chain
        await self.audit_repo.append(
            action=f"HITL_{action}",
            encounter_id=enc.id,
            actor_id=doctor_id,
            payload={
                "action": action,
                "previous_ai_esi": enc.ai_esi,
                "final_esi": final_esi,
                "override_reason": override_reason,
                "notes": review.notes,
            },
        )

        # Broadcast live queue update over WebSocket
        try:
            import asyncio

            from apps.api.src.api.v1.ws import manager
            asyncio.create_task(
                manager.broadcast_queue_update(
                    self.tenant_id,
                    {
                        "type": "QUEUE_UPDATED",
                        "action": action,
                        "encounter_id": enc.id,
                        "final_esi": final_esi,
                        "status": status,
                    },
                )
            )
        except Exception:
            pass

        return self._to_response(updated)
