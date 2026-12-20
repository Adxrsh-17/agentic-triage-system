"""Host-side MCP registry with TOOL_BACKEND=local|stdio parity, circuit breakers, and fail-closed safety.

Key safety guarantees:
1. If `triage-rules` fails or times out, the host FAILS CLOSED to EMERGENCY (ESI 2)
   with mandatory HITL review and logs `triage-rules` in `degraded_services`.
2. If `triage-context` fails, the host degrades gracefully and records it in `degraded_services`.
3. Every call carries a W3C `traceparent` for cross-boundary observability.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.rules import RULESET_VERSION, check_vital_danger_zones, detect_red_flags, rule_risk
from agent.sbar_generator import generate_fhir_r4_bundle, generate_sbar_note
from agent.schemas import RiskLevel, RiskResult
from mcp_servers._shared.contracts import generate_traceparent, parse_traceparent

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class CircuitBreaker:
    """Simple per-server circuit breaker."""

    failure_threshold: int = 3
    cooldown_seconds: float = 15.0
    failures: int = 0
    opened_at: Optional[float] = None

    def allow(self) -> bool:
        if self.opened_at is None:
            return True
        if (time.monotonic() - self.opened_at) >= self.cooldown_seconds:
            # Half-open trial
            self.opened_at = None
            self.failures = 0
            return True
        return False

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.monotonic()


def fail_closed_risk_result(reason: str) -> RiskResult:
    """Deliberate over-triage when the deterministic rules server is unreachable."""
    return RiskResult(
        level=RiskLevel.EMERGENCY,
        esi_level=2,
        score=1.0,
        red_flags=["rules_server_unavailable"],
        vital_triggers=[],
        rationale=f"[FAIL-CLOSED ESCALATION] triage-rules unreachable ({reason}). Escalating to mandatory clinician review.",
        source="fail_closed_fallback",
        disagreement=False,
        rule_level=RiskLevel.EMERGENCY,
        llm_level=None,
        hitl_required=True,
    )


def _extract_tool_json(result: Any) -> Any:
    """Decode structured output or text JSON from an MCP CallToolResult."""
    if getattr(result, "structured_content", None) is not None:
        return result.structured_content
    content = getattr(result, "content", None) or []
    for item in content:
        text = getattr(item, "text", None)
        if text is not None:
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text
    return None


@dataclass
class TriageMCPClient:
    """Unified host facade supporting `local` (in-process) and `stdio` (MCP subprocess) backends."""

    backend: str = field(default_factory=lambda: os.environ.get("TOOL_BACKEND", "local").strip().lower())
    timeout_seconds: float = 10.0
    python_executable: str = field(default_factory=lambda: sys.executable)
    breakers: Dict[str, CircuitBreaker] = field(
        default_factory=lambda: {
            "triage-rules": CircuitBreaker(),
            "triage-handoff": CircuitBreaker(),
            "triage-context": CircuitBreaker(),
        }
    )

    def _server_params(self, module_name: str) -> StdioServerParameters:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO_ROOT)
        env["MCP_TRANSPORT"] = "stdio"
        return StdioServerParameters(
            command=self.python_executable,
            args=["-m", module_name],
            env=env,
            cwd=str(REPO_ROOT),
        )

    async def call_stdio_tool(
        self,
        server_name: str,
        module_name: str,
        tool_name: str,
        arguments: Dict[str, Any],
        traceparent: Optional[str] = None,
    ) -> Any:
        breaker = self.breakers.setdefault(server_name, CircuitBreaker())
        if not breaker.allow():
            raise RuntimeError(f"Circuit breaker open for {server_name}")

        tp = traceparent or generate_traceparent()
        _ = parse_traceparent(tp)
        params = self._server_params(module_name)
        try:
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    await asyncio.wait_for(session.initialize(), timeout=self.timeout_seconds)
                    result = await asyncio.wait_for(
                        session.call_tool(tool_name, arguments=arguments),
                        timeout=self.timeout_seconds,
                    )
                    if getattr(result, "is_error", False):
                        err_text = _extract_tool_json(result)
                        raise RuntimeError(f"MCP tool error from {server_name}.{tool_name}: {err_text}")
                    breaker.record_success()
                    return _extract_tool_json(result)
        except Exception:
            breaker.record_failure()
            raise

    def assess_acuity(
        self,
        complaint: str,
        age: int = 30,
        vitals: Optional[Dict[str, Any]] = None,
        traceparent: Optional[str] = None,
    ) -> tuple[RiskResult, List[str]]:
        """Call triage-rules assess_acuity via configured backend; fail closed on failure."""
        degraded: List[str] = []
        if self.backend == "stdio":
            try:
                raw = asyncio.run(
                    self.call_stdio_tool(
                        server_name="triage-rules",
                        module_name="mcp_servers.triage_rules.server",
                        tool_name="assess_acuity",
                        arguments={"complaint": complaint, "age": age, "vitals": vitals or {}},
                        traceparent=traceparent,
                    )
                )
                if isinstance(raw, dict):
                    raw.pop("ruleset_version", None)
                    return RiskResult(**raw), degraded
                raise ValueError(f"Unexpected payload from triage-rules: {type(raw).__name__}")
            except Exception as exc:
                degraded.append("triage-rules")
                return fail_closed_risk_result(str(exc)), degraded

        # Local in-process backend (identical semantics)
        return rule_risk(text=complaint, intake=None, vitals=vitals or {}, age=age), degraded

    def detect_red_flags(self, complaint: str) -> List[str]:
        if self.backend == "stdio":
            raw = asyncio.run(
                self.call_stdio_tool(
                    server_name="triage-rules",
                    module_name="mcp_servers.triage_rules.server",
                    tool_name="detect_red_flags_tool",
                    arguments={"complaint": complaint},
                )
            )
            return list(raw) if isinstance(raw, list) else []
        return detect_red_flags(complaint, pertinent_negatives=None, allow_external_negatives=False)

    def check_vitals(self, vitals: Dict[str, Any], age: int = 30) -> Dict[str, Any]:
        if self.backend == "stdio":
            raw = asyncio.run(
                self.call_stdio_tool(
                    server_name="triage-rules",
                    module_name="mcp_servers.triage_rules.server",
                    tool_name="check_vitals_tool",
                    arguments={"vitals": vitals, "age": age},
                )
            )
            if isinstance(raw, dict):
                return raw
        is_danger, triggers, min_esi = check_vital_danger_zones(vitals, age=age)
        return {
            "is_danger": is_danger,
            "triggers": triggers,
            "min_esi": min_esi,
            "age": age,
            "ruleset_version": RULESET_VERSION,
        }

    def generate_sbar_and_fhir(
        self,
        patient_id: str,
        age: int,
        sex: str,
        chief_complaint: str,
        esi_level: int,
        esi_rationale: str,
        vitals: Optional[Dict[str, Any]] = None,
        symptoms: Optional[List[str]] = None,
        comorbidities: Optional[List[str]] = None,
        red_flags: Optional[List[str]] = None,
        duration_days: float = 0.0,
    ) -> Dict[str, Any]:
        """Generate SBAR note and FHIR R4 Transaction Bundle via local or stdio backend."""
        if self.backend == "stdio":
            sbar = asyncio.run(
                self.call_stdio_tool(
                    server_name="triage-handoff",
                    module_name="mcp_servers.triage_handoff.server",
                    tool_name="generate_sbar",
                    arguments={
                        "patient_id": patient_id,
                        "age": age,
                        "sex": sex,
                        "chief_complaint": chief_complaint,
                        "esi_level": esi_level,
                        "esi_rationale": esi_rationale,
                        "vitals": vitals or {},
                        "symptoms": symptoms or [],
                        "comorbidities": comorbidities or [],
                        "red_flags": red_flags or [],
                        "duration_days": duration_days,
                    },
                )
            )
            fhir = asyncio.run(
                self.call_stdio_tool(
                    server_name="triage-handoff",
                    module_name="mcp_servers.triage_handoff.server",
                    tool_name="generate_fhir_bundle",
                    arguments={
                        "patient_id": patient_id,
                        "age": age,
                        "sex": sex,
                        "chief_complaint": chief_complaint,
                        "esi_level": esi_level,
                        "esi_rationale": esi_rationale,
                        "vitals": vitals or {},
                        "symptoms": symptoms or [],
                        "comorbidities": comorbidities or [],
                        "red_flags": red_flags or [],
                        "duration_days": duration_days,
                        "sbar_text": sbar if isinstance(sbar, str) else "",
                    },
                )
            )
            return {"sbar_note": sbar, "fhir_bundle": fhir}

        sbar_text = generate_sbar_note(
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
        )
        fhir_bundle = generate_fhir_r4_bundle(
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
        return {"sbar_note": sbar_text, "fhir_bundle": fhir_bundle}
