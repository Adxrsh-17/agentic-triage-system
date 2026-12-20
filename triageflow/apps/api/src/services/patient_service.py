"""Patient Service with automatic PII encryption at rest and decryption on retrieval."""

from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.src.core.errors import NotFoundException
from apps.api.src.core.security import decrypt_pii, encrypt_pii
from apps.api.src.models.patient import Patient
from apps.api.src.repositories.patient_repository import PatientRepository
from apps.api.src.schemas.patient import PatientCreate, PatientResponse


class PatientService:
    def __init__(self, db: AsyncSession, tenant_id: str):
        self.db = db
        self.tenant_id = tenant_id
        self.repo = PatientRepository(db, tenant_id)

    def _to_response(self, patient: Patient) -> PatientResponse:
        return PatientResponse(
            id=patient.id,
            tenant_id=patient.tenant_id,
            name=decrypt_pii(patient.encrypted_name),
            identifier=decrypt_pii(patient.encrypted_identifier),
            age=patient.age,
            sex=patient.sex,
            phone=decrypt_pii(patient.encrypted_phone),
            created_at=patient.created_at,
        )

    async def create_patient(self, req: PatientCreate) -> PatientResponse:
        patient = await self.repo.create(
            encrypted_name=encrypt_pii(req.name),
            encrypted_identifier=encrypt_pii(req.identifier),
            age=req.age,
            sex=req.sex,
            encrypted_phone=encrypt_pii(req.phone or ""),
        )
        return self._to_response(patient)

    async def get_patient(self, patient_id: str) -> PatientResponse:
        patient = await self.repo.get_by_id(patient_id)
        if not patient:
            raise NotFoundException(f"Patient with ID '{patient_id}' not found in this facility.")
        return self._to_response(patient)

    async def list_patients(self, limit: int = 50, offset: int = 0) -> list[PatientResponse]:
        patients = await self.repo.list_patients(limit=limit, offset=offset)
        return [self._to_response(p) for p in patients]
