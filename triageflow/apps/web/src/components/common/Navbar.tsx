"use client";

import React from "react";
import Link from "next/link";
import { Activity, ShieldCheck, UserCheck, LogOut, Globe } from "lucide-react";
import { useAuthStore } from "../../store/auth-store";
import { i18nDict, Language } from "../../lib/i18n";

export function Navbar() {
  const { session, language, setLanguage, logout, switchQuickPersona } = useAuthStore();
  const t = i18nDict[language];

  const roleColors: Record<string, string> = {
    NURSE: "bg-blue-900/60 text-blue-300 border-blue-500/40",
    DOCTOR: "bg-emerald-900/60 text-emerald-300 border-emerald-500/40",
    ADMIN: "bg-purple-900/60 text-purple-300 border-purple-500/40",
  };

  return (
    <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
        {/* Brand */}
        <div className="flex items-center gap-6">
          <Link href="/dashboard" className="flex items-center gap-2.5 group">
            <div className="h-9 w-9 rounded-lg bg-emerald-600/20 border border-emerald-500/40 flex items-center justify-center text-emerald-400 group-hover:scale-105 transition-transform">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <span className="font-bold text-lg text-slate-100 tracking-tight">Triage<span className="text-emerald-400">Flow</span></span>
              <span className="text-[10px] block font-mono text-slate-400 uppercase tracking-wider">Clinical Copilot</span>
            </div>
          </Link>

          {/* Navigation Links */}
          <nav className="hidden md:flex items-center gap-1 text-sm font-medium">
            <Link
              href="/dashboard"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              {t.navDashboard}
            </Link>
            <Link
              href="/dashboard/intake"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              {t.navIntake}
            </Link>
            <Link
              href="/dashboard/queue"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              {t.navQueue}
            </Link>
            <Link
              href="/dashboard/analytics"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              Analytics
            </Link>
            <Link
              href="/dashboard/feedback"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              Feedback
            </Link>
            <Link
              href="/dashboard/audit"
              className="px-3 py-1.5 rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              Audit
            </Link>
          </nav>
        </div>

        {/* Right Tools & Profile */}
        <div className="flex items-center gap-3">
          {/* Language Switcher */}
          <div className="flex items-center bg-slate-800/80 rounded-lg p-0.5 border border-slate-700/60 text-xs">
            <button
              onClick={() => setLanguage("en")}
              className={`px-2 py-1 rounded transition ${language === "en" ? "bg-slate-700 text-white font-semibold" : "text-slate-400 hover:text-slate-200"}`}
            >
              EN
            </button>
            <button
              onClick={() => setLanguage("ta")}
              className={`px-2 py-1 rounded transition ${language === "ta" ? "bg-slate-700 text-white font-semibold" : "text-slate-400 hover:text-slate-200"}`}
            >
              தமிழ்
            </button>
          </div>

          {/* Persona Switcher Dropdown / Quick Pills */}
          <div className="hidden lg:flex items-center gap-1.5 text-xs bg-slate-800/50 p-1 rounded-lg border border-slate-700/40">
            <span className="text-slate-400 text-[11px] px-1 font-mono">Persona:</span>
            <button
              onClick={() => switchQuickPersona("NURSE")}
              className={`px-2 py-0.5 rounded text-[11px] transition ${session?.role === "NURSE" ? "bg-blue-600 text-white font-medium" : "text-slate-400 hover:text-slate-200"}`}
            >
              Nurse
            </button>
            <button
              onClick={() => switchQuickPersona("DOCTOR")}
              className={`px-2 py-0.5 rounded text-[11px] transition ${session?.role === "DOCTOR" ? "bg-emerald-600 text-white font-medium" : "text-slate-400 hover:text-slate-200"}`}
            >
              Doctor
            </button>
            <button
              onClick={() => switchQuickPersona("ADMIN")}
              className={`px-2 py-0.5 rounded text-[11px] transition ${session?.role === "ADMIN" ? "bg-purple-600 text-white font-medium" : "text-slate-400 hover:text-slate-200"}`}
            >
              Admin
            </button>
          </div>

          {/* User Badge */}
          {session && (
            <div className="flex items-center gap-2 pl-2 border-l border-slate-800">
              <div className="text-right hidden sm:block">
                <div className="text-xs font-medium text-slate-200">{session.fullName}</div>
                <div className="text-[10px] text-slate-400 font-mono">Metropolitan General ED</div>
              </div>
              <span
                className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${roleColors[session.role] || "bg-slate-800 text-slate-300 border-slate-700"}`}
              >
                {session.role}
              </span>
            </div>
          )}

          {/* Sign out */}
          <Link
            href="/login"
            onClick={logout}
            className="p-2 text-slate-400 hover:text-red-400 hover:bg-slate-800/80 rounded-lg transition"
            title={t.navLogout}
          >
            <LogOut className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </header>
  );
}
