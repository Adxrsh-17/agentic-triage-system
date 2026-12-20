"""Realistic Synthetic Data Seeder for TriageFlow.

Generates:
- 2 Hospital Tenants (Metropolitan General & St. Jude Trauma)
- 3 Roles per tenant (Nurse, Doctor, Administrator)
- ~200 realistic clinical encounters with Fernet-encrypted PII
- Cryptographically valid SHA-256 hash chains
- ~18 documented clinician overrides for analytics
"""

import asyncio
import json
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.src.core.config import settings
from apps.api.src.core.database import Base
from apps.api.src.core.security import encrypt_pii, hash_password
from apps.api.src.models import (
    Encounter,
    EncounterStatus,
    Patient,
    Tenant,
    User,
    UserRole,
)
from apps.api.src.repositories.audit_repository import AuditRepository

FIRST_NAMES = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen"]
LAST_NAMES = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin"]

CLINICAL_CASES = [
    # ESI 1
    (1, "Patient unresponsive following motor vehicle collision, severe head trauma and apnea", {"hr": 40, "sbp": 65, "spo2": 78, "rr": 6}, ["unresponsive", "apnea"]),
    (1, "Cardiac arrest in field, CPR in progress upon arrival", {"hr": 0, "sbp": 0, "spo2": 50, "rr": 0}, ["cardiac arrest", "unresponsive"]),
    (1, "Profound anaphylactic shock after bee sting, severe stridor and cyanosis", {"hr": 145, "sbp": 60, "spo2": 82, "rr": 34}, ["anaphylaxis", "cyanosis"]),
    (1, "Massive arterial hemorrhage from femoral wound, decompensated shock", {"hr": 150, "sbp": 58, "spo2": 85, "rr": 36}, ["arterial bleed", "exsanguinating"]),
    # ESI 2
    (2, "Sudden onset crushing retrosternal chest pain radiating to left arm and jaw", {"hr": 104, "sbp": 156, "spo2": 95, "rr": 20}, ["crushing chest pain", "radiating to left arm"]),
    (2, "Acute left-sided facial droop and right arm hemiparesis, onset 30 mins ago", {"hr": 88, "sbp": 182, "spo2": 97, "rr": 18}, ["facial droop", "slurred speech"]),
    (2, "Worst headache of life, sudden thunderclap onset while exercising", {"hr": 92, "sbp": 160, "spo2": 98, "rr": 18}, ["thunderclap headache"]),
    (2, "Acute severe testicular pain with high-riding testis, nausea", {"hr": 102, "sbp": 130, "spo2": 99, "rr": 20}, ["testicular torsion"]),
    (2, "Neutropenic fever in chemotherapy patient with rigors and temp 39.1", {"hr": 118, "sbp": 104, "spo2": 96, "rr": 22}, ["neutropenic fever"]),
    (2, "Elderly anticoagulated patient on apixaban with head strike after mechanical fall", {"hr": 78, "sbp": 144, "spo2": 97, "rr": 16}, ["head trauma on anticoagulation"]),
    # ESI 3
    (3, "Persistent fever for 4 days with productive cough, yellow sputum, pleuritic pain", {"hr": 102, "sbp": 118, "spo2": 96, "rr": 22}, []),
    (3, "Severe right upper quadrant pain postprandial with positive Murphy sign", {"hr": 90, "sbp": 128, "spo2": 98, "rr": 18}, []),
    (3, "Acute twisted ankle with severe ecchymosis and inability to bear weight", {"hr": 84, "sbp": 122, "spo2": 99, "rr": 16}, []),
    (3, "Severe lower quadrant abdominal pain with fever and urinary urgency", {"hr": 96, "sbp": 114, "spo2": 98, "rr": 18}, []),
    (3, "Unilateral calf swelling and tenderness after long flight, suspect DVT", {"hr": 86, "sbp": 130, "spo2": 97, "rr": 16}, []),
    (3, "Acute asthma exacerbation with moderate bilateral expiratory wheezing", {"hr": 105, "sbp": 126, "spo2": 94, "rr": 24}, []),
    # ESI 4
    (4, "Superficial glass laceration on forearm requiring simple sutures, bleeding controlled", {"hr": 76, "sbp": 118, "spo2": 99, "rr": 14}, []),
    (4, "Mild wrist pain after tripping on rug, no deformity, full range of motion", {"hr": 72, "sbp": 112, "spo2": 99, "rr": 14}, []),
    (4, "Dysuria with burning sensation for 2 days, no fever or flank pain", {"hr": 78, "sbp": 116, "spo2": 99, "rr": 14}, []),
    (4, "Minor first degree burn on hand from cooking oil, blister intact", {"hr": 80, "sbp": 120, "spo2": 99, "rr": 16}, []),
    # ESI 5
    (5, "Here for scheduled suture removal from healed knee laceration", {"hr": 68, "sbp": 120, "spo2": 99, "rr": 12}, []),
    (5, "Ran out of blood pressure maintenance medication, requests 3-day refill", {"hr": 74, "sbp": 136, "spo2": 98, "rr": 14}, []),
    (5, "Routine wound check, incision clean, dry, and intact with no erythema", {"hr": 70, "sbp": 118, "spo2": 99, "rr": 14}, []),
    (5, "Mild nasal congestion and low-grade cough for 1 week, afebrile", {"hr": 72, "sbp": 114, "spo2": 99, "rr": 14}, []),
]


async def seed():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)

    print("Creating tables if not exists...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as session:
        # Check if already seeded
        res = await session.execute(select(Tenant).limit(1))
        if res.scalar_one_or_none():
            print("Database already contains data. Skipping re-seed.")
            return

        print("Seeding Hospital Tenants...")
        hosp1 = Tenant(name="Metropolitan General Hospital - ED", slug="metro-general-ed")
        hosp2 = Tenant(name="St. Jude Regional Trauma Center", slug="st-jude-trauma")
        session.add_all([hosp1, hosp2])
        await session.flush()

        print("Seeding Clinicians & Admins...")
        users = [
            User(tenant_id=hosp1.id, email="nurse@triageflow.io", password_hash=hash_password("Nurse@1234"), full_name="Sarah Jenkins, RN", role=UserRole.NURSE.value),
            User(tenant_id=hosp1.id, email="doctor@triageflow.io", password_hash=hash_password("Doctor@1234"), full_name="Dr. Marcus Vance, MD", role=UserRole.DOCTOR.value),
            User(tenant_id=hosp1.id, email="admin@triageflow.io", password_hash=hash_password("Admin@1234"), full_name="Hospital Administrator", role=UserRole.ADMIN.value),
            User(tenant_id=hosp2.id, email="nurse.stjude@triageflow.io", password_hash=hash_password("Nurse@1234"), full_name="David Patel, RN", role=UserRole.NURSE.value),
            User(tenant_id=hosp2.id, email="doctor.stjude@triageflow.io", password_hash=hash_password("Doctor@1234"), full_name="Dr. Elena Rostova, MD", role=UserRole.DOCTOR.value),
        ]
        session.add_all(users)
        await session.flush()

        audit_repo1 = AuditRepository(session, hosp1.id)

        print("Seeding ~200 realistic clinical encounters...")
        now = datetime.now(UTC)
        random.seed(42)

        for i in range(190):
            # Select patient demographic
            fn = random.choice(FIRST_NAMES)
            ln = random.choice(LAST_NAMES)
            age = random.randint(18, 85)
            sex = random.choice(["male", "female"])
            mrn = f"MRN-{random.randint(100000, 999999)}"

            pt = Patient(
                tenant_id=hosp1.id,
                encrypted_name=encrypt_pii(f"{fn} {ln}"),
                encrypted_identifier=encrypt_pii(mrn),
                encrypted_phone=encrypt_pii(f"+1 (555) {random.randint(100,999)}-{random.randint(1000,9999)}"),
                age=age,
                sex=sex,
                created_at=now - timedelta(hours=random.randint(1, 72)),
            )
            session.add(pt)
            await session.flush()

            # Pick vignette
            esi, complaint, vitals, red_flags = random.choice(CLINICAL_CASES)
            created_time = pt.created_at + timedelta(minutes=random.randint(2, 10))

            # Simulate ~10% clinician overrides
            status = EncounterStatus.REVIEW_PENDING.value
            final_esi = esi
            override_reason = None

            if i % 10 == 0:
                status = EncounterStatus.OVERRIDDEN.value
                final_esi = max(1, min(5, esi + random.choice([-1, 1])))
                override_reason = "Atypical presentation or high subjective distress requiring acuity adjustment."
            elif i % 2 == 0:
                status = EncounterStatus.APPROVED.value

            enc = Encounter(
                tenant_id=hosp1.id,
                patient_id=pt.id,
                nurse_id=users[0].id,
                doctor_id=users[1].id if status != EncounterStatus.REVIEW_PENDING.value else None,
                chief_complaint=complaint,
                vitals_json=json.dumps(vitals),
                symptoms_json=json.dumps([complaint.split()[0].lower()]),
                comorbidities_json=json.dumps(["Hypertension"] if age > 50 else []),
                ai_esi=esi,
                final_esi=final_esi,
                status=status,
                override_reason=override_reason,
                rationale=f"Assigned ESI {esi} based on physiological parameters and red-flag screening.",
                red_flags_json=json.dumps(red_flags),
                fallback_tier_used="fast_path" if esi == 1 else ("rules" if red_flags else "llm"),
                created_at=created_time,
                updated_at=created_time + timedelta(minutes=random.randint(5, 30)),
            )
            session.add(enc)
            await session.flush()

            # Add to cryptographic audit ledger
            await audit_repo1.append(
                action="AI_TRIAGE_GENERATED",
                encounter_id=enc.id,
                actor_id=users[0].id,
                payload={"ai_esi": esi, "status": status, "complaint": complaint},
            )

        await session.commit()
        print("Successfully seeded 2 Tenants, 5 Users, 190 Patients & Encounters with valid SHA-256 hash chains!")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
