"""triage-rules MCP Server (offline, zero secrets).

Wraps the deterministic safety-floor functions from `agent/rules.py`:
- assess_acuity: raw text + age + vitals -> RiskResult (NEVER accepts LLM-extracted negatives)
- detect_red_flags: raw text -> list of affirmative red flags
- check_vitals: vitals + age -> danger-zone evaluation

Resource:
- rules://ruleset/{version}: read-only JSON view of the active deterministic ruleset

Transport:
- stdio (default) or streamable-http (via MCP_TRANSPORT env var)
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from agent.rules import (
    ESI_1_THRESHOLDS,
    RED_FLAG_PATTERNS,
    RESUSCITATION_PATTERNS,
    RULESET_VERSION,
    URGENT_PATTERNS,
    URGENT_TIER_RULES,
    check_vital_danger_zones,
    detect_red_flags,
    rule_risk,
)
from agent.schemas import RiskResult

RO_ANNOTATIONS = ToolAnnotations(
    title="Read-Only Deterministic Rule Evaluation",
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)

mcp = MCPServer(
    name="triage-rules",
    version=RULESET_VERSION,
    instructions=(
        "Deterministic emergency triage safety-floor server. "
        "Zero external API calls, zero secrets. Raw patient text only; "
        "LLM-extracted pertinent negatives are never accepted for suppression."
    ),
)


class AssessAcuityInput(BaseModel):
    complaint: str = Field(..., min_length=1, max_length=4000, description="Raw patient chief complaint text")
    age: int = Field(30, ge=0, le=125, description="Patient age in years")
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Objective vital signs (spo2, hr, sbp, dbp, rr, temp, temp_unit, gcs)")


class CheckVitalsInput(BaseModel):
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Objective vital signs dict")
    age: int = Field(30, ge=0, le=125, description="Patient age in years")


@mcp.tool(annotations=RO_ANNOTATIONS)
def assess_acuity(complaint: str, age: int = 30, vitals: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Evaluate deterministic safety-floor acuity from raw complaint text, age, and vitals.

    Never accepts LLM-extracted pertinent_negatives so downstream model errors
    cannot suppress critical red flags across the MCP boundary.
    """
    validated = AssessAcuityInput(complaint=complaint, age=age, vitals=vitals or {})
    result: RiskResult = rule_risk(
        text=validated.complaint,
        intake=None,
        vitals=validated.vitals,
        age=validated.age,
    )
    payload = result.model_dump(mode="json")
    payload["ruleset_version"] = RULESET_VERSION
    return payload


@mcp.tool(annotations=RO_ANNOTATIONS)
def detect_red_flags_tool(complaint: str) -> List[str]:
    """Extract affirmative emergency red-flag keywords from raw patient complaint text."""
    if not complaint or len(complaint) > 4000:
        raise ValueError("complaint must be between 1 and 4000 characters")
    return detect_red_flags(complaint, pertinent_negatives=None, allow_external_negatives=False)


@mcp.tool(annotations=RO_ANNOTATIONS)
def check_vitals_tool(vitals: Dict[str, Any], age: int = 30) -> Dict[str, Any]:
    """Evaluate objective vital signs against age-stratified ESI v4 danger-zone thresholds."""
    validated = CheckVitalsInput(vitals=vitals or {}, age=age)
    is_danger, triggers, min_esi = check_vital_danger_zones(validated.vitals, age=validated.age)
    return {
        "is_danger": is_danger,
        "triggers": triggers,
        "min_esi": min_esi,
        "age": validated.age,
        "ruleset_version": RULESET_VERSION,
    }


@mcp.resource("rules://ruleset/{version}")
def get_ruleset_resource(version: str) -> str:
    """Read-only versioned snapshot of the active deterministic triage ruleset."""
    if version not in (RULESET_VERSION, "latest", "current"):
        raise ValueError(f"Unknown ruleset version '{version}'. Active version: {RULESET_VERSION}")
    return json.dumps(
        {
            "version": RULESET_VERSION,
            "esi_1_thresholds": ESI_1_THRESHOLDS,
            "resuscitation_patterns": RESUSCITATION_PATTERNS,
            "red_flag_patterns": RED_FLAG_PATTERNS,
            "urgent_patterns": URGENT_PATTERNS,
            "urgent_tier_categories": list(URGENT_TIER_RULES.keys()),
            "accepts_llm_negatives": False,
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
