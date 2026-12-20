"use client";

import React from "react";
import { Navbar } from "../../components/common/Navbar";
import { DisclaimerBanner } from "../../components/common/DisclaimerBanner";

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <DisclaimerBanner />
      <Navbar />
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8">
        {children}
      </main>
    </div>
  );
}
