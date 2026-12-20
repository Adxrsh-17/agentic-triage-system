/**
 * Zustand Store for User Authentication, Role, and Language State.
 */

import { create } from "zustand";
import { Language } from "../lib/i18n";

export interface UserSession {
  userId: string;
  email: string;
  fullName: string;
  role: "NURSE" | "DOCTOR" | "ADMIN";
  tenantId: string;
  accessToken: string;
}

interface AuthState {
  session: UserSession | null;
  language: Language;
  setSession: (session: UserSession | null) => void;
  setLanguage: (lang: Language) => void;
  logout: () => void;
  switchQuickPersona: (role: "NURSE" | "DOCTOR" | "ADMIN") => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  session: {
    userId: "demo-nurse-id",
    email: "nurse@triageflow.io",
    fullName: "Sarah Jenkins, RN",
    role: "NURSE",
    tenantId: "metro-general-ed",
    accessToken: "demo-jwt-token-nurse",
  },
  language: "en",

  setSession: (session) => set({ session }),
  setLanguage: (language) => set({ language }),
  logout: () => set({ session: null }),

  switchQuickPersona: (role) => {
    if (role === "NURSE") {
      set({
        session: {
          userId: "demo-nurse-id",
          email: "nurse@triageflow.io",
          fullName: "Sarah Jenkins, RN",
          role: "NURSE",
          tenantId: "metro-general-ed",
          accessToken: "demo-jwt-token-nurse",
        },
      });
    } else if (role === "DOCTOR") {
      set({
        session: {
          userId: "demo-doctor-id",
          email: "doctor@triageflow.io",
          fullName: "Dr. Marcus Vance, MD",
          role: "DOCTOR",
          tenantId: "metro-general-ed",
          accessToken: "demo-jwt-token-doctor",
        },
      });
    } else {
      set({
        session: {
          userId: "demo-admin-id",
          email: "admin@triageflow.io",
          fullName: "Hospital Administrator",
          role: "ADMIN",
          tenantId: "metro-general-ed",
          accessToken: "demo-jwt-token-admin",
        },
      });
    }
  },
}));
