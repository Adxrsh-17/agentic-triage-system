import Link from "next/link";
import { Activity, ShieldCheck, Cpu, ArrowRight, Lock, CheckCircle2, AlertTriangle, Layers } from "lucide-react";

export default function Home() {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col justify-between">
      {/* Disclaimer Top Bar */}
      <div className="bg-amber-950/80 border-b border-amber-600/30 px-4 py-2 text-xs text-amber-200 text-center flex items-center justify-center gap-2">
        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />
        <span>
          <strong>Clinical Decision Support Only:</strong> Not a certified diagnostic medical device. Designed for licensed ED clinician workflow assistance.
        </span>
      </div>

      {/* Hero Section */}
      <main className="max-w-6xl mx-auto px-4 py-16 flex-1 flex flex-col justify-center">
        <div className="text-center space-y-6 max-w-3xl mx-auto">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-950/70 border border-emerald-500/40 text-emerald-400 text-xs font-mono">
            <Activity className="h-3.5 w-3.5" />
            ESI v4 Calibrated • 3-Tier Multi-Agent Fallback
          </div>

          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-white">
            Triage<span className="text-emerald-400">Flow</span>
          </h1>

          <p className="text-lg text-slate-300 leading-relaxed">
            High-reliability emergency department triage copilot. Reconciles Groq LLM clinical reasoning with
            an inviolable deterministic safety floor, windowed NegEx negation resolution, and real-time execution streaming.
          </p>

          {/* Action CTAs */}
          <div className="flex flex-wrap items-center justify-center gap-4 pt-4">
            <Link
              href="/login"
              className="px-6 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm flex items-center gap-2 shadow-lg shadow-emerald-900/30 transition transform hover:-translate-y-0.5"
            >
              Launch Live Copilot
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/dashboard/intake"
              className="px-6 py-3 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 font-semibold text-sm transition"
            >
              Try Intake Form
            </Link>
          </div>
        </div>

        {/* Feature Highlights Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-20">
          <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-6 space-y-3">
            <div className="h-10 w-10 rounded-xl bg-emerald-600/20 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h3 className="text-lg font-semibold text-white">Escalate-Never-Downgrade</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Consensus invariant guarantees that statistical AI models can never downgrade a patient whom physiological
              vital thresholds or red-flag keywords place in an emergency tier.
            </p>
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-6 space-y-3">
            <div className="h-10 w-10 rounded-xl bg-blue-600/20 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <Layers className="h-5 w-5" />
            </div>
            <h3 className="text-lg font-semibold text-white">Multi-Tier Graceful Fallback</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Seamlessly cascades from External Diagnostic APIs to Groq Llama-3.3-70b to 100% offline deterministic rules
              with zero service interruption during provider outages.
            </p>
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-6 space-y-3">
            <div className="h-10 w-10 rounded-xl bg-purple-600/20 border border-purple-500/30 flex items-center justify-center text-purple-400">
              <Lock className="h-5 w-5" />
            </div>
            <h3 className="text-lg font-semibold text-white">Cryptographic Audit Trail</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Append-only SHA-256 hash-chained forensic audit ledger. Every clinician approval, override, and escalation
              is recorded immutably with HL7 FHIR R4 export.
            </p>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-900 py-6 text-center text-xs text-slate-500">
        TriageFlow Decision Support Platform • Designed for Placement Portfolio Defense & Healthcare AI Architecture
      </footer>
    </div>
  );
}
