import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { HorizonMin } from "./types";

interface UIState {
  selectedPair: string;
  horizon: HorizonMin;
  theme: "dark" | "light";
  useLocalTime: boolean;
  compareAtr: boolean;
  balance: number;
  riskPct: number;
  setSelectedPair: (pair: string) => void;
  setHorizon: (h: HorizonMin) => void;
  toggleTheme: () => void;
  setUseLocalTime: (v: boolean) => void;
  toggleCompareAtr: () => void;
  setBalance: (v: number) => void;
  setRiskPct: (v: number) => void;
}

export const useUIStore = create<UIState>()(
  persist(
    (set) => ({
      selectedPair: "EURUSD",
      horizon: 60,
      theme: "dark",
      useLocalTime: false,
      compareAtr: true,
      balance: 10000,
      riskPct: 1.0,
      setSelectedPair: (selectedPair) => set({ selectedPair }),
      setHorizon: (horizon) => set({ horizon }),
      toggleTheme: () =>
        set((s) => ({ theme: s.theme === "dark" ? "light" : "dark" })),
      setUseLocalTime: (useLocalTime) => set({ useLocalTime }),
      toggleCompareAtr: () => set((s) => ({ compareAtr: !s.compareAtr })),
      setBalance: (balance) => set({ balance: Math.max(100, balance || 100) }),
      setRiskPct: (riskPct) => set({ riskPct: Math.min(10, Math.max(0.1, riskPct || 0.5)) }),
    }),
    { name: "fx-move-ui" }
  )
);
