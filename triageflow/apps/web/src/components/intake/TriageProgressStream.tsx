"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, AlertCircle, Clock, Shield, FileText, ArrowRight, Activity, Sparkles } from "lucide-react";

export interface StreamEvent {
  step: string;
  status: string;
  latency_ms: number;
  details: Record<string, any>;
  timestamp: string;
}

interface Props {
  streamUrl: string;
  onCompleted?: (result: any) => void;
}

const STEP_DEFINITIONS = [
  { id: "fast_path", label: "ESI 1 Fast-Path Screening", desc: "Resuscitation check & immediate life threats" },
  { id: "intake", label: "NLP Intake Extraction", desc: "Symptom extraction & pertinent negatives" },
  { id: "red_flags", label: "Red Flag & NegEx Resolution", desc: "Emergency keywords with windowed negation" },
  { id: "risk", label: "Multi-Tier Clinical Risk", desc: "Groq LLM reasoning & deterministic safety floor" },
  { id: "consensus", label: "Escalate-Never-Downgrade", desc: "Consensus invariant max(LLM, RuleFloor)" },
  { id: "safety", label: "Guardrail & Disclaimer", desc: "Prohibited diagnosis filter & legal disclaimer" },
  { id: "sbar", label: "SBAR & HL7 FHIR Generation", desc: "Clinical handoff note & FHIR R4 Bundle" },
  { id: "hitl_gate", label: "Clinician HITL Gate", desc: "Human-in-the-loop oversight validation" },
];

export function TriageProgressStream({ streamUrl, onCompleted }: Props) {
  const [events, setEvents] = useState<Record<string, StreamEvent>>({});
  const [activeStep, setActiveStep] = useState<string>("fast_path");
  const [finalAcuity, setFinalAcuity] = useState<number | null>(null);
  const [sbarNote, setSbarNote] = useState<string | null>(null);
  const [isFinished, setIsFinished] = useState(false);

  useEffect(() => {
    const fullUrl = streamUrl.startsWith("http") ? streamUrl : `http://localhost:8000${streamUrl}`;
    const eventSource = new EventSource(fullUrl);

    eventSource.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data);
        if (data.step) {
          setEvents((prev) => ({ ...prev, [data.step]: data }));
          setActiveStep(data.step);

          if (data.step === "fast_path" && data.details?.esi === 1) {
            setFinalAcuity(1);
          }
          if (data.step === "consensus" && data.details?.final_esi) {
            setFinalAcuity(data.details.final_esi);
          }
          if (data.step === "done") {
            setIsFinished(true);
            if (data.details?.final_esi) setFinalAcuity(data.details.final_esi);
            if (data.details?.sbar) setSbarNote(data.details.sbar);
            if (onCompleted) onCompleted(data.details);
          }
        }
      } catch (err) {
        console.error("SSE parsing error", err);
      }
    };

    eventSource.addEventListener("close", () => {
      setIsFinished(true);
      eventSource.close();
    });

    eventSource.onerror = () => {
      // Stream ended or connection closed
      setIsFinished(true);
      eventSource.close();
    };

    return () => {
      eventSource.close();
    };
  }, [streamUrl, onCompleted]);

  const esiColors: Record<number, { bg: string; text: string; label: string }> = {
    1: { bg: "bg-red-950 border-red-500 text-red-200", text: "text-red-400", label: "ESI 1 - Resuscitation Bay" },
    2: { bg: "bg-orange-950 border-orange-500 text-orange-200", text: "text-orange-400", label: "ESI 2 - Emergent (Immediate Care)" },
    3: { bg: "bg-yellow-950 border-yellow-500 text-yellow-200", text: "text-yellow-400", label: "ESI 3 - Urgent (Multiple Resources)" },
    4: { bg: "bg-emerald-950 border-emerald-500 text-emerald-200", text: "text-emerald-400", label: "ESI 4 - Less Urgent" },
    5: { bg: "bg-blue-950 border-blue-500 text-blue-200", text: "text-blue-400", label: "ESI 5 - Non-Urgent Outpatient" },
  };

  return (
    <div className="space-y-6">
      {/* Stepper Card */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-xl">
        <div className="flex items-center justify-between pb-4 border-b border-slate-800 mb-4">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-emerald-400 animate-pulse" />
            <h3 className="font-semibold text-slate-100">Live 7-Node Pipeline Execution</h3>
          </div>
          <span className="text-xs font-mono text-slate-400">
            {isFinished ? "Pipeline Complete" : "Evaluating in Real-Time..."}
          </span>
        </div>

        <div className="space-y-3">
          {STEP_DEFINITIONS.map((stepDef) => {
            const ev = events[stepDef.id];
            const isCompleted = ev && (ev.status === "completed" || ev.status === "warned");
            const isRunning = ev && ev.status === "started";

            return (
              <div
                key={stepDef.id}
                className={`p-3 rounded-lg border transition-all flex items-center justify-between ${
                  isCompleted
                    ? "bg-slate-800/60 border-emerald-500/30"
                    : isRunning
                    ? "bg-slate-800/90 border-blue-500/50 ring-1 ring-blue-500/20"
                    : "bg-slate-950/40 border-slate-800/60 opacity-60"
                }`}
              >
                <div className="flex items-center gap-3">
                  {isCompleted ? (
                    <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0" />
                  ) : isRunning ? (
                    <div className="h-5 w-5 rounded-full border-2 border-blue-400 border-t-transparent animate-spin shrink-0" />
                  ) : (
                    <div className="h-5 w-5 rounded-full border border-slate-700 flex items-center justify-center text-[10px] text-slate-500">
                      •
                    </div>
                  )}

                  <div>
                    <div className="text-sm font-medium text-slate-200">{stepDef.label}</div>
                    <div className="text-xs text-slate-400">{stepDef.desc}</div>
                  </div>
                </div>

                {ev && ev.latency_ms > 0 && (
                  <div className="text-right">
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {ev.latency_ms} ms
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Outcome / ESI Card */}
      {finalAcuity && (
        <div className={`p-6 rounded-xl border shadow-2xl ${esiColors[finalAcuity]?.bg || "bg-slate-900 border-slate-700"}`}>
          <div className="flex items-center justify-between">
            <div>
              <div className="text-xs uppercase font-mono tracking-wider opacity-80">Assigned Acuity Level</div>
              <div className="text-3xl font-extrabold mt-1">{esiColors[finalAcuity]?.label}</div>
            </div>
            <div className="h-14 w-14 rounded-2xl bg-black/40 border border-white/10 flex items-center justify-center text-3xl font-black">
              {finalAcuity}
            </div>
          </div>

          <div className="mt-4 pt-4 border-t border-white/10 flex items-center justify-between text-xs">
            <span className="opacity-90">Ready for Clinician Human-in-the-Loop review</span>
            <span className="font-mono bg-black/30 px-2 py-1 rounded">Consensus: Escalate-Never-Downgrade</span>
          </div>
        </div>
      )}

      {/* SBAR Note preview */}
      {sbarNote && (
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 shadow-xl">
          <div className="flex items-center justify-between pb-3 border-b border-slate-800 mb-3">
            <div className="flex items-center gap-2 text-slate-200 font-semibold text-sm">
              <FileText className="h-4 w-4 text-emerald-400" />
              SBAR Clinical Handoff Note
            </div>
            <span className="text-[11px] text-emerald-400 font-mono">HL7 FHIR R4 Bundle Synthesized</span>
          </div>
          <pre className="text-xs font-mono text-slate-300 bg-slate-950 p-4 rounded-lg overflow-x-auto whitespace-pre-wrap leading-relaxed max-h-72">
            {sbarNote}
          </pre>
        </div>
      )}
    </div>
  );
}
