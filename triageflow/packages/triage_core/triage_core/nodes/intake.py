"""Clinical Intake Node Implementation (LLM with Deterministic Regex Fallback).

Extracts structured IntakeResult from narrative chief complaint text:
1. Attempts LLM structured extraction via Groq (when configured and online)
2. Falls back seamlessly to offline regex and keyword tokenization on any LLM failure
3. Populates symptoms, duration, pertinent negatives, and source provenance
"""

import re

from triage_core.llm import call_structured_llm, is_llm_available
from triage_core.rules import is_negated
from triage_core.schemas import IntakeResult

# Core symptom pattern mappings for deterministic fallback
DETERMINISTIC_SYMPTOM_PATTERNS = {
    "chest pain": ["chest pain", "chest tightness", "chest pressure", "chest discomfort", "நெஞ்சு வலி", "மார் வலி"],
    "shortness of breath": ["shortness of breath", "difficulty breathing", "breathless", "can't breathe", "மூச்சு திணறல்", "மூச்சு வாங்குது"],
    "headache": ["headache", "head pain", "migraine", "தலைவலி", "ஒற்றைத் தலைவலி"],
    "fever": ["fever", "high temperature", "chills", "feverish", "காய்ச்சல்", "ஜுரம்"],
    "cough": ["cough", "coughing", "phlegm", "இருமல்", "சளி"],
    "nausea": ["nausea", "nauseous", "queasy", "குமட்டல்"],
    "vomiting": ["vomiting", "throwing up", "vomit", "வாந்தி"],
    "diarrhea": ["diarrhea", "loose stools", "watery stool", "வயிற்றுப்போக்கு", "பேதி"],
    "fatigue": ["fatigue", "tired", "exhausted", "weakness", "அசதி", "சோர்வு"],
    "dizziness": ["dizziness", "dizzy", "lightheaded", "மயக்கம்", "தலைசுற்றல்"],
    "abdominal pain": ["abdominal pain", "stomach pain", "belly pain", "வயிற்று வலி"],
    "sore throat": ["sore throat", "throat pain", "தொண்டை வலி"],
    "dysuria": ["burning with urination", "painful urination", "urinary frequency", "dysuria", "சிறுநீர் எரிச்சல்"],
    "extremity injury": ["twisted ankle", "ankle pain", "wrist pain", "finger injury", "sprained"],
    "laceration": ["laceration", "skin cut", "cut on finger", "needing stitches", "gash", "வெட்டுக்காயம்"],
}


def regex_fallback_intake(text: str, age: int | None = None, sex: str | None = None) -> IntakeResult:
    """Deterministic regex extraction fallback producing validated IntakeResult schema."""
    lowered = text.lower()
    found: list[str] = []
    pertinent_negatives: list[str] = []

    for name, variants in DETERMINISTIC_SYMPTOM_PATTERNS.items():
        for v in variants:
            if v in lowered:
                if is_negated(v, lowered, pertinent_negatives):
                    pertinent_negatives.append(f"denies {name}")
                else:
                    found.append(name)
                break

    # Estimate duration
    duration = None
    duration_days = 0.0
    day_match = re.search(r"(\d+)\s*(?:day|days|d)\b", lowered)
    if day_match:
        duration_days = float(day_match.group(1))
        duration = f"{day_match.group(1)} days"
    else:
        hour_match = re.search(r"(\d+)\s*(?:hour|hours|hr|hrs|h)\b", lowered)
        if hour_match:
            duration_days = round(float(hour_match.group(1)) / 24.0, 2)
            duration = f"{hour_match.group(1)} hours"

    # Severity hint
    severity_hint = None
    if any(s in lowered for s in ["severe", "excruciating", "crushing", "worst", "unbearable", "தீவிரமான"]):
        severity_hint = "severe"
    elif any(s in lowered for s in ["moderate", "medium", "மிதமான"]):
        severity_hint = "moderate"
    elif any(s in lowered for s in ["mild", "slight", "minor", "லேசான"]):
        severity_hint = "mild"

    return IntakeResult(
        symptoms=found if found else ["unspecified symptoms"],
        duration=duration,
        duration_days=duration_days,
        severity_hint=severity_hint,
        age=age,
        sex=sex or "unknown",
        conditions=[],
        medications=[],
        pertinent_negatives=pertinent_negatives,
        missing_info=[],
        source="regex",
    )


def run_intake(
    chief_complaint: str,
    age: int | None = None,
    sex: str | None = None,
    conditions: list[str] | None = None,
    medications: list[str] | None = None,
) -> IntakeResult:
    """Run clinical intake node: tries LLM structured extraction, falls back to regex."""
    if not is_llm_available():
        res = regex_fallback_intake(chief_complaint, age=age, sex=sex)
        if conditions:
            res.conditions = conditions
        if medications:
            res.medications = medications
        return res

    system_prompt = (
        "You are an expert clinical intake nurse. Extract structured clinical data from the patient presentation.\n"
        "Identify: symptoms (standard clinical terms), duration, duration_days, severity_hint ('mild'/'moderate'/'severe'), "
        "and pertinent negatives (symptoms the patient specifically denies)."
    )
    user_prompt = f"Patient Chief Complaint: {chief_complaint}\nAge: {age}\nSex: {sex}"

    llm_res = call_structured_llm(
        schema=IntakeResult,
        user_prompt=user_prompt,
        system_prompt=system_prompt,
        timeout=5.0,
    )

    if llm_res is not None and llm_res.symptoms:
        llm_res.source = "llm"
        if age is not None:
            llm_res.age = age
        if sex:
            llm_res.sex = sex
        if conditions:
            llm_res.conditions = conditions
        if medications:
            llm_res.medications = medications
        return llm_res

    res = regex_fallback_intake(chief_complaint, age=age, sex=sex)
    if conditions:
        res.conditions = conditions
    if medications:
        res.medications = medications
    return res
