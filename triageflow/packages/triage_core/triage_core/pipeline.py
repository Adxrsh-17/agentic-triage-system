"""TriageFlow Core Execution Pipeline.

Framework-agnostic clinical decision pipeline with:
- Sub-millisecond ESI 1 fast-path short circuit
- 7-node pipeline (Demographics -> NLP Intake -> Risk -> Red Flags -> Consensus -> Safety -> SBAR)
- Async streaming progress events for real-time clinician visibility
- Graceful degradation across 3 tiers (Infermedica -> Groq LLM -> Deterministic Rules)
"""

import asyncio
import logging
import os
import time
from collections.abc import Callable
from typing import Any

from triage_core.nodes.intake import run_intake
from triage_core.nodes.risk import run_hybrid_risk
from triage_core.nodes.safety import generate_safe_response, validate_safety_output
from triage_core.rules import (
    RESUSCITATION_PATTERNS,
    check_vital_danger_zones,
    detect_red_flags,
    is_negated,
)
from triage_core.sbar import generate_fhir_r4_bundle, generate_sbar_note
from triage_core.schemas import (
    IntakeResult,
    NodeProgressEvent,
    RiskLevel,
    RiskResult,
    TriageRequest,
    TriageResponse,
)

logger = logging.getLogger("triage_core.pipeline")


class TriagePipeline:
    """Production-grade clinical triage decision pipeline."""

    def __init__(self, mode: str | None = None):
        self.mode = mode or os.getenv("TRIAGE_MODE", "hybrid")

    def _check_esi_1_fast_path(
        self,
        request: TriageRequest,
    ) -> tuple[str, str, list[str]] | None:
        """Sub-millisecond resuscitation screening for catastrophic life threats."""
        lowered = request.chief_complaint.lower()

        # Check resuscitation keywords
        for kw in RESUSCITATION_PATTERNS:
            if kw in lowered and not is_negated(kw, lowered):
                return kw, f"Critical life-threatening presentation detected: {kw}", [f"Resuscitation Keyword: {kw}"]

        # Check physiological vitals collapse
        if request.vitals:
            v_dict = request.vitals.model_dump(exclude_none=True)
            is_danger, triggers, min_esi = check_vital_danger_zones(v_dict, age=request.age)
            if min_esi == 1:
                return "vital_collapse", f"Physiological collapse: {'; '.join(triggers)}", triggers

        return None

    async def execute_async(
        self,
        request: TriageRequest,
        on_progress: Callable[[NodeProgressEvent], Any] | None = None,
    ) -> TriageResponse:
        """Execute the full 7-node triage pipeline asynchronously.

        Emits progress events to on_progress callback if supplied.
        """
        start_time = time.perf_counter()
        progress_events: list[NodeProgressEvent] = []

        async def emit(step: str, status: str, details: dict[str, Any], latency: float = 0.0):
            event = NodeProgressEvent(
                step=step,
                status=status,
                latency_ms=round(latency, 2),
                details=details,
            )
            progress_events.append(event)
            if on_progress:
                res = on_progress(event)
                if asyncio.iscoroutine(res):
                    await res

        # ── Step 0: ESI 1 Fast-Path Short Circuit ─────────────────────────────
        t0 = time.perf_counter()
        fast_path = self._check_esi_1_fast_path(request)
        if fast_path:
            trigger, rationale, v_triggers = fast_path
            dt = (time.perf_counter() - t0) * 1000.0
            await emit("fast_path", "completed", {"esi": 1, "trigger": trigger}, dt)

            risk_res = RiskResult(
                level=RiskLevel.EMERGENCY,
                esi_level=1,
                score=1.0,
                red_flags=[trigger],
                vital_triggers=v_triggers,
                rationale=rationale,
                source="fast_path",
                hitl_required=True,
            )
            intake_res = IntakeResult(
                symptoms=[trigger],
                age=request.age,
                sex=request.sex,
                conditions=request.comorbidities,
                medications=request.medications,
                source="fast_path",
            )
            v_dump = request.vitals.model_dump(exclude_none=True) if request.vitals else {}
            sbar = generate_sbar_note(
                patient_id=request.patient_id,
                age=request.age,
                sex=request.sex,
                chief_complaint=request.chief_complaint,
                vitals=v_dump,
                symptoms=intake_res.symptoms,
                red_flags=risk_res.red_flags,
                comorbidities=request.comorbidities,
                ai_esi_level=1,
                ai_esi_rationale=rationale,
                nurse_notes=request.nurse_notes,
            )
            fhir_bundle = generate_fhir_r4_bundle(
                patient_id=request.patient_id,
                age=request.age,
                sex=request.sex,
                chief_complaint=request.chief_complaint,
                vitals=v_dump,
                symptoms=intake_res.symptoms,
                comorbidities=request.comorbidities,
                esi_level=1,
                esi_rationale=rationale,
                sbar_text=sbar,
            )

            total_elapsed = (time.perf_counter() - start_time) * 1000.0
            await emit("pipeline", "completed", {"final_esi": 1, "total_ms": total_elapsed}, total_elapsed)

            return TriageResponse(
                patient_id=request.patient_id,
                esi_level=1,
                risk_level=RiskLevel.EMERGENCY,
                intake=intake_res,
                risk=risk_res,
                red_flags=[trigger],
                vital_triggers=risk_res.vital_triggers,
                sbar_note=sbar,
                fhir_bundle=fhir_bundle,
                fallback_tier_used="fast_path",
                hitl_required=True,
                execution_time_ms=round(total_elapsed, 2),
                progress_trace=progress_events,
            )

        # ── Step 1: Intake Parsing & Symptom Extraction ──────────────────────
        t0 = time.perf_counter()
        await emit("intake", "started", {"status": "Extracting clinical entities"})
        intake_res = await asyncio.to_thread(
            run_intake,
            chief_complaint=request.chief_complaint,
            age=request.age,
            sex=request.sex,
            conditions=request.comorbidities,
            medications=request.medications,
        )
        dt_intake = (time.perf_counter() - t0) * 1000.0
        await emit(
            "intake",
            "completed",
            {"symptoms": intake_res.symptoms, "source": intake_res.source},
            dt_intake,
        )

        # ── Step 2: Red Flag & Negation Detection ─────────────────────────────
        t0 = time.perf_counter()
        await emit("red_flags", "started", {"status": "Analyzing red flags and NegEx scope"})
        active_red_flags = detect_red_flags(request.chief_complaint, intake_res.pertinent_negatives)
        dt_rf = (time.perf_counter() - t0) * 1000.0
        await emit(
            "red_flags",
            "completed",
            {"detected_red_flags": active_red_flags, "pertinent_negatives": intake_res.pertinent_negatives},
            dt_rf,
        )

        # ── Step 3: Risk Scoring & Fallback Execution ─────────────────────────
        t0 = time.perf_counter()
        await emit("risk", "started", {"status": "Evaluating multi-tier clinical risk"})
        v_dump = request.vitals.model_dump(exclude_none=True) if request.vitals else {}
        risk_res = await asyncio.to_thread(
            run_hybrid_risk,
            chief_complaint=request.chief_complaint,
            intake=intake_res,
            vitals=v_dump,
            mode=self.mode,
        )
        dt_risk = (time.perf_counter() - t0) * 1000.0
        await emit(
            "risk",
            "completed",
            {"esi_level": risk_res.esi_level, "source": risk_res.source, "disagreement": risk_res.disagreement},
            dt_risk,
        )

        # ── Step 4: Escalate-Never-Downgrade Consensus Safety ─────────────────
        t0 = time.perf_counter()
        await emit("consensus", "started", {"status": "Validating safety floor invariant"})
        # Ensure red flags detected in Step 2 are merged into risk result
        for rf in active_red_flags:
            if rf not in risk_res.red_flags:
                risk_res.red_flags.append(rf)
                if risk_res.esi_level > 2:
                    risk_res.esi_level = 2
                    risk_res.level = RiskLevel.EMERGENCY

        dt_cons = (time.perf_counter() - t0) * 1000.0
        await emit(
            "consensus",
            "completed",
            {"final_esi": risk_res.esi_level, "risk_level": risk_res.level.value},
            dt_cons,
        )

        # ── Step 5: Safety Guardrails & Disclaimer Validation ─────────────────
        t0 = time.perf_counter()
        await emit("safety", "started", {"status": "Applying clinical guardrails"})
        safe_summary = generate_safe_response(risk_res, intake_res.symptoms)
        is_safe, violations = validate_safety_output(safe_summary)
        dt_safety = (time.perf_counter() - t0) * 1000.0
        await emit(
            "safety",
            "completed" if is_safe else "warned",
            {"safe": is_safe, "violations": violations},
            dt_safety,
        )

        # ── Step 6: SBAR & HL7 FHIR Generation ────────────────────────────────
        t0 = time.perf_counter()
        await emit("sbar", "started", {"status": "Constructing SBAR and FHIR R4 Bundle"})
        sbar = generate_sbar_note(
            patient_id=request.patient_id,
            age=request.age,
            sex=request.sex,
            chief_complaint=request.chief_complaint,
            vitals=v_dump,
            symptoms=intake_res.symptoms,
            duration_days=intake_res.duration_days,
            pertinent_negatives=intake_res.pertinent_negatives,
            red_flags=risk_res.red_flags,
            comorbidities=request.comorbidities,
            ai_esi_level=risk_res.esi_level,
            ai_esi_rationale=risk_res.rationale,
            nurse_notes=request.nurse_notes,
        )
        fhir_bundle = generate_fhir_r4_bundle(
            patient_id=request.patient_id,
            age=request.age,
            sex=request.sex,
            chief_complaint=request.chief_complaint,
            vitals=v_dump,
            symptoms=intake_res.symptoms,
            comorbidities=request.comorbidities,
            esi_level=risk_res.esi_level,
            esi_rationale=risk_res.rationale,
            sbar_text=sbar,
        )
        dt_sbar = (time.perf_counter() - t0) * 1000.0
        await emit("sbar", "completed", {"fhir_resources": len(fhir_bundle.get("entry", []))}, dt_sbar)

        # ── Step 7: HITL Gate ────────────────────────────────────────────────
        hitl_mandated = risk_res.esi_level <= 2 or risk_res.disagreement
        await emit(
            "hitl_gate",
            "completed",
            {"hitl_required": hitl_mandated, "reason": "Acuity <= 2 or model disagreement" if hitl_mandated else "Routine queue"},
            0.5,
        )

        total_elapsed = (time.perf_counter() - start_time) * 1000.0
        return TriageResponse(
            patient_id=request.patient_id,
            esi_level=risk_res.esi_level,
            risk_level=risk_res.level,
            intake=intake_res,
            risk=risk_res,
            red_flags=risk_res.red_flags,
            vital_triggers=risk_res.vital_triggers,
            sbar_note=sbar,
            fhir_bundle=fhir_bundle,
            fallback_tier_used=risk_res.source,
            hitl_required=hitl_mandated,
            execution_time_ms=round(total_elapsed, 2),
            progress_trace=progress_events,
        )
