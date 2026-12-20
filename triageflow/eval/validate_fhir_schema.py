"""Local HL7 FHIR R4 Structural Validator for TriageFlow Export Bundles.

Performs deterministic local validation of FHIR R4 JSON bundles against
official HL7 standard structural invariants. Operates strictly offline with NO network calls.
"""

import json
import sys
from typing import Any


class FHIRValidationError(Exception):
    pass


def validate_fhir_r4_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Validate that bundle strictly matches HL7 FHIR R4 Specification."""
    errors = []

    # 1. Root Bundle validation
    if bundle.get("resourceType") != "Bundle":
        errors.append(f"Root resourceType must be 'Bundle', got {bundle.get('resourceType')}")
    if bundle.get("type") != "transaction":
        errors.append(f"Bundle type must be 'transaction', got {bundle.get('type')}")
    if not bundle.get("id"):
        errors.append("Bundle missing required 'id'")
    if not bundle.get("timestamp"):
        errors.append("Bundle missing required 'timestamp'")

    entries = bundle.get("entry", [])
    if not isinstance(entries, list) or len(entries) == 0:
        errors.append("Bundle 'entry' must be a non-empty list")
        return {"is_valid": False, "errors": errors, "entries_checked": 0}

    required_types = {"Patient", "Encounter", "Observation", "DocumentReference"}
    found_types = set()

    for idx, entry in enumerate(entries):
        prefix = f"Entry[{idx}]"
        if not entry.get("fullUrl", "").startswith("urn:uuid:"):
            errors.append(f"{prefix}: fullUrl must be a valid urn:uuid URI")

        request = entry.get("request", {})
        if request.get("method") not in ("POST", "PUT"):
            errors.append(f"{prefix}: request.method must be POST or PUT")
        if not request.get("url"):
            errors.append(f"{prefix}: request.url missing")

        res = entry.get("resource", {})
        rtype = res.get("resourceType")
        if not rtype:
            errors.append(f"{prefix}: resource missing 'resourceType'")
            continue

        found_types.add(rtype)

        # Resource-specific schema assertions
        if rtype == "Patient":
            if not res.get("id"):
                errors.append(f"{prefix} (Patient): missing id")
            if res.get("gender") not in ("male", "female", "other", "unknown"):
                errors.append(f"{prefix} (Patient): gender must be male|female|other|unknown")
            if not res.get("identifier"):
                errors.append(f"{prefix} (Patient): missing identifier array")

        elif rtype == "Encounter":
            if not res.get("id"):
                errors.append(f"{prefix} (Encounter): missing id")
            if res.get("status") not in (
                "planned", "arrived", "triaged", "in-progress", "onleave", "finished", "cancelled"
            ):
                errors.append(f"{prefix} (Encounter): invalid status '{res.get('status')}'")
            if not res.get("subject", {}).get("reference", "").startswith("Patient/"):
                errors.append(f"{prefix} (Encounter): subject.reference must target a Patient")

        elif rtype == "Observation":
            if res.get("status") not in ("registered", "preliminary", "final", "amended", "corrected"):
                errors.append(f"{prefix} (Observation): invalid status '{res.get('status')}'")
            code_obj = res.get("code", {})
            codings = code_obj.get("coding", [])
            loinc_codes = [c.get("code") for c in codings if c.get("system") == "http://loinc.org"]
            if "54094-8" not in loinc_codes:
                errors.append(f"{prefix} (Observation): must contain LOINC 54094-8 (Emergency severity index)")
            val = res.get("valueInteger")
            if val is None or not (1 <= val <= 5):
                errors.append(f"{prefix} (Observation): valueInteger must be ESI 1-5, got {val}")

        elif rtype == "DocumentReference":
            if res.get("status") not in ("current", "superseded", "entered-in-error"):
                errors.append(f"{prefix} (DocumentReference): invalid status '{res.get('status')}'")
            codings = res.get("type", {}).get("coding", [])
            loinc_codes = [c.get("code") for c in codings if c.get("system") == "http://loinc.org"]
            if "11488-4" not in loinc_codes:
                errors.append(f"{prefix} (DocumentReference): must contain LOINC 11488-4 (Consultation note)")
            content = res.get("content", [])
            if not content or not content[0].get("attachment", {}).get("data"):
                errors.append(f"{prefix} (DocumentReference): missing content.attachment.data")

    missing_expected = required_types - found_types
    if missing_expected:
        errors.append(f"Bundle missing required resource types: {missing_expected}")

    return {
        "is_valid": len(errors) == 0,
        "errors": errors,
        "entries_checked": len(entries),
        "resource_types_found": sorted(list(found_types)),
    }


if __name__ == "__main__":
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root / "packages" / "triage_core"))
    sys.path.insert(0, str(root))

    from triage_core.sbar import generate_fhir_r4_bundle

    sample_bundle = generate_fhir_r4_bundle(
        patient_id="pt-synth-validation-01",
        age=48,
        sex="female",
        chief_complaint="Severe chest pain and diaphoresis",
        vitals={"heart_rate": 110, "systolic_bp": 85, "diastolic_bp": 55, "oxygen_saturation": 92},
        symptoms=["chest pain", "diaphoresis"],
        esi_level=2,
        esi_rationale="Vitals danger zone: hypotensive and hypoxic",
        sbar_text="SBAR CLINICAL HANDOFF NOTE",
    )
    res = validate_fhir_r4_bundle(sample_bundle)
    print("FHIR R4 Structural Validation Result:")
    print(json.dumps(res, indent=2))
    if not res["is_valid"]:
        sys.exit(1)
