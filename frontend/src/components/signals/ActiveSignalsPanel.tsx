"use client";
import { useMarketStore } from "@/store/useMarketStore";
import { SignalCard } from "./SignalCard";
import { Activity } from "lucide-react";

export function ActiveSignalsPanel() {
  const { activeSignals } = useMarketStore();

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Activity className="w-4 h-4 text-primary" />
          <h2 className="text-sm font-semibold text-foreground">Active Signals</h2>
          {activeSignals.length > 0 && (
            <span className="bg-primary/20 text-primary text-xs px-2 py-0.5 rounded-full font-medium">
              {activeSignals.length}
            </span>
          )}
        </div>
        <div className="text-xs text-muted-foreground">Paper Trading Mode</div>
      </div>

      {activeSignals.length === 0 ? (
        <div className="text-center py-12">
          <Activity className="w-8 h-8 text-muted-foreground mx-auto mb-3 opacity-30" />
          <p className="text-sm text-muted-foreground">No active signals</p>
          <p className="text-xs text-muted-foreground mt-1">
            Signals are generated every 15 minutes when conditions are met
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {activeSignals.map((signal) => (
            <SignalCard key={signal.id} signal={signal} />
          ))}
        </div>
      )}
    </div>
  );
}
