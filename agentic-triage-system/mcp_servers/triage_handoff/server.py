"""triage-handoff MCP Server.

Wraps clinical handoff artifact generation and the tamper-evident audit ledger:
- generate_sbar: ED physician SBAR handoff report
- generate_fhir_bundle: HL7 FHIR R4 Transaction Bundle (base64 DocumentReference)
- append_audit_entry: hash-chained append-only encounter record (idempotent by case_id/step_id)
- verify_audit_chain: SHA-256 chain integrity verification

Resource:
- fhir://templates/sbar-v1: canonical SBAR template specification

Failure policy: Block release if audit write fails.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from agent.audit_logger import get_audit_logger
from agent.sbar_generator import generate_fhir_r4_bundle, generate_sbar_note

RO_ANNOTATIONS = ToolAnnotations(
    title="Read-Only Handoff Generator",
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

APPEND_ANNOTATIONS = ToolAnnotations(
    title="Append-Only Audit Write",
    read_only_hint=False,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

mcp = MCPServer(
    name="triage-handoff",
    version="1.0.0",
    instructions=(
        "Clinical handoff and audit-ledger MCP server. "
        "Generates SBAR notes and HL7 FHIR R4 Transaction Bundles, and appends "
        "idempotent SHA-256 hash-chained audit records."
    ),
)


@mcp.tool(annotations=RO_ANNOTATIONS)
def generate_sbar(
    patient_id: str,
    age: int,
    sex: str,
    chief_complaint: str,
    esi_level: int = 5,
    esi_rationale: str = "",
    vitals: Optional[Dict[str, Any]] = None,
    symptoms: Optional[List[str]] = None,
    comorbidities: Optional[List[str]] = None,
    red_flags: Optional[List[str]] = None,
    duration_days: float = 0.0,
    nurse_esi_level: Optional[int] = None,
    nurse_override_reason: Optional[str] = None,
    nurse_notes: Optional[str] = None,
) -> str:
    """Generate a standardized ED physician SBAR handoff report."""
    if not patient_id or len(patient_id) > 128:
        raise ValueError("patient_id must be between 1 and 128 characters")
    return generate_sbar_note(
        patient_id=patient_id,
        age=age,
        sex=sex,
        chief_complaint=chief_complaint,
        vitals=vitals,
        symptoms=symptoms,
        duration_days=duration_days,
        red_flags=red_flags,
        comorbidities=comorbidities,
        ai_esi_level=esi_level,
        ai_esi_rationale=esi_rationale,
        nurse_esi_level=nurse_esi_level,
        nurse_override_reason=nurse_override_reason,
        nurse_notes=nurse_notes,
    )


@mcp.tool(annotations=RO_ANNOTATIONS)
def generate_fhir_bundle(
    patient_id: str,
    age: int,
    sex: str,
    chief_complaint: str,
    esi_level: int = 5,
    esi_rationale: str = "",
    vitals: Optional[Dict[str, Any]] = None,
    symptoms: Optional[List[str]] = None,
    comorbidities: Optional[List[str]] = None,
    red_flags: Optional[List[str]] = None,
    duration_days: float = 0.0,
    sbar_text: str = "",
) -> Dict[str, Any]:
    """Generate an HL7 FHIR R4 Transaction Bundle with base64-encoded SBAR DocumentReference."""
    if not patient_id or len(patient_id) > 128:
        raise ValueError("patient_id must be between 1 and 128 characters")
    return generate_fhir_r4_bundle(
        patient_id=patient_id,
        age=age,
        sex=sex,
        chief_complaint=chief_complaint,
        vitals=vitals,
        symptoms=symptoms,
        comorbidities=comorbidities,
        red_flags=red_flags,
        duration_days=duration_days,
        esi_level=esi_level,
        esi_rationale=esi_rationale,
        sbar_text=sbar_text,
    )


@mcp.tool(annotations=APPEND_ANNOTATIONS)
def append_audit_entry(
    patient_id: str,
    chief_complaint: str,
    ai_esi: int,
    nurse_esi: int,
    case_id: str,
    step_id: str = "final_review",
    ai_rationale: str = "",
    override_reason: Optional[str] = None,
    nurse_notes: Optional[str] = None,
    reviewer_id: str = "",
    vitals: Optional[Dict[str, Any]] = None,
    symptoms: Optional[List[str]] = None,
    comorbidities: Optional[List[str]] = None,
    fhir_bundle_id: str = "",
) -> Dict[str, Any]:
    """Append an idempotent, SHA-256 hash-chained encounter record to the audit log."""
    if nurse_esi != ai_esi and not (override_reason and override_reason.strip()):
        raise ValueError("override_reason is mandatory when nurse_esi differs from ai_esi")
    idempotency_key = f"{case_id}:{step_id}"
    audit = get_audit_logger()
    return audit.log_encounter(
        patient_id=patient_id,
        chief_complaint=chief_complaint,
        ai_esi=ai_esi,
        nurse_esi=nurse_esi,
        ai_rationale=ai_rationale,
        override_reason=override_reason,
        nurse_notes=nurse_notes,
        reviewer_id=reviewer_id,
        vitals=vitals,
        symptoms=symptoms,
        comorbidities=comorbidities,
        fhir_bundle_id=fhir_bundle_id,
        idempotency_key=idempotency_key,
    )


@mcp.tool(annotations=RO_ANNOTATIONS)
def verify_audit_chain() -> Dict[str, Any]:
    """Verify SHA-256 hash chain integrity across the audit ledger."""
    return get_audit_logger().verify_chain()


@mcp.resource("fhir://templates/sbar-v1")
def get_sbar_template() -> str:
    """Canonical SBAR handoff report template structure."""
    return json.dumps(
        {
            "template_id": "sbar-v1",
            "sections": ["SITUATION", "BACKGROUND", "ASSESSMENT", "RECOMMENDATION"],
            "fhir_profile": "HL7 FHIR R4 Bundle (type=transaction)",
            "document_encoding": "base64Binary (text/plain; charset=utf-8)",
        },
        indent=2,
    )


def main() -> None:
    transport = os.environ.get("MCP_TRANSPORT", "stdio").strip().lower()
    if transport == "streamable-http":
        mcp.run(transport="streamable-http")
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
