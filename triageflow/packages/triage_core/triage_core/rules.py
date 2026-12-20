"""Deterministic Clinical Safety Floor & Emergency Red-Flag Rule Engine.

Implements:
- Compiled emergency red-flag patterns
- Windowed NegEx scope resolution with conjunction and clause boundary parsing
- ESI v4 age-stratified pediatric physiological bounds
- rule_risk: Deterministic baseline risk scorer enforcing the safety floor
- detect_red_flags: Red flag extractor with negation filtering
"""

import re
from typing import Any

from triage_core.schemas import IntakeResult, RiskLevel, RiskResult

# ── Red-Flag Knowledge Base ──────────────────────────────────────────────────

RED_FLAG_PATTERNS: list[str] = [
    "chest pain",
    "crushing chest pain",
    "stabbing chest pain",
    "pain in chest",
    "chest pain radiating",
    "radiating to left arm",
    "radiating to jaw",
    "thunderclap headache",
    "worst headache of life",
    "facial droop",
    "face drooping",
    "slurred speech",
    "arm weakness",
    "one-sided weakness",
    "hemiparesis",
    "cyanosis",
    "blue lips",
    "stridor",
    "inspiratory stridor",
    "hemoptysis",
    "coughing blood",
    "hematemesis",
    "vomiting blood",
    "anaphylaxis",
    "loss of consciousness",
    "unconscious",
    "unresponsive",
    "comatose",
    "coma",
    "antifreeze",
    "ethylene glycol",
    "overdose",
    "suicide",
    "suicidal",
    "toxic ingestion",
    "vision loss",
    "loss of vision",
    "crepitus",
    "fournier",
    "necrotizing",
    "kehr",
    "lipase",
    "testicular torsion",
    "testicular pain",
    "high-riding testis",
    "absent cremasteric",
    "ectopic pregnancy",
    "pelvic pain and vaginal bleeding",
    "vaginal bleeding and pelvic pain",
    "pregnant with pelvic pain",
    "pregnancy with pelvic pain",
    "arterial bleed",
    "exsanguinating",
    "tension pneumothorax",
    "tracheal deviation",
    "decerebrate",
    "decorticate",
    "aortic dissection",
    "tearing chest pain",
    "tearing back pain",
    "tearing interscapular",
    "interscapular pain",
    "pulsatile mass",
    "pulsatile groin",
    "expanding mass",
    "acute limb ischemia",
    "pelvic inflammatory disease",
    "cervical motion tenderness",
    "நெஞ்சு வலி",
    "மார் வலி",
    "மூச்சுத்திணறல்",
    "சுயநினைவின்மை",
    "அதிக ரத்தப்போக்கு",
]

RESUSCITATION_PATTERNS: list[str] = [
    "loss of consciousness",
    "unconscious",
    "unresponsive",
    "comatose",
    "coma",
    "cardiac arrest",
    "respiratory arrest",
    "apnea",
    "pulseless",
    "agonal",
    "anaphylactic shock",
    "severe hypoglycemia",
    "glucometer reading low",
    "glucometer reading 'low'",
    "exsanguinating",
    "arterial bleed",
    "uncontrolled bleeding",
    "tension pneumothorax",
    "tracheal deviation",
]

URGENT_PATTERNS: list[str] = [
    "fever",
    "vomiting",
    "abdominal pain",
    "asthma",
    "wheezing",
    "dysuria",
    "burning urination",
    "headache",
    "migraine",
    "fracture",
    "deformity",
    "laceration",
    "cut requiring stitches",
    "deep cut",
    "cellulitis",
    "abscess",
    "flank pain",
]

URGENT_TIER_RULES: dict[str, list[str]] = {
    "subacute_infection": [
        "persistent fever",
        "fever for 3 days",
        "fever for 4 days",
        "fever for 5 days",
        "foul-smelling urine",
        "productive cough",
        "yellow sputum",
        "green sputum",
        "swollen and red",
        "redness and warmth",
        "peritonsillar",
        "trismus",
        "hot potato",
    ],
    "acute_musculoskeletal_trauma": [
        "unable to bear weight",
        "bony tenderness",
        "twisted ankle",
        "malleolus",
        "severe sprain",
        "swelling and ecchymosis",
        "hip pain",
        "fell on ice",
    ],
    "abdominal_gastrointestinal": [
        "right upper quadrant",
        "murphy sign",
        "murphy's sign",
        "postprandial pain",
        "bloody bowel movements",
        "bloody stool",
        "blood in stool",
        "rectal bleeding",
        "ulcerative colitis",
        "diverticulitis",
        "cholecystitis",
        "pancreatitis",
    ],
    "vascular_thromboembolic": [
        "calf swelling",
        "warmth in calf",
        "calf tenderness",
        "deep vein thrombosis",
        "dvt",
        "unilateral leg swelling",
        "in left calf",
        "in right calf",
        "in calf",
        "leg is swollen",
    ],
    "genitourinary_renal": [
        "gross hematuria",
        "blood clots in urine",
        "passage of blood clots",
        "blood in urine",
    ],
    "cardiopulmonary_pleuritic": [
        "pleuritic chest pain",
        "pleuritic pain",
        "pleuritic",
        "friction rub",
        "pericarditis",
    ],
    "neurological_subacute": [
        "progressive confusion",
        "altered mental",
        "new confusion",
    ],
}


# ── NegEx Scope Resolution ───────────────────────────────────────────────────

def is_negated(keyword: str, text: str, pertinent_negatives: list[str] | None = None) -> bool:
    """Evaluate whether a clinical symptom or red flag is explicitly negated in text.

    Uses windowed NegEx matching across coordinated conjunctions ('or', 'and', commas),
    Tamil language post-positional negations ('இல்லை', 'கிடையாது'), double-negation guards,
    and resolution checks ('fever resolved'), while halting scope propagation at
    adversative boundaries ('but', 'however', 'except', 'yet').
    """
    if pertinent_negatives:
        for neg in pertinent_negatives:
            if keyword.lower() in neg.lower():
                return True

    # 1. Double negation guards: "cannot rule out chest pain" is affirmative risk
    double_neg_pattern = (
        rf"(?:cannot|can't|unable to|not)\s+(?:rule out|exclude)\s+"
        rf"(?:[a-zA-Z0-9_,-]+\s+){{0,3}}{re.escape(keyword)}"
    )
    if re.search(double_neg_pattern, text, re.IGNORECASE):
        return False

    # 2. Tamil language negation (suffix 'இல்லை', 'கிடையாது', or prefix 'மறுக்கிறார்')
    tamil_post_neg = rf"{re.escape(keyword)}\s*(?:இல்லை|கிடையாது|மறுக்கிறார்|தெரியவில்லை)"
    if re.search(tamil_post_neg, text):
        return True
    tamil_pre_neg = rf"(?:இல்லை|மறுக்கிறார்)\s*{re.escape(keyword)}"
    if re.search(tamil_pre_neg, text):
        return True

    # 3. Post-symptom negation (e.g. 'chest pain: none', 'shortness of breath is absent')
    post_neg = rf"{re.escape(keyword)}\s*(?::|is|was)?\s*(?:none|denied|ruled out|negative|absent)"
    if re.search(post_neg, text, re.IGNORECASE):
        return True

    # 4. Preceding English negation with windowed span
    pattern = (
        rf"(?:denies|deny|denied|no|not|without|negative for|rules? out|not experiencing|zero)\s+"
        rf"(?:[a-zA-Z0-9_,-]+\s+){{0,5}}{re.escape(keyword)}"
    )
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        matched_str = match.group(0).lower()
        if not any(b in matched_str for b in [" but ", " however ", " except ", " although ", " yet "]):
            return True

    # 5. Resolution / post-negation (e.g. 'fever resolved', 'pain subsided')
    post_pattern = (
        rf"{re.escape(keyword)}\s+(?:has\s+)?(?:resolved|subsided|gone|disappeared|stopped|cleared)"
    )
    if re.search(post_pattern, text, re.IGNORECASE):
        return True

    return False


def detect_red_flags(text: str, pertinent_negatives: list[str] | None = None) -> list[str]:
    """Extract affirmative red flag keywords, filtering out any negated mentions."""
    lowered = text.lower()
    flags = []
    for rf in RED_FLAG_PATTERNS:
        if rf in lowered:
            if not is_negated(rf, lowered, pertinent_negatives):
                flags.append(rf)
    return flags


def check_red_flags(text: str, *args: Any, **kwargs: Any) -> list[str]:
    """Compatibility wrapper around detect_red_flags."""
    pertinent_negatives = kwargs.get("pertinent_negatives")
    if pertinent_negatives is None:
        if len(args) == 1:
            pertinent_negatives = args[0]
        elif len(args) >= 2:
            pertinent_negatives = args[1]
    return detect_red_flags(text, pertinent_negatives)


# ── Physiological Vital Signs Danger Zones ───────────────────────────────────

def check_vital_danger_zones(
    vitals: dict[str, Any],
    age: int | None = None,
) -> tuple[bool, list[str], int]:
    """Evaluate objective vital signs against ESI v4 physiological bounds.

    Returns:
        (is_danger, trigger_descriptions, max_acuity_esi)
    """
    if not vitals:
        return False, [], 5

    triggers: list[str] = []
    is_danger = False
    min_esi = 5

    def _fmt_num(val: float, unit: str = "") -> str:
        s = f"{int(val)}" if val.is_integer() else f"{val:.1f}"
        if unit == "%":
            return f"{s}%"
        return f"{s} {unit}".strip()

    def _get_val(*keys: str) -> float | None:
        for k in keys:
            v = vitals.get(k)
            if v is not None:
                try:
                    return float(v)
                except (ValueError, TypeError):
                    continue
        return None

    spo2 = _get_val("spo2", "oxygen_saturation")
    hr = _get_val("hr", "heart_rate")
    sbp = _get_val("sbp", "systolic_bp")
    rr = _get_val("rr", "respiratory_rate")
    temp = _get_val("temp", "temperature_c")
    pt_age = age if age is not None else 30

    # 1. Critical Physiological Collapse (ESI 1)
    if spo2 is not None and spo2 < 90:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Critical Hypoxia (SpO2 {_fmt_num(spo2, '%')} < 90%)")

    if hr is not None and hr < 35:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Profound Bradycardia (HR {_fmt_num(hr, 'bpm')} < 35)")

    if sbp is not None and 0 < sbp < 70:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Decompensated Shock (SBP {_fmt_num(sbp, 'mmHg')} < 70)")

    # 2. Emergent Danger Zones (ESI 2)
    if spo2 is not None and 90 <= spo2 <= 92:
        is_danger = True
        min_esi = min(min_esi, 2)
        triggers.append(f"Severe Hypoxia (SpO2 {_fmt_num(spo2, '%')})")

    if spo2 is not None and 92 < spo2 <= 94 and rr is not None and rr >= 22:
        is_danger = True
        min_esi = min(min_esi, 2)
        triggers.append(f"Hypoxic Tachypnea (SpO2 {_fmt_num(spo2, '%')}, RR {_fmt_num(rr, '/min')})")

    if pt_age < 1:  # Infant
        if hr is not None and (hr > 180 or hr < 80):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Infant Extreme Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and rr > 50:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Infant Severe Tachypnea (RR {_fmt_num(rr, '/min')})")
        if sbp is not None and 0 < sbp < 65:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Infant Hypotension (SBP {_fmt_num(sbp, 'mmHg')})")
        if temp is not None and temp >= 38.0:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Infant High Fever (Age < 1 yr, Temp {_fmt_num(temp, '°C')})")
    elif pt_age < 3:  # Toddler
        if hr is not None and (hr > 160 or hr < 70):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Toddler Danger Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and rr > 40:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Toddler Tachypnea (RR {_fmt_num(rr, '/min')})")
    elif pt_age < 8:  # Child
        if hr is not None and (hr > 140 or hr < 60):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Pediatric Danger Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and rr > 30:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Pediatric Tachypnea (RR {_fmt_num(rr, '/min')})")
    else:  # Adult (>8 yr)
        if hr is not None and hr > 140:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Severe Tachycardia (HR {_fmt_num(hr, 'bpm')} > 140)")
        if hr is not None and 35 <= hr < 40:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Severe Bradycardia (HR {_fmt_num(hr, 'bpm')} < 40)")
        if rr is not None and (rr > 30 or rr < 8):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Severe Tachypnea/Bradypnea (RR {_fmt_num(rr, '/min')})")
        if sbp is not None and 70 <= sbp < 90:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Adult Hypotension (SBP {_fmt_num(sbp, 'mmHg')} < 90)")
        if pt_age >= 75 and temp is not None and temp >= 38.5:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Geriatric High Fever (Age >= 75, Temp {_fmt_num(temp, '°C')})")

    # 3. Urgent Vitals Triggers (ESI 3)
    if min_esi > 2:
        if spo2 is not None and 93 <= spo2 <= 94:
            min_esi = min(min_esi, 3)
            triggers.append(f"Mild Hypoxia (SpO2 {_fmt_num(spo2, '%')})")
        if hr is not None and 105 <= hr <= 140 and temp is not None and temp >= 38.0:
            min_esi = min(min_esi, 3)
            triggers.append(f"Febrile Tachycardia (HR {_fmt_num(hr, 'bpm')}, Temp {_fmt_num(temp, '°C')})")
        if rr is not None and 22 <= rr <= 30:
            min_esi = min(min_esi, 3)
            triggers.append(f"Moderate Tachypnea (RR {_fmt_num(rr, '/min')})")
        if temp is not None and temp >= 39.0:
            min_esi = min(min_esi, 3)
            triggers.append(f"High Fever (Temp {_fmt_num(temp, '°C')})")

    return is_danger, triggers, min_esi


# ── Deterministic Rule Risk Evaluation ───────────────────────────────────────

def rule_risk(
    text: str,
    intake: IntakeResult | None = None,
    vitals: dict[str, Any] | None = None,
    age: int | None = None,
) -> RiskResult:
    """Compute the deterministic safety-floor risk assessment.

    This represents the inviolable lower bound on acuity: the hybrid system
    may escalate acuity above this result, but must NEVER de-escalate below it.
    """
    lowered = text.lower()
    pertinent_negs = intake.pertinent_negatives if intake else []
    pt_age = age if age is not None else (intake.age if intake and intake.age else 30)

    # 1. Resuscitation (ESI 1) checks
    for res_kw in RESUSCITATION_PATTERNS:
        if res_kw in lowered and not is_negated(res_kw, lowered, pertinent_negs):
            return RiskResult(
                level=RiskLevel.EMERGENCY,
                esi_level=1,
                score=1.0,
                red_flags=[res_kw],
                vital_triggers=[f"Resuscitation Trigger: {res_kw}"],
                rationale=f"Critical life-threatening condition detected: {res_kw}",
                source="rules",
                hitl_required=True,
            )

    # 2. Vital danger zone checks
    vital_danger, vital_triggers, min_esi = check_vital_danger_zones(vitals or {}, age=pt_age)
    if min_esi == 1:
        return RiskResult(
            level=RiskLevel.EMERGENCY,
            esi_level=1,
            score=1.0,
            red_flags=[],
            vital_triggers=vital_triggers,
            rationale="Critical physiological vital sign collapse requiring immediate resuscitation",
            source="rules",
            hitl_required=True,
        )

    # 3. High-Risk Special Populations (Emergency ESI 2)
    is_oncology = any(w in lowered for w in ["chemotherapy", "lymphoma", "leukemia", "neutropen", "immunocompromised"])
    has_fever_symptom = "fever" in lowered or "chills" in lowered or "rigors" in lowered
    temp_val = vitals.get("temp") or vitals.get("temperature_c") if vitals else None
    try:
        temp_num = float(temp_val) if temp_val is not None else None
    except (ValueError, TypeError):
        temp_num = None

    if is_oncology and (has_fever_symptom or (temp_num is not None and temp_num >= 38.0)):
        return RiskResult(
            level=RiskLevel.EMERGENCY,
            esi_level=2,
            score=0.9,
            red_flags=["neutropenic fever / immunocompromised infection risk"],
            vital_triggers=vital_triggers,
            rationale="Emergency: Immunocompromised/chemotherapy patient presenting with febrile illness requires immediate sepsis evaluation",
            source="rules",
            hitl_required=True,
        )

    is_anticoag = any(w in lowered for w in ["warfarin", "eliquis", "xarelto", "blood thinner", "anticoagula"])
    if is_anticoag and ("head" in lowered and any(f in lowered for f in ["fell", "fall", "hit", "struck", "strike", "trauma"])):
        return RiskResult(
            level=RiskLevel.EMERGENCY,
            esi_level=2,
            score=0.9,
            red_flags=["head trauma on anticoagulation (intracranial hemorrhage risk)"],
            vital_triggers=vital_triggers,
            rationale="Emergency: Head trauma in anticoagulated patient carries high risk of intracranial hemorrhage",
            source="rules",
            hitl_required=True,
        )

    # 4. Emergency red flags (ESI 2)
    active_flags = detect_red_flags(text, pertinent_negs)
    if active_flags or min_esi == 2:
        reasons = [f"Red flag: {f}" for f in active_flags] + vital_triggers
        return RiskResult(
            level=RiskLevel.EMERGENCY,
            esi_level=2,
            score=0.9,
            red_flags=active_flags,
            vital_triggers=vital_triggers,
            rationale=f"Emergency red-flag signs detected: {', '.join(reasons) if reasons else 'High-risk vital signs'}",
            source="rules",
            hitl_required=True,
        )

    # 5. Routine context suppression
    routine_suppression = any(r in lowered for r in [
        "suture removal", "sutures removed", "wound check", "laceration repaired", "routine checkup", "prescription refill"
    ])

    # 6. Urgent symptoms & structured urgent-tier categories (ESI 3)
    urgent_matches: list[str] = []
    if not routine_suppression:
        for u in URGENT_PATTERNS:
            if u in lowered and not is_negated(u, lowered, pertinent_negs):
                urgent_matches.append(u)

        for cat, patterns in URGENT_TIER_RULES.items():
            for p in patterns:
                if p in lowered and not is_negated(p, lowered, pertinent_negs):
                    urgent_matches.append(p)

        if "fevr" in lowered and not is_negated("fevr", lowered, pertinent_negs):
            urgent_matches.append("fever (colloquial)")

    if urgent_matches or min_esi == 3 or (intake and intake.severity_hint == "moderate"):
        return RiskResult(
            level=RiskLevel.URGENT,
            esi_level=3,
            score=0.5,
            red_flags=[],
            vital_triggers=[vt for vt in vital_triggers if any(k in vt for k in ["Hypoxia", "Tachypnea", "Tachycardia", "Fever"])],
            rationale=f"Urgent medical presentation requiring timely evaluation: {', '.join(urgent_matches) if urgent_matches else 'Moderate symptoms/vitals'}",
            source="rules",
            hitl_required=False,
        )

    # 7. Routine (ESI 4-5)
    return RiskResult(
        level=RiskLevel.ROUTINE,
        esi_level=5,
        score=0.1,
        red_flags=[],
        vital_triggers=[],
        rationale="Routine minor symptoms appropriate for clinic or primary care",
        source="rules",
        hitl_required=False,
    )
