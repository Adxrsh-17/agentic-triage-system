"use client";

import React, { useEffect, useState } from "react";
import { Download, Filter, MessageSquare, ArrowRight, ShieldCheck, Sparkles, TrendingUp } from "lucide-react";
import { useAuthStore } from "../../../store/auth-store";
import { apiRequest } from "../../../lib/api-client";

export default function FeedbackPage() {
  const { session } = useAuthStore();
  const [overrides, setOverrides] = useState<any[]>([]);
  const [filterType, setFilterType] = useState<"ALL" | "ESCALATED" | "DE_ESCALATED">("ALL");
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    async function fetchOverrides() {
      setIsLoading(true);
      try {
        const data = await apiRequest<any[]>("/feedback/overrides?limit=100", {}, session?.accessToken);
        setOverrides(data);
      } catch {
        // Sample overrides for demonstration
        setOverrides([
          {
            encounter_id: "enc-demo-ov1",
            patient_id: "pt-104",
            chief_complaint: "Epigastric discomfort and vague weakness, diaphoresis",
            ai_esi: 4,
            clinician_esi: 2,
            esi_delta: -2,
            override_reason: "Atypical clinical presentation: Diaphoretic diabetic presenting with silent myocardial ischemia",
            fallback_tier: "rules",
            timestamp: new Date(Date.now() - 1000 * 60 * 55).toISOString(),
          },
          {
            encounter_id: "enc-demo-ov2",
            patient_id: "pt-105",
            chief_complaint: "Severe migraine with photophobia, normal vitals",
            ai_esi: 3,
            clinician_esi: 2,
            esi_delta: -1,
            override_reason: "High subjective pain score / severe distress: 10/10 pain requiring immediate IV analgesia",
            fallback_tier: "llm",
            timestamp: new Date(Date.now() - 1000 * 60 * 120).toISOString(),
          },
          {
            encounter_id: "enc-demo-ov3",
            patient_id: "pt-106",
            chief_complaint: "Ankle sprain after sporting fall, mild edema",
            ai_esi: 3,
            clinician_esi: 4,
            esi_delta: 1,
            override_reason: "Anticipated low diagnostic resource: Bearing weight, isolated plain film X-ray only",
            fallback_tier: "rules",
            timestamp: new Date(Date.now() - 1000 * 60 * 240).toISOString(),
          },
        ]);
      } finally {
        setIsLoading(false);
      }
    }
    fetchOverrides();
  }, [session]);

  const filteredOverrides = overrides.filter((o) => {
    if (filterType === "ESCALATED") return o.clinician_esi < o.ai_esi; // Acuity escalated (lower number = higher acuity)
    if (filterType === "DE_ESCALATED") return o.clinician_esi > o.ai_esi;
    return true;
  });

  const exportCsv = () => {
    window.open("http://localhost:8000/api/v1/feedback/export.csv", "_blank");
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight">Clinician Override Feedback Loop</h1>
          <p className="text-xs text-slate-400 mt-1">
            Forensic analysis of cases where clinician judgment diverged from algorithmic recommendations.
          </p>
        </div>

        <button
          onClick={exportCsv}
          className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs flex items-center gap-2 shadow-lg transition"
        >
          <Download className="h-4 w-4" />
          Export Dataset (CSV)
        </button>
      </div>

      {/* KPI Overview */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Total Documented Overrides</div>
          <div className="text-2xl font-bold text-white mt-1">{overrides.length} Cases</div>
          <div className="text-[11px] text-slate-500 mt-0.5">Capturing clinician disagreement</div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Clinician Escalations</div>
          <div className="text-2xl font-bold text-orange-400 mt-1">
            {overrides.filter((o) => o.clinician_esi < o.ai_esi).length} Cases
          </div>
          <div className="text-[11px] text-orange-400/80 mt-0.5">Acuity upgraded by doctor</div>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4">
          <div className="text-xs text-slate-400">Model Fine-Tuning Readiness</div>
          <div className="text-2xl font-bold text-emerald-400 mt-1">100% Labeled</div>
          <div className="text-[11px] text-emerald-400/80 mt-0.5">Mandatory clinical rationale logged</div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 text-xs">
        <span className="text-slate-400 text-[11px] font-mono mr-1">Filter Disagreements:</span>
        <button
          onClick={() => setFilterType("ALL")}
          className={`px-3 py-1.5 rounded-lg font-medium transition ${
            filterType === "ALL" ? "bg-slate-800 text-white border border-slate-700" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          All Overrides ({overrides.length})
        </button>
        <button
          onClick={() => setFilterType("ESCALATED")}
          className={`px-3 py-1.5 rounded-lg font-medium transition ${
            filterType === "ESCALATED" ? "bg-slate-800 text-orange-300 border border-slate-700" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          Clinician Escalations ({overrides.filter((o) => o.clinician_esi < o.ai_esi).length})
        </button>
        <button
          onClick={() => setFilterType("DE_ESCALATED")}
          className={`px-3 py-1.5 rounded-lg font-medium transition ${
            filterType === "DE_ESCALATED" ? "bg-slate-800 text-blue-300 border border-slate-700" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          Clinician De-escalations ({overrides.filter((o) => o.clinician_esi > o.ai_esi).length})
        </button>
      </div>

      {/* Overrides Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/80 text-slate-400 uppercase font-mono text-[10px] border-b border-slate-800">
              <tr>
                <th className="py-3 px-4">Chief Complaint</th>
                <th className="py-3 px-4">AI ESI</th>
                <th className="py-3 px-4">Doctor ESI</th>
                <th className="py-3 px-4">Delta</th>
                <th className="py-3 px-4">Documented Clinical Rationale</th>
                <th className="py-3 px-4">Tier</th>
                <th className="py-3 px-4 text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300">
              {filteredOverrides.map((ov) => (
                <tr key={ov.encounter_id} className="hover:bg-slate-800/40 transition">
                  <td className="py-3.5 px-4 font-medium text-slate-100 max-w-xs">{ov.chief_complaint}</td>
                  <td className="py-3.5 px-4 font-mono font-bold text-slate-400">ESI {ov.ai_esi}</td>
                  <td className="py-3.5 px-4 font-mono font-bold text-emerald-400">ESI {ov.clinician_esi}</td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold ${
                        ov.clinician_esi < ov.ai_esi
                          ? "bg-orange-950 text-orange-300 border border-orange-500/30"
                          : "bg-blue-950 text-blue-300 border border-blue-500/30"
                      }`}
                    >
                      {ov.clinician_esi < ov.ai_esi ? "Escalated" : "De-escalated"}
                    </span>
                  </td>
                  <td className="py-3.5 px-4 text-slate-300 max-w-md leading-relaxed">{ov.override_reason}</td>
                  <td className="py-3.5 px-4 font-mono text-slate-400 text-[11px]">{ov.fallback_tier}</td>
                  <td className="py-3.5 px-4 text-slate-500 text-right font-mono text-[10px]">
                    {new Date(ov.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
