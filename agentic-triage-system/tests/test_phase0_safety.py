"""Phase 0 core safety-bug regression tests and Hypothesis property tests."""

from __future__ import annotations

import base64
from unittest.mock import patch

from hypothesis import given, settings, strategies as st

from agent.audit_logger import TriageAuditLogger
from agent.multi_agent import _check_esi_1_fast_path, extract_vitals_from_text
from agent.nodes.risk import run_hybrid_risk
from agent.rules import (
    check_vital_danger_zones,
    detect_red_flags,
    is_negated,
    normalize_temperature_c,
    rule_risk,
)
from agent.sbar_generator import generate_fhir_r4_bundle, generate_sbar_note
from agent.schemas import IntakeResult, RiskLevel, RiskResult, severity_order


class TestWordBoundaryAndExclusions:
    def test_glaucoma_does_not_trigger_coma_esi1(self):
        res = rule_risk("65yo male with history of glaucoma presents for eye drop refill", age=65)
        assert res.esi_level != 1
        assert "coma" not in res.red_flags

    def test_sarcoma_does_not_trigger_coma_esi1(self):
        res = rule_risk("Patient mentions history of soft tissue sarcoma removed 3 years ago", age=50)
        assert res.esi_level != 1
        assert "coma" not in res.red_flags

    def test_sleep_apnea_does_not_trigger_apnea_esi1(self):
        res = rule_risk("Patient uses CPAP for obstructive sleep apnea, presents with mild sore throat", age=48)
        assert res.esi_level != 1
        assert "apnea" not in res.red_flags

    def test_fast_path_also_ignores_glaucoma_and_sleep_apnea(self):
        is_esi1, _, _, _ = _check_esi_1_fast_path("history of glaucoma and sleep apnea, mild rash", {})
        assert is_esi1 is False


class TestVitalsAndTemperatureNormalization:
    def test_pain_score_10_over_10_not_parsed_as_bp(self):
        vitals = extract_vitals_from_text("Patient has ankle pain 10/10 after jogging")
        assert "sbp" not in vitals
        assert "dbp" not in vitals

    def test_explicit_bp_is_parsed(self):
        vitals = extract_vitals_from_text("BP 120/80, HR 78, SpO2 99%")
        assert vitals["sbp"] == 120
        assert vitals["dbp"] == 80
        assert vitals["hr"] == 78
        assert vitals["spo2"] == 99

    def test_temperature_normalization_f_to_c(self):
        assert normalize_temperature_c(101.3, "F") == 38.5
        assert normalize_temperature_c(102.2) == 39.0
        assert normalize_temperature_c(38.5, "C") == 38.5

    def test_pediatric_school_age_and_adolescent_brackets(self):
        # 10yo (school-age): HR 135 is danger ESI 2
        is_danger, trigs, esi = check_vital_danger_zones({"hr": 135}, age=10)
        assert is_danger is True
        assert esi == 2
        assert any("School-Age" in t for t in trigs)

        # 15yo (adolescent): HR 130 is danger ESI 2
        is_danger, trigs, esi = check_vital_danger_zones({"hr": 130}, age=15)
        assert is_danger is True
        assert esi == 2
        assert any("Adolescent" in t for t in trigs)


class TestNegationAndSafetyFloor:
    def test_has_not_eaten_does_not_negate_seizure(self):
        assert is_negated("seizure", "has not eaten all day and then had a seizure") is False
        res = rule_risk("has not eaten all day and then had a seizure", age=28)
        assert res.level == RiskLevel.EMERGENCY

    def test_no_sob_earlier_now_severe_sob(self):
        text = "no shortness of breath earlier, now severe shortness of breath"
        assert is_negated("shortness of breath", text) is False
        flags = detect_red_flags(text)
        assert "shortness of breath" in flags

    def test_llm_pertinent_negatives_cannot_suppress_red_flags(self):
        fake_llm_intake = IntakeResult(
            symptoms=["headache"],
            age=55,
            pertinent_negatives=["crushing chest pain", "shortness of breath"],
            source="llm",
        )
        res = rule_risk("Patient has crushing chest pain and shortness of breath", intake=fake_llm_intake, age=55)
        assert res.level == RiskLevel.EMERGENCY
        assert res.esi_level <= 2

    def test_llm_only_mode_blocked_without_eval_flag(self):
        mock_unsafe = RiskResult(
            level=RiskLevel.ROUTINE,
            esi_level=5,
            score=0.1,
            red_flags=[],
            rationale="unsafe mock",
            source="llm",
        )
        intake = IntakeResult(symptoms=["chest pain"], age=60)
        with patch.dict("os.environ", {"ALLOW_UNSAFE_LLM_ONLY_EVAL": "0"}):
            with patch("agent.nodes.risk._llm_assess_risk", return_value=mock_unsafe):
                res = run_hybrid_risk("crushing chest pain", intake=intake, mode="llm")
                assert res.level == RiskLevel.EMERGENCY


class TestAuditChainAndFHIR:
    def test_audit_hash_chain_and_idempotency(self, tmp_path):
        log_file = tmp_path / "audit.jsonl"
        logger = TriageAuditLogger.__new__(TriageAuditLogger)
        logger._initialized = False
        logger.__init__(log_path=str(log_file))

        r1 = logger.log_encounter(
            patient_id="PT-1",
            chief_complaint="mild cough",
            ai_esi=5,
            nurse_esi=5,
            idempotency_key="case1:final",
        )
        r1_dup = logger.log_encounter(
            patient_id="PT-1",
            chief_complaint="mild cough",
            ai_esi=5,
            nurse_esi=5,
            idempotency_key="case1:final",
        )
        assert r1["encounter_id"] == r1_dup["encounter_id"]
        assert logger.verify_chain()["valid"] is True

        # Tamper with payload and confirm detection
        logger._memory_logs[0]["chief_complaint"] = "tampered"
        assert logger.verify_chain()["valid"] is False

    def test_fhir_document_reference_is_base64_and_includes_red_flags(self):
        sbar = generate_sbar_note(
            patient_id="PT-2",
            age=50,
            sex="male",
            chief_complaint="chest pain",
            vitals={"temp": 38.5},
            red_flags=["crushing chest pain"],
            ai_esi_level=2,
        )
        assert "38.5°C" in sbar
        bundle = generate_fhir_r4_bundle(
            patient_id="PT-2",
            age=50,
            sex="male",
            chief_complaint="chest pain",
            red_flags=["crushing chest pain"],
            duration_days=2.0,
            esi_level=2,
            sbar_text=sbar,
        )
        doc_entries = [e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "DocumentReference"]
        assert len(doc_entries) == 1
        decoded = base64.b64decode(doc_entries[0]["content"][0]["attachment"]["data"]).decode("utf-8")
        assert decoded == sbar
        cond_texts = [e["resource"]["code"]["text"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Condition"]
        assert any("crushing chest pain" in t for t in cond_texts)


from agent.rules import (
    RED_FLAG_PATTERNS,
    RESUSCITATION_PATTERNS,
    URGENT_PATTERNS,
    rule_risk,
)

_CORPUS_PHRASES = list(dict.fromkeys(RESUSCITATION_PATTERNS + RED_FLAG_PATTERNS + URGENT_PATTERNS))
_COMPLAINT_STRATEGY = st.one_of(
    st.text(min_size=1, max_size=200),
    st.sampled_from(_CORPUS_PHRASES),
    st.tuples(
        st.sampled_from(["", "no ", "denies ", "history of ", "has not responded to voice, ", "apnea, unsure of dosage, "]),
        st.sampled_from(_CORPUS_PHRASES),
        st.sampled_from(["", ", but now severe shortness of breath", " two years ago", ", mother unsure of dosage"]),
    ).map(lambda parts: "".join(parts)),
)


class TestRuleSafetyProbes:
    def test_osa_exclusion_does_not_suppress_apnea_in_dosage(self):
        res = rule_risk("apnea, mother unsure of dosage", age=2)
        assert res.level == RiskLevel.EMERGENCY
        assert res.esi_level == 1

    def test_pseudo_negation_not_responded_does_not_suppress_unresponsive(self):
        res = rule_risk("has not responded to voice, unresponsive")
        assert res.level == RiskLevel.EMERGENCY
        assert res.esi_level == 1

    def test_morphological_variants_and_spanish_chest_pain(self):
        assert rule_risk("cyanotic and apneic").esi_level == 1
        assert rule_risk("child is seizing", age=5).esi_level == 2
        assert rule_risk("vomited blood").esi_level == 2
        assert rule_risk("dolor en el pecho").esi_level == 2

    def test_over_triage_historical_and_negated_oncology_fever(self):
        hist_res = rule_risk("History of stroke two years ago, medication refill")
        assert hist_res.level == RiskLevel.ROUTINE
        assert hist_res.esi_level == 5

        chemo_res = rule_risk("Chemotherapy patient, denies fever")
        assert chemo_res.level == RiskLevel.ROUTINE
        assert chemo_res.esi_level == 5

    def test_routine_single_resource_returns_esi_4(self):
        res = rule_risk("minor ankle sprain after walking")
        assert res.level == RiskLevel.ROUTINE
        assert res.esi_level == 4


@given(
    complaint=_COMPLAINT_STRATEGY,
    llm_level=st.sampled_from([RiskLevel.ROUTINE, RiskLevel.URGENT, RiskLevel.EMERGENCY]),
    age=st.integers(min_value=0, max_value=120),
)
@settings(max_examples=120, deadline=None)
def test_property_final_level_never_below_rules_floor(complaint: str, llm_level: RiskLevel, age: int):
    """Invariant: final_level >= rule_level across keyword corpus, negation templates, and arbitrary text."""
    intake = IntakeResult(symptoms=[], age=age)
    rule_res = rule_risk(text=complaint, intake=intake, age=age)
    mock_llm = RiskResult(
        level=llm_level,
        esi_level=5 if llm_level == RiskLevel.ROUTINE else (3 if llm_level == RiskLevel.URGENT else 2),
        score=0.5,
        red_flags=[],
        rationale="property test mock",
        source="llm",
    )
    with patch("agent.nodes.risk._llm_assess_risk", return_value=mock_llm):
        final_res = run_hybrid_risk(chief_complaint=complaint, intake=intake, mode="hybrid")
    assert severity_order(final_res.level) >= severity_order(rule_res.level)
