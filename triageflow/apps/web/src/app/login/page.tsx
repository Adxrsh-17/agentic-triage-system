"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Activity, Lock, Mail, ArrowRight, UserCheck, ShieldCheck } from "lucide-react";
import { useAuthStore } from "../../store/auth-store";
import { apiRequest } from "../../lib/api-client";

export default function LoginPage() {
  const router = useRouter();
  const { setSession, switchQuickPersona } = useAuthStore();
  const [email, setEmail] = useState("nurse@triageflow.io");
  const [password, setPassword] = useState("Nurse@1234");
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleQuickLogin = (role: "NURSE" | "DOCTOR" | "ADMIN") => {
    switchQuickPersona(role);
    router.push("/dashboard");
  };

  const handleCustomLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMsg(null);

    try {
      const data = await apiRequest<{
        access_token: string;
        user_id: string;
        email: string;
        full_name: string;
        role: "NURSE" | "DOCTOR" | "ADMIN";
        tenant_id: string;
      }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });

      setSession({
        userId: data.user_id,
        email: data.email,
        fullName: data.full_name,
        role: data.role,
        tenantId: data.tenant_id,
        accessToken: data.access_token,
      });

      router.push("/dashboard");
    } catch (err: any) {
      setErrorMsg(err.message || "Invalid credentials or account lockout.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-center items-center px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        {/* Header */}
        <div className="text-center space-y-2">
          <div className="h-12 w-12 rounded-xl bg-emerald-600/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 mx-auto">
            <Activity className="h-6 w-6" />
          </div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Access TriageFlow</h2>
          <p className="text-xs text-slate-400">Clinical Emergency Decision-Support Portal</p>
        </div>

        {/* Quick Demo Persona Switcher */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-2.5">
          <span className="text-xs font-semibold text-slate-300 block">
            Instant 1-Click Demo Login:
          </span>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => handleQuickLogin("NURSE")}
              className="p-2.5 rounded-lg bg-blue-950/70 border border-blue-500/40 text-blue-200 hover:bg-blue-900/80 transition text-center"
            >
              <div className="text-xs font-bold">Nurse</div>
              <div className="text-[10px] text-blue-400/80">Intake & Queue</div>
            </button>
            <button
              type="button"
              onClick={() => handleQuickLogin("DOCTOR")}
              className="p-2.5 rounded-lg bg-emerald-950/70 border border-emerald-500/40 text-emerald-200 hover:bg-emerald-900/80 transition text-center"
            >
              <div className="text-xs font-bold">Doctor</div>
              <div className="text-[10px] text-emerald-400/80">HITL Review</div>
            </button>
            <button
              type="button"
              onClick={() => handleQuickLogin("ADMIN")}
              className="p-2.5 rounded-lg bg-purple-950/70 border border-purple-500/40 text-purple-200 hover:bg-purple-900/80 transition text-center"
            >
              <div className="text-xs font-bold">Admin</div>
              <div className="text-[10px] text-purple-400/80">Audit & Ops</div>
            </button>
          </div>
        </div>

        {/* Custom Login Form */}
        <form onSubmit={handleCustomLogin} className="bg-slate-900 border border-slate-800 rounded-xl p-6 shadow-xl space-y-4">
          <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider pb-2 border-b border-slate-800">
            Or Authenticate with Account
          </div>

          {errorMsg && (
            <div className="p-3 bg-red-950/80 border border-red-500/40 rounded-lg text-xs text-red-200">
              {errorMsg}
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Facility Email</label>
            <div className="relative">
              <Mail className="h-4 w-4 absolute left-3 top-2.5 text-slate-500" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Password</label>
            <div className="relative">
              <Lock className="h-4 w-4 absolute left-3 top-2.5 text-slate-500" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-9 pr-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>
            <div className="text-[11px] text-slate-500 mt-1">Default demo passwords: Nurse@1234, Doctor@1234</div>
          </div>

          <button
            type="submit"
            disabled={isLoading}
            className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-xs transition flex items-center justify-center gap-2 shadow-lg disabled:opacity-50"
          >
            {isLoading ? "Authenticating..." : "Sign In to TriageFlow"}
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </form>
      </div>
    </div>
  );
}
