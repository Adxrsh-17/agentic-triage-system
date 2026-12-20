"use client";

import React from "react";
import { IntakeForm } from "../../../components/intake/IntakeForm";

export default function IntakePage() {
  return (
    <div className="space-y-6">
      <div className="border-b border-slate-800 pb-4">
        <h1 className="text-2xl font-bold text-white tracking-tight">Clinical Triage Intake</h1>
        <p className="text-xs text-slate-400 mt-1">
          Enter patient demographics, narrative chief complaints, and objective vitals for real-time ESI decision support.
        </p>
      </div>

      <IntakeForm />
    </div>
  );
}
