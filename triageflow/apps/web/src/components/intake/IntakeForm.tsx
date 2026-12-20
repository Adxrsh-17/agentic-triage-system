"use client";

import React, { useState } from "react";
import { User, HeartPulse, Stethoscope, FileClock, Sparkles, Send, AlertTriangle } from "lucide-react";
import { useAuthStore } from "../../store/auth-store";
import { i18nDict } from "../../lib/i18n";
import { apiRequest } from "../../lib/api-client";
import { TriageProgressStream } from "./TriageProgressStream";

export function IntakeForm() {
  const { language, session } = useAuthStore();
  const t = i18nDict[language];

  // Wizard Step State
  const [currentStep, setCurrentStep] = useState<number>(1);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [streamUrl, setStreamUrl] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Form State
  const [formData, setFormData] = useState({
    name: "John Miller",
    identifier: "MRN-849201",
    age: 58,
    sex: "male",
    phone: "+1 (555) 234-5678",
    chiefComplaint: "Sudden onset crushing chest pain radiating to left arm and jaw for past 1 hour, severe diaphoresis",
    heartRate: 104,
    systolicBP: 142,
    diastolicBP: 92,
    oxygenSaturation: 94,
    respiratoryRate: 22,
    temperatureC: 37.1,
    comorbidities: "Hypertension, Hyperlipidemia",
    medications: "Lisinopril, Atorvastatin",
    allergies: "Penicillin",
    nurseNotes: "Patient brought in by spouse, clutching chest, appears distressed.",
  });

  // Dynamic Vital Danger Calculation
  const isHypoxic = formData.oxygenSaturation < 90;
  const isSevereHypoxic = formData.oxygenSaturation >= 90 && formData.oxygenSaturation <= 92;
  const isTachycardic = formData.heartRate > 140;
  const isHypotensive = formData.systolicBP < 90;

  // Quick Demo Presets
  const applyPreset = (preset: "emergency" | "fast_path" | "urgent" | "routine") => {
    setStreamUrl(null);
    if (preset === "emergency") {
      setFormData({
        name: "David Chen",
        identifier: "MRN-330192",
        age: 63,
        sex: "male",
        phone: "+1 (555) 019-2834",
        chiefComplaint: "Crushing retrosternal chest pain radiating to left arm and neck, started 40 mins ago while resting",
        heartRate: 112,
        systolicBP: 154,
        diastolicBP: 96,
        oxygenSaturation: 95,
        respiratoryRate: 20,
        temperatureC: 36.9,
        comorbidities: "Type 2 Diabetes, Coronary Artery Disease",
        medications: "Metformin, Aspirin",
        allergies: "None",
        nurseNotes: "Diaphoretic, clutching sternum, acute onset.",
      });
    } else if (preset === "fast_path") {
      setFormData({
        name: "Eleanor Vance",
        identifier: "MRN-902811",
        age: 72,
        sex: "female",
        phone: "+1 (555) 912-3847",
        chiefComplaint: "Patient is unresponsive and in respiratory arrest, cyanotic lips and profound apnea",
        heartRate: 32,
        systolicBP: 62,
        diastolicBP: 40,
        oxygenSaturation: 78,
        respiratoryRate: 6,
        temperatureC: 35.4,
        comorbidities: "COPD, End-Stage Renal Disease",
        medications: "Albuterol, Dialysis 3x/week",
        allergies: "Sulfa",
        nurseNotes: "Direct transfer from triage bay to resuscitation unit.",
      });
    } else if (preset === "urgent") {
      setFormData({
        name: "Priya Ramanathan",
        identifier: "MRN-449120",
        age: 34,
        sex: "female",
        phone: "+1 (555) 482-1920",
        chiefComplaint: "Persistent fever for 4 days with productive cough, yellow sputum, and pleuritic right-sided pain",
        heartRate: 106,
        systolicBP: 122,
        diastolicBP: 78,
        oxygenSaturation: 96,
        respiratoryRate: 22,
        temperatureC: 38.8,
        comorbidities: "Asthma",
        medications: "Fluticasone inhaler",
        allergies: "None",
        nurseNotes: "Reports chills and worsening cough, denies hemoptysis.",
      });
    } else {
      setFormData({
        name: "Michael Scott",
        identifier: "MRN-112093",
        age: 41,
        sex: "male",
        phone: "+1 (555) 773-9912",
        chiefComplaint: "Here for scheduled suture removal on right forearm laceration, fully healed, no discharge or pain",
        heartRate: 72,
        systolicBP: 118,
        diastolicBP: 76,
        oxygenSaturation: 99,
        respiratoryRate: 14,
        temperatureC: 36.6,
        comorbidities: "None",
        medications: "None",
        allergies: "None",
        nurseNotes: "Routine clinic checkup.",
      });
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setErrorMsg(null);

    try {
      // 1. Create / Register Patient in active Tenant
      const patient = await apiRequest<{ id: string }>(
        "/patients/",
        {
          method: "POST",
          body: JSON.stringify({
            name: formData.name,
            identifier: formData.identifier,
            age: Number(formData.age),
            sex: formData.sex,
            phone: formData.phone,
          }),
        },
        session?.accessToken
      );

      // 2. Enqueue Triage Job
      const triageJob = await apiRequest<{ job_id: string; stream_url: string }>(
        "/triage/enqueue",
        {
          method: "POST",
          body: JSON.stringify({
            patient_id: patient.id,
            chief_complaint: formData.chiefComplaint,
            vitals: {
              heart_rate: Number(formData.heartRate),
              systolic_bp: Number(formData.systolicBP),
              diastolic_bp: Number(formData.diastolicBP),
              oxygen_saturation: Number(formData.oxygenSaturation),
              respiratory_rate: Number(formData.respiratoryRate),
              temperature_c: Number(formData.temperatureC),
            },
            comorbidities: formData.comorbidities ? formData.comorbidities.split(",").map((s) => s.trim()) : [],
            medications: formData.medications ? formData.medications.split(",").map((s) => s.trim()) : [],
            allergies: formData.allergies ? formData.allergies.split(",").map((s) => s.trim()) : [],
            nurse_notes: formData.nurseNotes,
            language,
          }),
        },
        session?.accessToken
      );

      setStreamUrl(triageJob.stream_url);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to submit triage intake.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8">
      {/* Intake Form Column */}
      <div className="lg:col-span-7 space-y-6">
        {/* Quick Demo Case Selector */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-amber-400" />
              Quick Demo Vignettes:
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            <button
              type="button"
              onClick={() => applyPreset("fast_path")}
              className="text-[11px] p-2 rounded-lg bg-red-950/60 border border-red-500/40 text-red-300 hover:bg-red-900/60 transition text-left"
            >
              <div className="font-bold">ESI 1 Fast-Path</div>
              <div className="text-[10px] text-red-400/80">Apnea / Arrest</div>
            </button>
            <button
              type="button"
              onClick={() => applyPreset("emergency")}
              className="text-[11px] p-2 rounded-lg bg-orange-950/60 border border-orange-500/40 text-orange-300 hover:bg-orange-900/60 transition text-left"
            >
              <div className="font-bold">ESI 2 Emergent</div>
              <div className="text-[10px] text-orange-400/80">Crushing Chest Pain</div>
            </button>
            <button
              type="button"
              onClick={() => applyPreset("urgent")}
              className="text-[11px] p-2 rounded-lg bg-yellow-950/60 border border-yellow-500/40 text-yellow-300 hover:bg-yellow-900/60 transition text-left"
            >
              <div className="font-bold">ESI 3 Urgent</div>
              <div className="text-[10px] text-yellow-400/80">Subacute Fever 4d</div>
            </button>
            <button
              type="button"
              onClick={() => applyPreset("routine")}
              className="text-[11px] p-2 rounded-lg bg-blue-950/60 border border-blue-500/40 text-blue-300 hover:bg-blue-900/60 transition text-left"
            >
              <div className="font-bold">ESI 5 Routine</div>
              <div className="text-[10px] text-blue-400/80">Suture Removal</div>
            </button>
          </div>
        </div>

        {/* Wizard Form */}
        <form onSubmit={handleSubmit} className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-xl space-y-6">
          {/* Step Navigation Tabs */}
          <div className="flex border-b border-slate-800 pb-3 gap-2 overflow-x-auto text-xs">
            <button
              type="button"
              onClick={() => setCurrentStep(1)}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${currentStep === 1 ? "bg-slate-800 text-white border border-slate-700" : "text-slate-400 hover:text-slate-200"}`}
            >
              {t.stepDemographics}
            </button>
            <button
              type="button"
              onClick={() => setCurrentStep(2)}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${currentStep === 2 ? "bg-slate-800 text-white border border-slate-700" : "text-slate-400 hover:text-slate-200"}`}
            >
              {t.stepChiefComplaint}
            </button>
            <button
              type="button"
              onClick={() => setCurrentStep(3)}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${currentStep === 3 ? "bg-slate-800 text-white border border-slate-700" : "text-slate-400 hover:text-slate-200"}`}
            >
              {t.stepVitals}
            </button>
            <button
              type="button"
              onClick={() => setCurrentStep(4)}
              className={`px-3 py-1.5 rounded-lg font-medium transition ${currentStep === 4 ? "bg-slate-800 text-white border border-slate-700" : "text-slate-400 hover:text-slate-200"}`}
            >
              {t.stepHistory}
            </button>
          </div>

          {/* STEP 1: Demographics */}
          {currentStep === 1 && (
            <div className="space-y-4 animate-in fade-in">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.fullName}</label>
                  <input
                    type="text"
                    required
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.mrnIdentifier}</label>
                  <input
                    type="text"
                    required
                    value={formData.identifier}
                    onChange={(e) => setFormData({ ...formData, identifier: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.age}</label>
                  <input
                    type="number"
                    min="0"
                    max="125"
                    value={formData.age}
                    onChange={(e) => setFormData({ ...formData, age: Number(e.target.value) })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.sex}</label>
                  <select
                    value={formData.sex}
                    onChange={(e) => setFormData({ ...formData, sex: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  >
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                    <option value="other">Other</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.phone}</label>
                  <input
                    type="text"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setCurrentStep(2)}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                >
                  Next: Chief Complaint &rarr;
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: Chief Complaint */}
          {currentStep === 2 && (
            <div className="space-y-4 animate-in fade-in">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">{t.chiefComplaintDesc}</label>
                <textarea
                  rows={4}
                  required
                  value={formData.chiefComplaint}
                  placeholder={t.chiefComplaintPlaceholder}
                  onChange={(e) => setFormData({ ...formData, chiefComplaint: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg p-3 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Triage Nurse Clinical Observations</label>
                <input
                  type="text"
                  value={formData.nurseNotes}
                  onChange={(e) => setFormData({ ...formData, nurseNotes: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                />
              </div>

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setCurrentStep(1)}
                  className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-xs"
                >
                  &larr; Back
                </button>
                <button
                  type="button"
                  onClick={() => setCurrentStep(3)}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                >
                  Next: Objective Vitals &rarr;
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: Objective Vitals with Real-Time Danger Zones */}
          {currentStep === 3 && (
            <div className="space-y-4 animate-in fade-in">
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.vitalsHeartRate}</label>
                  <input
                    type="number"
                    value={formData.heartRate}
                    onChange={(e) => setFormData({ ...formData, heartRate: Number(e.target.value) })}
                    className={`w-full bg-slate-950 border rounded-lg px-3 py-2 text-sm text-slate-100 ${isTachycardic ? "border-red-500 ring-1 ring-red-500/50" : "border-slate-800"}`}
                  />
                  {isTachycardic && <span className="text-[10px] text-red-400 mt-1 block">Tachycardia Danger Zone</span>}
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.vitalsSpO2}</label>
                  <input
                    type="number"
                    value={formData.oxygenSaturation}
                    onChange={(e) => setFormData({ ...formData, oxygenSaturation: Number(e.target.value) })}
                    className={`w-full bg-slate-950 border rounded-lg px-3 py-2 text-sm text-slate-100 ${isHypoxic ? "border-red-500 ring-1 ring-red-500/50" : isSevereHypoxic ? "border-orange-500" : "border-slate-800"}`}
                  />
                  {isHypoxic && <span className="text-[10px] text-red-400 mt-1 block font-bold">Critical Hypoxia (&lt;90%)</span>}
                  {isSevereHypoxic && <span className="text-[10px] text-orange-400 mt-1 block">Severe Hypoxia (90-92%)</span>}
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.vitalsBP}</label>
                  <input
                    type="number"
                    value={formData.systolicBP}
                    onChange={(e) => setFormData({ ...formData, systolicBP: Number(e.target.value) })}
                    className={`w-full bg-slate-950 border rounded-lg px-3 py-2 text-sm text-slate-100 ${isHypotensive ? "border-red-500" : "border-slate-800"}`}
                  />
                  {isHypotensive && <span className="text-[10px] text-red-400 mt-1 block">Hypotensive Shock Zone</span>}
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.vitalsRR}</label>
                  <input
                    type="number"
                    value={formData.respiratoryRate}
                    onChange={(e) => setFormData({ ...formData, respiratoryRate: Number(e.target.value) })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                  />
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.vitalsTemp}</label>
                  <input
                    type="number"
                    step="0.1"
                    value={formData.temperatureC}
                    onChange={(e) => setFormData({ ...formData, temperatureC: Number(e.target.value) })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                  />
                </div>
              </div>

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setCurrentStep(2)}
                  className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-xs"
                >
                  &larr; Back
                </button>
                <button
                  type="button"
                  onClick={() => setCurrentStep(4)}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                >
                  Next: History &rarr;
                </button>
              </div>
            </div>
          )}

          {/* STEP 4: History & Submit */}
          {currentStep === 4 && (
            <div className="space-y-4 animate-in fade-in">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">{t.comorbidities}</label>
                <input
                  type="text"
                  value={formData.comorbidities}
                  onChange={(e) => setFormData({ ...formData, comorbidities: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.medications}</label>
                  <input
                    type="text"
                    value={formData.medications}
                    onChange={(e) => setFormData({ ...formData, medications: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">{t.allergies}</label>
                  <input
                    type="text"
                    value={formData.allergies}
                    onChange={(e) => setFormData({ ...formData, allergies: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-sm text-slate-100"
                  />
                </div>
              </div>

              {errorMsg && (
                <div className="p-3 bg-red-950/80 border border-red-500/50 rounded-lg text-xs text-red-200">
                  {errorMsg}
                </div>
              )}

              <div className="flex justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setCurrentStep(3)}
                  className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-xs"
                >
                  &larr; Back
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-6 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-2 shadow-lg disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  {isSubmitting ? t.evaluating : t.submitTriage}
                </button>
              </div>
            </div>
          )}
        </form>
      </div>

      {/* Real-time Streaming Column */}
      <div className="lg:col-span-5">
        {streamUrl ? (
          <TriageProgressStream streamUrl={streamUrl} />
        ) : (
          <div className="bg-slate-900/60 border border-slate-800 border-dashed rounded-xl p-8 text-center text-slate-400 space-y-3">
            <HeartPulse className="h-8 w-8 text-slate-600 mx-auto" />
            <div className="text-sm font-medium text-slate-300">Live Decision-Support Pipeline Ready</div>
            <p className="text-xs text-slate-400 leading-relaxed max-w-sm mx-auto">
              Fill the intake form or click one of the quick demo presets above to observe live node execution,
              consensus arbitration, and FHIR bundle generation.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
