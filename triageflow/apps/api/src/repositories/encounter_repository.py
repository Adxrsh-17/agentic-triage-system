"""Encounter repository with priority queue queries and tenant isolation."""


from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.models.encounter import Encounter, EncounterStatus


class EncounterRepository:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id

    async def get_by_id(self, encounter_id: str) -> Encounter | None:
        stmt = select(Encounter).where(
            Encounter.id == encounter_id,
            Encounter.tenant_id == self.tenant_id,
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_priority_queue(self, limit: int = 100) -> list[Encounter]:
        """Fetch live priority queue: sorted by ESI acuity (1 highest), then longest wait time."""
        stmt = (
            select(Encounter)
            .where(
                Encounter.tenant_id == self.tenant_id,
                Encounter.status.in_([EncounterStatus.REVIEW_PENDING.value, EncounterStatus.TRIAGED.value]),
            )
            .order_by(Encounter.final_esi.asc(), Encounter.created_at.asc())
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def list_recent(self, limit: int = 50) -> list[Encounter]:
        stmt = (
            select(Encounter)
            .where(Encounter.tenant_id == self.tenant_id)
            .order_by(Encounter.created_at.desc())
            .limit(limit)
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def create(
        self,
        patient_id: str,
        chief_complaint: str,
        ai_esi: int,
        final_esi: int,
        rationale: str,
        status: str = EncounterStatus.REVIEW_PENDING.value,
        nurse_id: str | None = None,
        vitals_json: str = "{}",
        symptoms_json: str = "[]",
        comorbidities_json: str = "[]",
        red_flags_json: str = "[]",
        fhir_bundle_json: str = "{}",
        fallback_tier_used: str = "rules",
    ) -> Encounter:
        enc = Encounter(
            tenant_id=self.tenant_id,
            patient_id=patient_id,
            nurse_id=nurse_id,
            chief_complaint=chief_complaint,
            ai_esi=ai_esi,
            final_esi=final_esi,
            rationale=rationale,
            status=status,
            vitals_json=vitals_json,
            symptoms_json=symptoms_json,
            comorbidities_json=comorbidities_json,
            red_flags_json=red_flags_json,
            fhir_bundle_json=fhir_bundle_json,
            fallback_tier_used=fallback_tier_used,
        )
        self.db.add(enc)
        await self.db.commit()
        await self.db.refresh(enc)
        return enc

    async def update_disposition(
        self,
        encounter: Encounter,
        doctor_id: str,
        status: str,
        final_esi: int,
        override_reason: str | None = None,
    ) -> Encounter:
        encounter.doctor_id = doctor_id
        encounter.status = status
        encounter.final_esi = final_esi
        if override_reason:
            encounter.override_reason = override_reason
        await self.db.commit()
        await self.db.refresh(encounter)
        return encounter
