"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, ShieldAlert, Wifi, X, FileCode, Bell } from "lucide-react";
import { useAuthStore } from "../../../store/auth-store";
import { apiRequest } from "../../../lib/api-client";
import { HitlReviewModal } from "../../../components/queue/HitlReviewModal";

export default function QueuePage() {
  const { session } = useAuthStore();
  const [encounters, setEncounters] = useState<any[]>([]);
  const [selectedEncounter, setSelectedEncounter] = useState<any | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [emergencyAlert, setEmergencyAlert] = useState<string | null>(null);
  const [reviewSuccessMsg, setReviewSuccessMsg] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const fetchQueue = async () => {
    setIsLoading(true);
    try {
      const data = await apiRequest<any[]>("/encounters/queue?limit=100", {}, session?.accessToken);
      setEncounters(data);
    } catch {
      // Demo mock
      setEncounters([
        {
          id: "enc-demo-1",
          patient_id: "pt-101",
          ai_esi: 1,
          final_esi: 1,
          chief_complaint: "Unresponsive, profound cyanosis, agonal respiration",
          rationale: "Resuscitation criteria triggered: loss of consciousness and profound hypoxia",
          status: "REVIEW_PENDING",
          red_flags: ["unresponsive", "cyanosis"],
          created_at: new Date().toISOString(),
        },
        {
          id: "enc-demo-2",
          patient_id: "pt-102",
          ai_esi: 2,
          final_esi: 2,
          chief_complaint: "Crushing chest pain radiating to left arm and jaw for 45 mins",
          rationale: "Acute coronary syndrome presentation with radiating chest pain",
          status: "REVIEW_PENDING",
          red_flags: ["crushing chest pain", "radiating to left arm"],
          created_at: new Date(Date.now() - 1000 * 60 * 18).toISOString(),
        },
        {
          id: "enc-demo-3",
          patient_id: "pt-103",
          ai_esi: 3,
          final_esi: 3,
          chief_complaint: "Fever for 4 days with productive yellow sputum and pleurisy",
          rationale: "Urgent presentation: subacute pulmonary infection requiring diagnostic workup",
          status: "REVIEW_PENDING",
          red_flags: [],
          created_at: new Date(Date.now() - 1000 * 60 * 42).toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  // WebSocket Live Connection
  useEffect(() => {
    fetchQueue();

    const tenantId = session?.tenantId || "metro-general-ed";
    const wsUrl = `ws://localhost:8000/api/v1/ws/queue/${tenantId}`;
    let socket: WebSocket | null = null;

    try {
      socket = new WebSocket(wsUrl);

      socket.onopen = () => {
        setWsConnected(true);
      };

      socket.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "NEW_PATIENT_TRIAGED" || msg.type === "QUEUE_UPDATED") {
            fetchQueue();
            if (msg.esi === 1 || msg.esi === 2) {
              setEmergencyAlert(`EMERGENCY INTAKE: ESI ${msg.esi} admitted (${msg.chief_complaint || "Immediate Attention"})`);
            }
          }
        } catch {}
      };

      socket.onclose = () => setWsConnected(false);
      socket.onerror = () => setWsConnected(false);
    } catch {
      setWsConnected(false);
    }

    return () => {
      if (socket) socket.close();
    };
  }, [session]);

  const esiBadge = (esi: number) => {
    const map: Record<number, string> = {
      1: "bg-red-950 text-red-300 border-red-500",
      2: "bg-orange-950 text-orange-300 border-orange-500",
      3: "bg-yellow-950 text-yellow-300 border-yellow-500",
      4: "bg-emerald-950 text-emerald-300 border-emerald-500",
      5: "bg-blue-950 text-blue-300 border-blue-500",
    };
    return (
      <span className={`px-2.5 py-1 rounded text-xs font-mono font-bold border ${map[esi] || "bg-slate-800 text-slate-300"}`}>
        ESI {esi}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header with Live WS pill */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold text-white tracking-tight">Live Clinician Priority Queue</h1>
            <span
              className={`flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[10px] font-mono border ${
                wsConnected
                  ? "bg-emerald-950 text-emerald-400 border-emerald-500/40"
                  : "bg-slate-800 text-slate-400 border-slate-700"
              }`}
            >
              <Wifi className={`h-3 w-3 ${wsConnected ? "text-emerald-400 animate-pulse" : "text-slate-500"}`} />
              {wsConnected ? "WebSocket Live" : "Polling Mode"}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Ordered by ESI acuity (1 highest) and wait time. Human-in-the-Loop decision verification.
          </p>
        </div>

        <button
          onClick={fetchQueue}
          className="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-medium border border-slate-700 transition"
        >
          Refresh Now
        </button>
      </div>

      {/* Emergency Alert Banner */}
      {emergencyAlert && (
        <div className="p-4 bg-red-950/90 border-2 border-red-500 rounded-xl text-xs text-red-200 flex items-center justify-between shadow-2xl animate-pulse">
          <div className="flex items-center gap-2 font-bold text-sm">
            <Bell className="h-5 w-5 text-red-400 shrink-0" />
            {emergencyAlert}
          </div>
          <button onClick={() => setEmergencyAlert(null)} className="text-red-400 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {reviewSuccessMsg && (
        <div className="p-3 bg-emerald-950/70 border border-emerald-500/40 rounded-xl text-xs text-emerald-300 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            {reviewSuccessMsg}
          </div>
          <button onClick={() => setReviewSuccessMsg(null)} className="text-emerald-400 hover:text-white">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Main Priority Queue Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/80 text-slate-400 uppercase font-mono text-[10px] border-b border-slate-800">
              <tr>
                <th className="py-3.5 px-4">Acuity</th>
                <th className="py-3.5 px-4">Chief Complaint & Red Flags</th>
                <th className="py-3.5 px-4">Clinical Rationale</th>
                <th className="py-3.5 px-4">Status</th>
                <th className="py-3.5 px-4">Wait</th>
                <th className="py-3.5 px-4 text-right">HITL Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300">
              {encounters.map((enc) => (
                <tr key={enc.id} className="hover:bg-slate-800/40 transition">
                  <td className="py-4 px-4 align-top">{esiBadge(enc.final_esi)}</td>
                  <td className="py-4 px-4 align-top max-w-sm">
                    <div className="font-semibold text-slate-100">{enc.chief_complaint}</div>
                    {enc.red_flags && enc.red_flags.length > 0 && (
                      <div className="flex flex-wrap gap-1 mt-1.5">
                        {enc.red_flags.map((rf: string) => (
                          <span
                            key={rf}
                            className="px-1.5 py-0.5 rounded text-[10px] bg-red-950/80 border border-red-500/40 text-red-300 font-mono"
                          >
                            {rf}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="py-4 px-4 align-top max-w-md text-slate-400 leading-relaxed">
                    {enc.rationale}
                  </td>
                  <td className="py-4 px-4 align-top">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                        enc.status === "APPROVED"
                          ? "bg-emerald-950 text-emerald-300 border border-emerald-500/30"
                          : enc.status === "OVERRIDDEN"
                          ? "bg-purple-950 text-purple-300 border border-purple-500/30"
                          : "bg-slate-800 text-slate-300"
                      }`}
                    >
                      {enc.status}
                    </span>
                  </td>
                  <td className="py-4 px-4 align-top text-slate-400 font-mono">
                    {Math.round((Date.now() - new Date(enc.created_at).getTime()) / 60000)}m
                  </td>
                  <td className="py-4 px-4 align-top text-right">
                    <button
                      onClick={() => {
                        setSelectedEncounter(enc);
                        setModalOpen(true);
                      }}
                      className="px-3 py-1.5 rounded-lg bg-emerald-600/90 hover:bg-emerald-500 text-white font-medium text-xs shadow transition"
                    >
                      Review & Disposition
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* HITL Review Modal */}
      {modalOpen && selectedEncounter && (
        <HitlReviewModal
          encounter={selectedEncounter}
          accessToken={session?.accessToken}
          onClose={() => setModalOpen(false)}
          onSuccess={(updated) => {
            setReviewSuccessMsg(`Disposition updated for encounter: ${updated.status} (ESI ${updated.final_esi})`);
            fetchQueue();
          }}
        />
      )}
    </div>
  );
}
