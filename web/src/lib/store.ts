import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { HorizonMin } from "./types";
import type { AlertRules } from "./math";

const DEFAULT_WATCHLIST = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"];
const DEFAULT_ALERTS: AlertRules = {
  newsIn15m: true,
  calmToBusy: true,
  costTooHigh: false,
  liveDrift: true,
};

interface UIState {
  selectedPair: string;
  horizon: HorizonMin;
  theme: "dark" | "light";
  useLocalTime: boolean;
  compareAtr: boolean;
  balance: number;
  riskPct: number;
  watchlist: string[];
  onboardingDismissed: boolean;
  alertRules: AlertRules;
  setSelectedPair: (pair: string) => void;
  setHorizon: (h: HorizonMin) => void;
  toggleTheme: () => void;
  setUseLocalTime: (v: boolean) => void;
  toggleCompareAtr: () => void;
  setBalance: (v: number) => void;
  setRiskPct: (v: number) => void;
  toggleWatchlist: (pair: string) => void;
  dismissOnboarding: () => void;
  setAlertRule: (key: keyof AlertRules, value: boolean) => void;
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
      watchlist: DEFAULT_WATCHLIST,
      onboardingDismissed: false,
      alertRules: DEFAULT_ALERTS,
      setSelectedPair: (selectedPair) => set({ selectedPair }),
      setHorizon: (horizon) => set({ horizon }),
      toggleTheme: () =>
        set((s) => ({ theme: s.theme === "dark" ? "light" : "dark" })),
      setUseLocalTime: (useLocalTime) => set({ useLocalTime }),
      toggleCompareAtr: () => set((s) => ({ compareAtr: !s.compareAtr })),
      setBalance: (balance) => set({ balance: Math.max(100, balance || 100) }),
      setRiskPct: (riskPct) => set({ riskPct: Math.min(10, Math.max(0.1, riskPct || 0.5)) }),
      toggleWatchlist: (pair) =>
        set((s) => {
          const exists = s.watchlist.includes(pair);
          if (exists && s.watchlist.length > 1) {
            return { watchlist: s.watchlist.filter((p) => p !== pair) };
          }
          if (!exists) {
            return { watchlist: [...s.watchlist, pair] };
          }
          return s;
        }),
      dismissOnboarding: () => set({ onboardingDismissed: true }),
      setAlertRule: (key, value) =>
        set((s) => ({ alertRules: { ...s.alertRules, [key]: value } })),
    }),
    { name: "fx-move-ui" }
  )
);
