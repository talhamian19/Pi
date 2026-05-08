import { create } from "zustand";
import type { Tick, Signal, MarketConditions, AnalyticsSummary } from "@/types";

interface MarketState {
  tick: Tick | null;
  signals: Signal[];
  activeSignals: Signal[];
  marketConditions: MarketConditions | null;
  analytics: AnalyticsSummary | null;
  wsConnected: boolean;
  selectedTimeframe: string;
  isGenerating: boolean;

  setTick: (tick: Tick) => void;
  setSignals: (signals: Signal[]) => void;
  addSignal: (signal: Signal) => void;
  updateSignal: (id: string, update: Partial<Signal>) => void;
  setActiveSignals: (signals: Signal[]) => void;
  setMarketConditions: (conditions: MarketConditions) => void;
  setAnalytics: (analytics: AnalyticsSummary) => void;
  setWsConnected: (connected: boolean) => void;
  setSelectedTimeframe: (tf: string) => void;
  setIsGenerating: (v: boolean) => void;
}

export const useMarketStore = create<MarketState>((set, get) => ({
  tick: null,
  signals: [],
  activeSignals: [],
  marketConditions: null,
  analytics: null,
  wsConnected: false,
  selectedTimeframe: "H1",
  isGenerating: false,

  setTick: (tick) => set({ tick }),
  setSignals: (signals) => set({ signals }),
  addSignal: (signal) =>
    set((state) => ({
      signals: [signal, ...state.signals].slice(0, 200),
      activeSignals: signal.status === "active"
        ? [signal, ...state.activeSignals]
        : state.activeSignals,
    })),
  updateSignal: (id, update) =>
    set((state) => ({
      signals: state.signals.map((s) => (s.id === id ? { ...s, ...update } : s)),
      activeSignals: state.activeSignals
        .map((s) => (s.id === id ? { ...s, ...update } : s))
        .filter((s) => s.status === "active"),
    })),
  setActiveSignals: (activeSignals) => set({ activeSignals }),
  setMarketConditions: (marketConditions) => set({ marketConditions }),
  setAnalytics: (analytics) => set({ analytics }),
  setWsConnected: (wsConnected) => set({ wsConnected }),
  setSelectedTimeframe: (selectedTimeframe) => set({ selectedTimeframe }),
  setIsGenerating: (isGenerating) => set({ isGenerating }),
}));
