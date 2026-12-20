"""Clinical SBAR Handoff Note & HL7 FHIR R4 Bundle Generator.

Provides standardized, audit-ready clinical handoff documentation (Situation,
Background, Assessment, Recommendation) and constructs valid HL7 FHIR R4
Transaction Bundles for EHR interoperability.
"""

import uuid
from datetime import UTC, datetime
from typing import Any


def generate_sbar_note(
    patient_id: str,
    age: int | None,
    sex: str | None,
    chief_complaint: str,
    vitals: dict[str, Any] | None = None,
    symptoms: list[str] | None = None,
    duration_days: float = 0.0,
    pertinent_negatives: list[str] | None = None,
    red_flags: list[str] | None = None,
    comorbidities: list[str] | None = None,
    ai_esi_level: int = 5,
    ai_esi_rationale: str = "",
    nurse_esi_level: int | None = None,
    nurse_override_reason: str | None = None,
    nurse_notes: str | None = None,
    **kwargs: Any,
) -> str:
    """Generate an emergency department SBAR clinical handoff note."""
    now_str = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    vitals = vitals or {}
    symptoms = symptoms or []
    pertinent_negatives = pertinent_negatives or []
    red_flags = red_flags or []
    comorbidities = comorbidities or []

    final_esi = nurse_esi_level if nurse_esi_level is not None else ai_esi_level
    esi_names = {
        1: "ESI 1 - Resuscitation (Immediate Life Threat)",
        2: "ESI 2 - Emergent (High Risk / Should Not Wait)",
        3: "ESI 3 - Urgent (Multiple Resources Needed)",
        4: "ESI 4 - Less Urgent (Single Resource Needed)",
        5: "ESI 5 - Non-Urgent (No Resources Needed)",
    }
    acuity_label = esi_names.get(final_esi, f"ESI {final_esi}")

    lines = [
        "=======================================================================",
        "           EMERGENCY DEPARTMENT CLINICAL TRIAGE HANDOFF (SBAR)          ",
        "=======================================================================",
        f"Timestamp: {now_str}",
        f"Patient ID: {patient_id} | Age: {age if age is not None else 'Unknown'} | Sex: {sex or 'Unknown'}",
        f"Assigned Acuity: {acuity_label}",
        "-----------------------------------------------------------------------",
        "",
        "[S] SITUATION",
        f"• Chief Complaint: {chief_complaint.strip()}",
        f"• Primary Symptoms: {', '.join(symptoms) if symptoms else 'Unspecified'}",
        f"• Duration: {duration_days:.1f} days" if duration_days > 0 else "• Duration: Acute onset / unspecified",
        "",
        "[B] BACKGROUND",
        f"• Comorbidities: {', '.join(comorbidities) if comorbidities else 'No chronic conditions reported'}",
        "",
        "[A] ASSESSMENT",
    ]

    vitals_parts = []
    if "heart_rate" in vitals or "hr" in vitals:
        vitals_parts.append(f"HR: {vitals.get('heart_rate') or vitals.get('hr')} bpm")
    if "systolic_bp" in vitals or "sbp" in vitals:
        sbp = vitals.get("systolic_bp") or vitals.get("sbp")
        dbp = vitals.get("diastolic_bp") or vitals.get("dbp", 80)
        vitals_parts.append(f"BP: {sbp}/{dbp} mmHg")
    if "oxygen_saturation" in vitals or "spo2" in vitals:
        vitals_parts.append(f"SpO2: {vitals.get('oxygen_saturation') or vitals.get('spo2')}%")
    if "respiratory_rate" in vitals or "rr" in vitals:
        vitals_parts.append(f"RR: {vitals.get('respiratory_rate') or vitals.get('rr')} /min")
    if "temperature_c" in vitals or "temp" in vitals:
        vitals_parts.append(f"Temp: {vitals.get('temperature_c') or vitals.get('temp')} °C")

    lines.append(f"• Vitals: {' | '.join(vitals_parts) if vitals_parts else 'Not documented'}")
    lines.append(f"• Pertinent Negatives (Denied): {', '.join(pertinent_negatives) if pertinent_negatives else 'None'}")
    lines.append(f"• Detected Red Flags: {', '.join(red_flags) if red_flags else 'None'}")
    lines.append(f"• AI Decision Support Rationale: {ai_esi_rationale or 'Algorithmic consensus applied'}")

    if nurse_override_reason:
        lines.append(f"• Clinician Override: ESI changed from {ai_esi_level} to {nurse_esi_level}. Reason: {nurse_override_reason}")

    if nurse_notes:
        lines.append(f"• Triage Nurse Notes: {nurse_notes}")

    lines.extend([
        "",
        "[R] RECOMMENDATION & DISPOSITION",
    ])

    if final_esi == 1:
        lines.append("• IMMEDIATE ATTENTION: Route directly to Resuscitation Bay / Trauma Suite.")
        lines.append("• Notify attending emergency physician and charge nurse immediately.")
        lines.append("• Continuous cardiac monitoring, dual large-bore IV access, supplemental O2.")
    elif final_esi == 2:
        lines.append("• HIGH PRIORITY: Place in acute care treatment area immediately; do not wait.")
        lines.append("• Frequent nursing vital reassessment every 15 minutes.")
        lines.append("• Initiate standard diagnostic workup (ECG/labs) per protocol.")
    elif final_esi == 3:
        lines.append("• PLACEMENT: Intermediate urgent care queue.")
        lines.append("• Plan for multiple diagnostic resources (imaging, lab panel, IV fluids).")
    elif final_esi == 4:
        lines.append("• FAST TRACK: Low-acuity care area.")
        lines.append("• Single anticipated resource (e.g. plain X-ray or simple laceration repair).")
    else:
        lines.append("• ROUTINE OUTPATIENT: Clinic / primary care consultation or minor self-care.")

    lines.extend([
        "",
        "-----------------------------------------------------------------------",
        "Clinical Authority: Decision support only. Licensed clinician oversight required.",
        "=======================================================================",
    ])

    return "\n".join(lines)


def generate_fhir_r4_bundle(
    patient_id: str,
    age: int | None,
    sex: str | None,
    chief_complaint: str,
    vitals: dict[str, Any] | None = None,
    symptoms: list[str] | None = None,
    comorbidities: list[str] | None = None,
    esi_level: int = 5,
    esi_rationale: str = "",
    sbar_text: str = "",
    **kwargs: Any,
) -> dict[str, Any]:
    """Construct an HL7 FHIR R4 Transaction Bundle for hospital EHR interoperability."""
    bundle_id = str(uuid.uuid4())
    now_iso = datetime.now(UTC).isoformat()
    patient_ref = f"Patient/{patient_id}"
    encounter_id = f"enc-{patient_id}"
    vitals = vitals or {}
    symptoms = symptoms or []
    comorbidities = comorbidities or []

    entries: list[dict[str, Any]] = []

    # 1. Patient
    entries.append({
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "Patient",
            "id": patient_id,
            "identifier": [{"system": "http://triageflow.io/patients", "value": patient_id}],
            "active": True,
            "gender": (sex or "unknown").lower() if (sex or "").lower() in ("male", "female", "other") else "unknown",
        },
        "request": {"method": "POST", "url": "Patient"},
    })

    # 2. Encounter
    entries.append({
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "Encounter",
            "id": encounter_id,
            "status": "in-progress",
            "class": {
                "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
                "code": "EMER",
                "display": "emergency",
            },
            "subject": {"reference": patient_ref},
            "period": {"start": now_iso},
            "reasonCode": [{"text": chief_complaint}],
        },
        "request": {"method": "POST", "url": "Encounter"},
    })

    # 3. Observation - ESI Level
    entries.append({
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "Observation",
            "status": "final",
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                    "code": "exam",
                    "display": "Exam",
                }]
            }],
            "code": {
                "coding": [{
                    "system": "http://loinc.org",
                    "code": "54094-8",
                    "display": "Emergency severity index",
                }],
                "text": "Emergency Severity Index",
            },
            "subject": {"reference": patient_ref},
            "encounter": {"reference": f"Encounter/{encounter_id}"},
            "effectiveDateTime": now_iso,
            "valueInteger": esi_level,
            "note": [{"text": esi_rationale}],
        },
        "request": {"method": "POST", "url": "Observation"},
    })

    # 4. DocumentReference - SBAR Note
    entries.append({
        "fullUrl": f"urn:uuid:{uuid.uuid4()}",
        "resource": {
            "resourceType": "DocumentReference",
            "status": "current",
            "type": {
                "coding": [{
                    "system": "http://loinc.org",
                    "code": "11488-4",
                    "display": "Consultation note",
                }],
                "text": "Triage SBAR Handoff Note",
            },
            "subject": {"reference": patient_ref},
            "date": now_iso,
            "description": "Standardized Clinical SBAR Triage Handoff Note",
            "content": [{
                "attachment": {
                    "contentType": "text/plain",
                    "data": sbar_text,
                }
            }],
        },
        "request": {"method": "POST", "url": "DocumentReference"},
    })

    return {
        "resourceType": "Bundle",
        "id": bundle_id,
        "type": "transaction",
        "timestamp": now_iso,
        "entry": entries,
    }
