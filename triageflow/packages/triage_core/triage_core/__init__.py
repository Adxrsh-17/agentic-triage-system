"""TriageCore: High-Reliability Multi-Tier Clinical Triage Decision-Support Engine.

Standardized clinical decision pipeline combining ESI v4 rules, windowed NegEx negation,
multi-tier fallback (Infermedica -> Groq -> Rules), and HL7 FHIR R4 interoperability.
"""

from triage_core.pipeline import TriagePipeline
from triage_core.rules import (
    RED_FLAG_PATTERNS,
    RESUSCITATION_PATTERNS,
    URGENT_PATTERNS,
    URGENT_TIER_RULES,
    check_red_flags,
    check_vital_danger_zones,
    detect_red_flags,
    is_negated,
    rule_risk,
)
from triage_core.sbar import generate_fhir_r4_bundle, generate_sbar_note
from triage_core.schemas import (
    IntakeResult,
    NodeProgressEvent,
    RiskLevel,
    RiskResult,
    TriageRequest,
    TriageResponse,
    Vitals,
    esi_to_risk_level,
    max_severity,
    risk_level_to_default_esi,
    severity_order,
)

__version__ = "0.1.0"
__all__ = [
    "IntakeResult",
    "NodeProgressEvent",
    "RED_FLAG_PATTERNS",
    "RESUSCITATION_PATTERNS",
    "RiskLevel",
    "RiskResult",
    "TriagePipeline",
    "TriageRequest",
    "TriageResponse",
    "URGENT_PATTERNS",
    "URGENT_TIER_RULES",
    "Vitals",
    "check_red_flags",
    "check_vital_danger_zones",
    "detect_red_flags",
    "esi_to_risk_level",
    "generate_fhir_r4_bundle",
    "generate_sbar_note",
    "is_negated",
    "max_severity",
    "risk_level_to_default_esi",
    "rule_risk",
    "severity_order",
]
