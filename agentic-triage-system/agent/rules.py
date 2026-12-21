"""Deterministic Clinical Safety Floor & Emergency Red-Flag Rule Engine.

Implements:
- Compiled emergency red-flag patterns
- Windowed NegEx scope resolution with conjunction and clause boundary parsing
- ESI v4 age-stratified pediatric physiological bounds
- rule_risk: Deterministic baseline risk scorer enforcing the safety floor
- detect_red_flags: Red flag extractor with negation filtering
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from agent.schemas import IntakeResult, RiskLevel, RiskResult

RULESET_VERSION = "2026-12-20.v2"

# Single source of truth for ESI-1 physiological collapse thresholds.
# Shared between rules.py and agent/multi_agent.py fast path.
ESI_1_THRESHOLDS: Dict[str, float] = {
    "spo2_lt": 90.0,
    "hr_lt": 35.0,
    "sbp_lt": 70.0,
    "shock_hr_gt": 140.0,
    "shock_sbp_lt": 90.0,
    "gcs_lte": 8.0,
}

# Benign chronic phrases that contain a resuscitation/red-flag substring.
CHRONIC_EXCLUSIONS: Dict[str, Tuple[str, ...]] = {
    "apnea": ("sleep apnea", "obstructive sleep apnea", "osa", "cpap for apnea"),
    "coma": ("food coma",),
}


def normalize_temperature_c(
    value: Optional[float],
    unit: Optional[str] = None,
) -> Optional[float]:
    """Normalize a temperature reading to degrees Celsius (°C).

    - If unit explicitly indicates Fahrenheit ('f', '°f', 'fahrenheit'), convert to °C.
    - If unit is unspecified and value > 45.0, treat as Fahrenheit (since >45°C is non-physiological).
    """
    if value is None:
        return None
    try:
        num = float(value)
    except (ValueError, TypeError):
        return None

    norm_unit = (unit or "").strip().lower().lstrip("°")
    if norm_unit in ("f", "fahrenheit") or (not norm_unit and num > 45.0):
        return round((num - 32.0) * (5.0 / 9.0), 1)
    return round(num, 1)


def keyword_in_text(keyword: str, text: str) -> bool:
    """Match a keyword/phrase using strict word boundaries to prevent substring false positives.

    Prevents e.g. 'glaucoma'/'sarcoma' matching 'coma'.
    """
    kw = keyword.strip().lower()
    if not kw or not text:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])"
    matches = list(re.finditer(pattern, text, re.IGNORECASE))
    if not matches:
        return False

    exclusions = CHRONIC_EXCLUSIONS.get(kw)
    if not exclusions:
        return True

    # Require at least one match that is NOT part of a known benign chronic phrase
    for m in matches:
        window_start = max(0, m.start() - 25)
        window_end = min(len(text), m.end() + 25)
        window = text[window_start:window_end].lower()
        if not any(
            re.search(rf"(?<![a-z0-9]){re.escape(ex)}(?![a-z0-9])", window, re.IGNORECASE)
            for ex in exclusions
        ):
            return True
    return False


# ── Red-Flag Knowledge Base ──────────────────────────────────────────────────

RED_FLAG_PATTERNS: List[str] = [
    "crushing chest pain",
    "chest pain radiating",
    "radiating to left arm",
    "radiating to jaw",
    "shortness of breath",
    "difficulty breathing",
    "stroke",
    "sudden weakness",
    "seizure",
    "seizures",
    "seizing",
    "convulsion",
    "convulsions",
    "convulsing",
    "suicidal thoughts",
    "thunderclap headache",
    "worst headache of life",
    "facial droop",
    "face drooping",
    "slurred speech",
    "arm weakness",
    "one-sided weakness",
    "hemiparesis",
    "cyanosis",
    "cyanotic",
    "blue lips",
    "stridor",
    "inspiratory stridor",
    "hemoptysis",
    "coughing blood",
    "hematemesis",
    "vomiting blood",
    "vomited blood",
    "anaphylaxis",
    "loss of consciousness",
    "unconscious",
    "unresponsive",
    "not responding",
    "not responded",
    "comatose",
    "coma",
    "apnea",
    "apneic",
    "dolor en el pecho",
    "dolor de pecho",
    "dolor toracico",
    "dolor torácico",
    "falta de aire",
    "no respira",
    "paro respiratorio",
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
]

RESUSCITATION_PATTERNS: List[str] = [
    "loss of consciousness",
    "unconscious",
    "unresponsive",
    "not responding",
    "not responded",
    "comatose",
    "coma",
    "cardiac arrest",
    "respiratory arrest",
    "apnea",
    "apneic",
    "no respira",
    "paro respiratorio",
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

URGENT_PATTERNS: List[str] = [
    "fever",
    "vomiting",
    "abdominal pain",
    "asthma",
    "wheezing",
    "dysuria",
    "burning urination",
    "severe headache",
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

URGENT_TIER_RULES: Dict[str, List[str]] = {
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

_NEG_CUES = r"(?:denies|deny|denied|no|not|without|negative\s+for|rules?\s+out|ruled\s+out|not\s+experiencing|zero)"
_CLAUSE_SPLIT_RE = re.compile(
    r"[.;!?]|\b(?:but|however|except|although|yet|now|then|presenting\s+with|complaining\s+of|found\s+to\s+have|causing|leading\s+to|resulting\s+in)\b",
    re.IGNORECASE,
)
_PSEUDO_NEG_RE = re.compile(
    r"\b(?:(?:has\s+not|have\s+not|had\s+not|not|never|no\s+longer)\s+"
    r"(?:eaten|eating|slept|sleeping|drunk|drinking|taken|taking|urinated|voided|been\s+able\s+to|responded|responding)"
    r"|not\s+only|not\s+necessarily|no\s+improvement|without\s+improvement|no\s+relief|without\s+relief)\b",
    re.IGNORECASE,
)
_HISTORY_PRE_RE = re.compile(
    r"\b(?:history\s+of|hx\s+of|past\s+medical\s+history\s+of|pmh\s+of|prior|previous)\s+(?:[a-zA-Z0-9_,'-]+\s+){0,4}$",
    re.IGNORECASE,
)
_HISTORY_TIME_AGO_RE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|several|many)\s+(?:years?|yrs?|months?|mos?)\s+ago\b",
    re.IGNORECASE,
)

ROUTINE_SINGLE_RESOURCE_PATTERNS: List[str] = [
    "sprain",
    "minor cut",
    "superficial",
    "earache",
    "ear pain",
    "sore throat",
    "rash",
    "conjunctivitis",
    "pink eye",
    "mild cough",
    "toothache",
    "insect bite",
    "urinary frequency",
]


def is_negated(keyword: str, text: str, pertinent_negatives: Optional[List[str]] = None) -> bool:
    """Evaluate whether a clinical symptom or red flag is explicitly negated or historical in raw text.

    Uses clause-scoped NegEx matching:
    - Splits text on sentence/adversative/termination boundaries so earlier negations do not
      suppress affirmative findings in subsequent clauses.
    - Strips NegEx pseudo-negations (e.g., 'has not eaten', 'not responded', 'not only')
      so they cannot falsely negate downstream red flags.
    - Suppresses isolated historical mentions (e.g., 'history of stroke two years ago').
    - Accepts pertinent_negatives for backward compatibility, though callers enforcing the
      safety floor should pass pertinent_negatives=None so LLM output cannot suppress red flags.
    """
    if pertinent_negatives:
        for neg in pertinent_negatives:
            if keyword_in_text(keyword, neg):
                return True

    if not text or not keyword:
        return False

    kw_re = re.compile(rf"(?<![a-z0-9]){re.escape(keyword.strip())}(?![a-z0-9])", re.IGNORECASE)
    found_any_match = False
    found_affirmative = False

    for clause in _CLAUSE_SPLIT_RE.split(text):
        cleaned = _PSEUDO_NEG_RE.sub(" ", clause)
        for m in kw_re.finditer(cleaned):
            found_any_match = True
            prefix = cleaned[: m.start()]
            suffix = cleaned[m.end() :]
            neg_pattern = rf"\b{_NEG_CUES}\s+(?:[a-zA-Z0-9_,'-]+\s+){{0,5}}$"
            post_pattern = (
                rf"^\s+(?:has\s+)?(?:resolved|subsided|gone|disappeared|stopped|cleared)\b"
            )
            is_pre_neg = bool(re.search(neg_pattern, prefix, re.IGNORECASE))
            is_post_neg = bool(re.search(post_pattern, suffix, re.IGNORECASE))
            is_hist = bool(_HISTORY_PRE_RE.search(prefix) or _HISTORY_TIME_AGO_RE.search(clause))
            if not (is_pre_neg or is_post_neg or is_hist):
                found_affirmative = True
                break
        if found_affirmative:
            return False

    return found_any_match


def detect_red_flags(
    text: str,
    pertinent_negatives: Optional[List[str]] = None,
    *,
    allow_external_negatives: bool = False,
) -> List[str]:
    """Extract affirmative red flag keywords using word boundaries and raw-text negation filtering.

    By default, external/LLM-produced `pertinent_negatives` are ignored to prevent
    accidental or adversarial suppression of critical red flags.
    """
    lowered = text.lower()
    effective_negs = pertinent_negatives if allow_external_negatives else None
    flags = []
    for rf in RED_FLAG_PATTERNS:
        if keyword_in_text(rf, lowered):
            if not is_negated(rf, lowered, effective_negs):
                flags.append(rf)
    return flags


def check_red_flags(text: str, *args, **kwargs) -> List[str]:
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
    vitals: Dict[str, Any],
    age: Optional[int] = None,
) -> Tuple[bool, List[str], int]:
    """Evaluate objective vital signs against ESI v4 physiological bounds.

    Returns:
        (is_danger, trigger_descriptions, max_acuity_esi)
    """
    if not vitals:
        return False, [], 5

    triggers: List[str] = []
    is_danger = False
    min_esi = 5

    def _fmt_num(val: float, unit: str = "") -> str:
        s = f"{int(val)}" if val.is_integer() else f"{val:.1f}"
        if unit == "%":
            return f"{s}%"
        return f"{s} {unit}".strip()

    # Safe float conversion
    def _get_val(k: str) -> Optional[float]:
        try:
            v = vitals.get(k)
            return float(v) if v is not None else None
        except (ValueError, TypeError):
            return None

    spo2 = _get_val("spo2")
    hr = _get_val("hr")
    sbp = _get_val("sbp")
    rr = _get_val("rr")
    raw_temp = _get_val("temp")
    temp_unit = vitals.get("temp_unit") if isinstance(vitals.get("temp_unit"), str) else None
    temp = normalize_temperature_c(raw_temp, temp_unit)
    gcs = _get_val("gcs")
    pt_age = age if age is not None else 30

    # 1. Critical Physiological Collapse (ESI 1)
    if spo2 is not None and spo2 < ESI_1_THRESHOLDS["spo2_lt"]:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Critical Hypoxia (SpO2 {_fmt_num(spo2, '%')} < 90%)")

    if hr is not None and hr < ESI_1_THRESHOLDS["hr_lt"]:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Profound Bradycardia (HR {_fmt_num(hr, 'bpm')} < 35)")

    if sbp is not None and 0 < sbp < ESI_1_THRESHOLDS["sbp_lt"]:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Decompensated Shock (SBP {_fmt_num(sbp, 'mmHg')} < 70)")

    if (
        hr is not None
        and sbp is not None
        and hr > ESI_1_THRESHOLDS["shock_hr_gt"]
        and 0 < sbp < ESI_1_THRESHOLDS["shock_sbp_lt"]
    ):
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Unstable Shock (HR {_fmt_num(hr, 'bpm')} > 140, SBP {_fmt_num(sbp, 'mmHg')} < 90)")

    if gcs is not None and gcs <= ESI_1_THRESHOLDS["gcs_lte"]:
        is_danger = True
        min_esi = min(min_esi, 1)
        triggers.append(f"Severe Neurological Depression (GCS {_fmt_num(gcs)} <= 8)")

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
    elif pt_age < 8:  # Child (3-7 yr)
        if hr is not None and (hr > 140 or hr < 60):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Pediatric Danger Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and rr > 30:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Pediatric Tachypnea (RR {_fmt_num(rr, '/min')})")
    elif pt_age < 13:  # School-age child (8-12 yr)
        if hr is not None and (hr > 130 or hr < 55):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"School-Age Danger Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and rr > 28:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"School-Age Tachypnea (RR {_fmt_num(rr, '/min')})")
        if sbp is not None and 70 <= sbp < 80:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"School-Age Hypotension (SBP {_fmt_num(sbp, 'mmHg')} < 80)")
    elif pt_age < 18:  # Adolescent (13-17 yr)
        if hr is not None and (hr > 125 or hr < 45):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Adolescent Danger Heart Rate (HR {_fmt_num(hr, 'bpm')})")
        if rr is not None and (rr > 26 or rr < 8):
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Adolescent Tachypnea/Bradypnea (RR {_fmt_num(rr, '/min')})")
        if sbp is not None and 70 <= sbp < 85:
            is_danger = True
            min_esi = min(min_esi, 2)
            triggers.append(f"Adolescent Hypotension (SBP {_fmt_num(sbp, 'mmHg')} < 85)")
    else:  # Adult (18+ yr)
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
    intake: Optional[IntakeResult] = None,
    vitals: Optional[Dict[str, Any]] = None,
    age: Optional[int] = None,
) -> RiskResult:
    """Compute the deterministic safety-floor risk assessment.

    This represents the inviolable lower bound on acuity: the hybrid system
    may escalate acuity above this result, but must NEVER de-escalate below it.
    """
    lowered = text.lower()
    # Safety-floor rule: NEVER accept LLM-produced pertinent_negatives to suppress red flags.
    # Negation is evaluated strictly from raw patient text.
    pt_age = age if age is not None else (intake.age if intake and intake.age else 30)

    # 1. Resuscitation (ESI 1) checks
    for res_kw in RESUSCITATION_PATTERNS:
        if keyword_in_text(res_kw, lowered) and not is_negated(res_kw, lowered, None):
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
    # 3a. Oncology / Immunocompromised with fever or chills
    is_oncology = any(keyword_in_text(w, lowered) for w in ["chemotherapy", "lymphoma", "leukemia", "immunocompromised"]) or "neutropen" in lowered
    has_fever_symptom = any(
        keyword_in_text(w, lowered) and not is_negated(w, lowered, None)
        for w in ["fever", "chills", "rigors"]
    )
    temp_val = vitals.get("temp") if vitals else None
    temp_unit = vitals.get("temp_unit") if (vitals and isinstance(vitals.get("temp_unit"), str)) else None
    temp_num = normalize_temperature_c(temp_val, temp_unit)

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

    # 3b. Anticoagulated patient with head strike/trauma
    is_anticoag = any(w in lowered for w in ["warfarin", "eliquis", "xarelto", "blood thinner", "anticoagula"])
    if is_anticoag and (keyword_in_text("head", lowered) and any(keyword_in_text(f, lowered) for f in ["fell", "fall", "hit", "struck", "strike", "trauma"])):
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
    active_flags = detect_red_flags(text, pertinent_negatives=None, allow_external_negatives=False)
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

    # 5. Routine context suppression (e.g. old laceration suture removal)
    routine_suppression = any(r in lowered for r in [
        "suture removal", "sutures removed", "wound check", "laceration repaired", "routine checkup", "prescription refill"
    ])

    # 6. Urgent symptoms & structured urgent-tier categories (ESI 3)
    urgent_matches: List[str] = []
    if not routine_suppression:
        for u in URGENT_PATTERNS:
            if keyword_in_text(u, lowered) and not is_negated(u, lowered, None):
                urgent_matches.append(u)

        for cat, patterns in URGENT_TIER_RULES.items():
            for p in patterns:
                if keyword_in_text(p, lowered) and not is_negated(p, lowered, None):
                    urgent_matches.append(p)

        # Colloquial spelling checks
        if keyword_in_text("fevr", lowered) and not is_negated("fevr", lowered, None):
            urgent_matches.append("fever (colloquial)")

    if urgent_matches or min_esi == 3 or (intake and intake.severity_hint == "moderate"):
        return RiskResult(
            level=RiskLevel.URGENT,
            esi_level=3,
            score=0.5,
            red_flags=[],
            vital_triggers=[vt for vt in vital_triggers if "Hypoxia" in vt or "Tachypnea" in vt or "Tachycardia" in vt or "Fever" in vt],
            rationale=f"Urgent medical presentation requiring timely evaluation: {', '.join(urgent_matches) if urgent_matches else 'Moderate symptoms/vitals'}",
            source="rules",
            hitl_required=False,
        )

    # 7. Routine (ESI 4-5)
    mild_matches: List[str] = []
    if not routine_suppression:
        for mp in ROUTINE_SINGLE_RESOURCE_PATTERNS:
            if keyword_in_text(mp, lowered) and not is_negated(mp, lowered, None):
                mild_matches.append(mp)

    if mild_matches or (intake and intake.severity_hint == "mild"):
        return RiskResult(
            level=RiskLevel.ROUTINE,
            esi_level=4,
            score=0.25,
            red_flags=[],
            vital_triggers=[],
            rationale=f"Routine single-resource presentation: {', '.join(mild_matches) if mild_matches else 'Mild symptoms'}",
            source="rules",
            hitl_required=False,
        )

    return RiskResult(
        level=RiskLevel.ROUTINE,
        esi_level=5,
        score=0.1,
        red_flags=[],
        vital_triggers=[],
        rationale="Routine minor symptoms appropriate for clinic or self-care",
        source="rules",
        hitl_required=False,
    )
