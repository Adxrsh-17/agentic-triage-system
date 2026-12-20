"use client";

import React from "react";
import { AlertTriangle } from "lucide-react";
import { useAuthStore } from "../../store/auth-store";
import { i18nDict } from "../../lib/i18n";

export function DisclaimerBanner() {
  const { language } = useAuthStore();
  const t = i18nDict[language];

  return (
    <div className="bg-amber-950/80 border-b border-amber-600/40 px-4 py-2 text-xs text-amber-200 flex items-center justify-between shadow-sm">
      <div className="flex items-center gap-2 max-w-5xl mx-auto">
        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 animate-pulse" />
        <span className="font-medium tracking-wide">
          {t.disclaimerText}
        </span>
      </div>
      <div className="text-[10px] text-amber-400/80 font-mono hidden md:block">
        ESI v4 Calibrated Safety Floor
      </div>
    </div>
  );
}
