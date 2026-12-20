"""Patient repository with strict tenant isolation."""


from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.models.patient import Patient


class PatientRepository:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id

    async def get_by_id(self, patient_id: str) -> Patient | None:
        stmt = select(Patient).where(
            Patient.id == patient_id,
            Patient.tenant_id == self.tenant_id,
        )
        res = await self.db.execute(stmt)
        return res.scalar_one_or_none()

    async def list_patients(self, limit: int = 50, offset: int = 0) -> list[Patient]:
        stmt = (
            select(Patient)
            .where(Patient.tenant_id == self.tenant_id)
            .order_by(Patient.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def create(
        self,
        encrypted_name: str,
        encrypted_identifier: str,
        age: int | None,
        sex: str,
        encrypted_phone: str = "",
    ) -> Patient:
        patient = Patient(
            tenant_id=self.tenant_id,
            encrypted_name=encrypted_name,
            encrypted_identifier=encrypted_identifier,
            age=age,
            sex=sex,
            encrypted_phone=encrypted_phone,
        )
        self.db.add(patient)
        await self.db.commit()
        await self.db.refresh(patient)
        return patient
