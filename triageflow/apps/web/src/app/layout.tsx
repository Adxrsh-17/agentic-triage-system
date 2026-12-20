import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "TriageFlow | Clinical Triage Decision-Support Platform",
  description:
    "Production-style, full-stack clinical triage decision-support copilot utilizing ESI v4 safety floors, multi-tier fallback, and human-in-the-loop oversight.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="bg-slate-950 text-slate-100 antialiased selection:bg-emerald-500 selection:text-slate-950">
        {children}
      </body>
    </html>
  );
}
