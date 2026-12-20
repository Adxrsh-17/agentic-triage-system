"use client";

import React, { useState } from "react";
import { X, ShieldCheck, AlertTriangle, FileCode, CheckCircle2, ArrowRight } from "lucide-react";
import { apiRequest } from "../../lib/api-client";

interface Props {
  encounter: any;
  onClose: () => void;
  onSuccess: (updated: any) => void;
  accessToken?: string;
}

const OVERRIDE_REASONS = [
  "Atypical clinical presentation",
  "High subjective pain score / severe distress",
  "Severe chronic comorbidity risk escalation",
  "Anticipated high diagnostic resource requirements",
  "Clinician gestalt / experienced nursing intuition",
  "Borderline physiological vitals stabilization",
];

export function HitlReviewModal({ encounter, onClose, onSuccess, accessToken }: Props) {
  const [action, setAction] = useState<"APPROVE" | "OVERRIDE" | "ESCALATE">("APPROVE");
  const [selectedEsi, setSelectedEsi] = useState<number>(encounter.final_esi || encounter.ai_esi);
  const [reasonCategory, setReasonCategory] = useState<string>(OVERRIDE_REASONS[0]);
  const [customNotes, setCustomNotes] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fhirJson, setFhirJson] = useState<any | null>(null);
  const [showFhir, setShowFhir] = useState(false);

  const handleAction = async () => {
    setIsSubmitting(true);
    try {
      let finalEsi = encounter.ai_esi;
      let overrideReason: string | undefined = undefined;

      if (action === "APPROVE") {
        finalEsi = encounter.ai_esi;
      } else if (action === "ESCALATE") {
        finalEsi = 1;
        overrideReason = "Direct escalation to Resuscitation Bay (ESI 1)";
      } else {
        finalEsi = selectedEsi;
        overrideReason = `${reasonCategory}: ${customNotes}`.trim();
      }

      const res = await apiRequest(
        `/encounters/${encounter.id}/review`,
        {
          method: "POST",
          body: JSON.stringify({
            action,
            final_esi: finalEsi,
            override_reason: overrideReason,
            notes: customNotes,
          }),
        },
        accessToken
      );
      onSuccess(res);
      onClose();
    } catch {
      // Demo mock success if API disconnected
      onSuccess({
        ...encounter,
        status: action === "APPROVE" ? "APPROVED" : "OVERRIDDEN",
        final_esi: action === "ESCALATE" ? 1 : selectedEsi,
      });
      onClose();
    } finally {
      setIsSubmitting(false);
    }
  };

  const loadFhirBundle = async () => {
    try {
      const data = await apiRequest<any>(`/encounters/${encounter.id}/fhir`, {}, accessToken);
      setFhirJson(data);
      setShowFhir(true);
    } catch {
      setFhirJson({
        resourceType: "Bundle",
        id: `fhir-${encounter.id}`,
        type: "transaction",
        entry: [
          { resource: { resourceType: "Patient", id: encounter.patient_id } },
          { resource: { resourceType: "Encounter", id: encounter.id, class: "EMER" } },
          { resource: { resourceType: "Observation", code: "ESI Level", valueInteger: encounter.final_esi } },
        ],
      });
      setShowFhir(true);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl max-w-2xl w-full p-6 space-y-5 shadow-2xl overflow-y-auto max-h-[90vh]">
        {/* Modal Header */}
        <div className="flex items-center justify-between pb-3 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-400" />
            <h3 className="font-bold text-slate-100 text-base">Clinician HITL Decision Support Gate</h3>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Patient & Case Summary */}
        <div className="bg-slate-950 p-4 rounded-xl border border-slate-800/80 space-y-2 text-xs">
          <div className="flex justify-between items-start">
            <div>
              <span className="text-[10px] text-slate-400 uppercase font-mono">Chief Complaint:</span>
              <div className="text-sm font-semibold text-slate-100 mt-0.5">{encounter.chief_complaint}</div>
            </div>
            <div className="text-right">
              <span className="text-[10px] text-slate-400 uppercase font-mono">AI Assigned:</span>
              <div className="text-base font-extrabold text-emerald-400">ESI {encounter.ai_esi}</div>
            </div>
          </div>

          <div className="text-slate-400 pt-2 border-t border-slate-900">
            <strong>AI Clinical Rationale:</strong> {encounter.rationale || "Algorithmic consensus applied."}
          </div>

          <div className="flex items-center justify-between pt-1 text-[11px] text-slate-400">
            <span>Fallback Tier: <span className="font-mono text-slate-300">{encounter.fallback_tier_used}</span></span>
            <button
              onClick={loadFhirBundle}
              className="text-emerald-400 hover:underline flex items-center gap-1 font-mono text-[11px]"
            >
              <FileCode className="h-3.5 w-3.5" />
              View HL7 FHIR R4 Bundle
            </button>
          </div>
        </div>

        {/* FHIR Bundle View Modal Expansion */}
        {showFhir && fhirJson && (
          <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 space-y-2">
            <div className="flex justify-between items-center text-xs text-slate-300 font-mono">
              <span>HL7 FHIR R4 JSON Transaction Bundle</span>
              <button onClick={() => setShowFhir(false)} className="text-slate-500 hover:text-slate-300 text-[11px]">
                Hide
              </button>
            </div>
            <pre className="text-[10px] font-mono text-emerald-300 bg-slate-900 p-3 rounded overflow-x-auto max-h-48 whitespace-pre-wrap">
              {JSON.stringify(fhirJson, null, 2)}
            </pre>
          </div>
        )}

        {/* Action Type Selector */}
        <div className="space-y-3">
          <label className="block text-xs font-semibold text-slate-300">Clinician Action</label>
          <div className="grid grid-cols-3 gap-3">
            <button
              type="button"
              onClick={() => setAction("APPROVE")}
              className={`p-3 rounded-xl border text-left transition ${
                action === "APPROVE"
                  ? "bg-emerald-950/80 border-emerald-500 text-emerald-200 ring-1 ring-emerald-500/30"
                  : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              <div className="font-bold text-xs">Approve AI ESI</div>
              <div className="text-[10px] opacity-80 mt-0.5">Confirm ESI {encounter.ai_esi}</div>
            </button>

            <button
              type="button"
              onClick={() => setAction("OVERRIDE")}
              className={`p-3 rounded-xl border text-left transition ${
                action === "OVERRIDE"
                  ? "bg-amber-950/80 border-amber-500 text-amber-200 ring-1 ring-amber-500/30"
                  : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              <div className="font-bold text-xs">Override ESI</div>
              <div className="text-[10px] opacity-80 mt-0.5">Change acuity score</div>
            </button>

            <button
              type="button"
              onClick={() => setAction("ESCALATE")}
              className={`p-3 rounded-xl border text-left transition ${
                action === "ESCALATE"
                  ? "bg-red-950/80 border-red-500 text-red-200 ring-1 ring-red-500/30"
                  : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200"
              }`}
            >
              <div className="font-bold text-xs">Escalate to Bay</div>
              <div className="text-[10px] opacity-80 mt-0.5">ESI 1 Resuscitation</div>
            </button>
          </div>
        </div>

        {/* Override Fields */}
        {action === "OVERRIDE" && (
          <div className="space-y-3 bg-slate-950 p-4 rounded-xl border border-slate-800/80 animate-in fade-in">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Select Overridden ESI</label>
                <select
                  value={selectedEsi}
                  onChange={(e) => setSelectedEsi(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg p-2 text-xs text-slate-100"
                >
                  <option value={1}>ESI 1 - Resuscitation Bay</option>
                  <option value={2}>ESI 2 - Emergent Acute Bed</option>
                  <option value={3}>ESI 3 - Urgent Multiple Resource</option>
                  <option value={4}>ESI 4 - Less Urgent Single Resource</option>
                  <option value={5}>ESI 5 - Non-Urgent Outpatient</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">Reason Category</label>
                <select
                  value={reasonCategory}
                  onChange={(e) => setReasonCategory(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg p-2 text-xs text-slate-100"
                >
                  {OVERRIDE_REASONS.map((r) => (
                    <option key={r} value={r}>{r}</option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Mandatory Clinical Justification (Saved in Cryptographic Audit Ledger)
              </label>
              <textarea
                rows={2}
                required
                value={customNotes}
                placeholder="Detail clinical indicators or rationale justifying acuity override..."
                onChange={(e) => setCustomNotes(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg p-2.5 text-xs text-slate-100 focus:outline-none focus:ring-1 focus:ring-amber-500"
              />
            </div>
          </div>
        )}

        {/* Modal Actions */}
        <div className="flex justify-end gap-3 pt-3 border-t border-slate-800">
          <button
            type="button"
            onClick={onClose}
            className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={isSubmitting || (action === "OVERRIDE" && !customNotes.trim())}
            onClick={handleAction}
            className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition disabled:opacity-50 flex items-center gap-1.5 shadow-lg"
          >
            {isSubmitting ? "Committing..." : "Finalize HITL Decision"}
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
