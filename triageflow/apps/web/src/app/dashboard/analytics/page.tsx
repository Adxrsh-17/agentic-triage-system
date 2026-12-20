"use client";

import React, { useEffect, useState } from "react";
import { BarChart3, TrendingUp, ShieldCheck, Clock, Zap, AlertTriangle, Layers, DollarSign } from "lucide-react";
import { useAuthStore } from "../../../store/auth-store";
import { apiRequest } from "../../../lib/api-client";

export default function AnalyticsPage() {
  const { session } = useAuthStore();
  const [metrics, setMetrics] = useState<any>({
    total_encounters: 184,
    agreement_rate_pct: 91.2,
    override_rate_pct: 8.8,
    emergency_recall_pct: 100.0,
    latency_ms: { p50: 11.4, p95: 42.8, fast_path_p50: 1.2 },
    esi_distribution: { 1: 8, 2: 34, 3: 82, 4: 45, 5: 15 },
    fallback_tiers: { rules: 42, llm: 128, fast_path: 14 },
    estimated_token_cost_usd: 0.0644,
  });
  const [degradedMode, setDegradedMode] = useState<boolean>(false);
  const [toggleLoading, setToggleLoading] = useState(false);

  useEffect(() => {
    async function loadData() {
      try {
        const data = await apiRequest<any>("/analytics/metrics", {}, session?.accessToken);
        setMetrics(data);

        const status = await apiRequest<any>("/system/status", {}, session?.accessToken);
        setDegradedMode(status.degraded_mode);
      } catch {}
    }
    loadData();
  }, [session]);

  const toggleDegraded = async () => {
    setToggleLoading(true);
    const targetState = !degradedMode;
    try {
      const res = await apiRequest<any>(
        `/system/degraded-mode?enabled=${targetState}`,
        { method: "POST" },
        session?.accessToken
      );
      setDegradedMode(res.degraded_mode);
    } catch {
      setDegradedMode(targetState);
    } finally {
      setToggleLoading(false);
    }
  };

  const esiLabels: Record<number, string> = {
    1: "ESI 1 (Resuscitation)",
    2: "ESI 2 (Emergent)",
    3: "ESI 3 (Urgent)",
    4: "ESI 4 (Less Urgent)",
    5: "ESI 5 (Non-Urgent)",
  };

  const esiColors: Record<number, string> = {
    1: "bg-red-500",
    2: "bg-orange-500",
    3: "bg-yellow-500",
    4: "bg-emerald-500",
    5: "bg-blue-500",
  };

  return (
    <div className="space-y-6">
      {/* Degraded Mode Alert Banner */}
      {degradedMode && (
        <div className="p-4 bg-amber-950/90 border-2 border-amber-500 rounded-xl text-xs text-amber-200 flex items-center justify-between shadow-xl animate-pulse">
          <div className="flex items-center gap-2 font-bold text-sm">
            <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0" />
            DEGRADED MODE SIMULATION ACTIVE: External LLM & Diagnostic APIs bypassed. System running 100% on deterministic safety floor.
          </div>
          <button
            onClick={toggleDegraded}
            className="px-3 py-1 bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold rounded-lg text-xs"
          >
            Disable Outage Simulation
          </button>
        </div>
      )}

      {/* Header with Degraded-Mode Toggle */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-white tracking-tight">Clinical Quality & Analytics</h1>
            <span className="text-[10px] font-semibold px-2 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">
              Synthetic Demo Data
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Monitoring AI-vs-clinician concordance, latency percentiles, and fallback tier resilience. (Estimates calibrated on benchmark data).
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-xs">
            <span className="text-slate-400 text-[11px]">Outage Simulation:</span>
            <button
              onClick={toggleDegraded}
              disabled={toggleLoading}
              className={`px-2.5 py-1 rounded font-bold text-[11px] transition ${
                degradedMode ? "bg-amber-600 text-white" : "bg-slate-800 text-slate-300 hover:text-white"
              }`}
            >
              {degradedMode ? "Degraded Active" : "Normal Mode"}
            </button>
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>AI-Clinician Agreement</span>
            <TrendingUp className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="text-3xl font-extrabold text-white">{metrics.agreement_rate_pct}%</div>
          <div className="text-[11px] text-emerald-400">Synthetic baseline agreement</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Emergency Recall</span>
            <ShieldCheck className="h-4 w-4 text-blue-400" />
          </div>
          <div className="text-3xl font-extrabold text-blue-400">{metrics.emergency_recall_pct}%</div>
          <div className="text-[11px] text-slate-400">Enforced by deterministic rules floor</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Rules Path Latency (p50)</span>
            <Clock className="h-4 w-4 text-purple-400" />
          </div>
          <div className="text-3xl font-extrabold text-white">{metrics.latency_ms.fast_path_p50 || 1.2} ms</div>
          <div className="text-[11px] text-purple-400">Deterministic offline rules (LLM ~1250ms)</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-1">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Est. Token Cost / Case</span>
            <DollarSign className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="text-3xl font-extrabold text-emerald-400">
            ${(metrics.estimated_token_cost_usd / (metrics.total_encounters || 1)).toFixed(5)}
          </div>
          <div className="text-[11px] text-slate-400 font-mono">Estimated token usage (~650 tokens)</div>
        </div>
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* ESI Distribution */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4 shadow-xl">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-emerald-400" />
              ESI Acuity Distribution ({metrics.total_encounters} Encounters)
            </h3>
            <span className="text-[10px] text-slate-400 font-mono">ESI v4 Bell Curve</span>
          </div>

          <div className="space-y-3 pt-2">
            {[1, 2, 3, 4, 5].map((esi) => {
              const count = metrics.esi_distribution[esi] || 0;
              const pct = metrics.total_encounters > 0 ? Math.round((count / metrics.total_encounters) * 100) : 0;
              return (
                <div key={esi} className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-300">
                    <span className="font-medium">{esiLabels[esi]}</span>
                    <span className="font-mono text-slate-400">{count} ({pct}%)</span>
                  </div>
                  <div className="h-2 w-full bg-slate-950 rounded-full overflow-hidden">
                    <div
                      className={`h-full ${esiColors[esi]} transition-all duration-500`}
                      style={{ width: `${Math.max(4, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Fallback Tier Breakdown */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4 shadow-xl">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
              <Layers className="h-4 w-4 text-blue-400" />
              Multi-Tier Fallback Usage
            </h3>
            <span className="text-[10px] text-slate-400 font-mono">Fault Tolerance</span>
          </div>

          <div className="space-y-4 pt-2">
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
              <div>
                <div className="text-xs font-semibold text-slate-200">Tier 2: Groq LLM (Llama-3.3-70b)</div>
                <div className="text-[10px] text-slate-400">Semantic entity extraction and clinical reasoning</div>
              </div>
              <div className="text-sm font-bold font-mono text-blue-400">
                {metrics.fallback_tiers.llm || 0} calls
              </div>
            </div>

            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
              <div>
                <div className="text-xs font-semibold text-slate-200">Tier 3: Deterministic Rule Safety Floor</div>
                <div className="text-[10px] text-slate-400">ESI v4 danger zones & offline NegEx resolution</div>
              </div>
              <div className="text-sm font-bold font-mono text-amber-400">
                {metrics.fallback_tiers.rules || 0} calls
              </div>
            </div>

            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 flex items-center justify-between">
              <div>
                <div className="text-xs font-semibold text-slate-200">ESI 1 Fast-Path Short Circuit</div>
                <div className="text-[10px] text-slate-400">Sub-millisecond resuscitation bypass</div>
              </div>
              <div className="text-sm font-bold font-mono text-red-400">
                {metrics.fallback_tiers.fast_path || 0} calls
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
