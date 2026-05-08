"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { signalApi } from "@/lib/api";
import { SignalCard } from "./SignalCard";
import { RefreshCw, Filter, Download } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Signal } from "@/types";

const DIRECTIONS = ["ALL", "BUY", "SELL"];
const OUTCOMES = ["ALL", "win", "loss", "pending"];
const STRATEGIES = ["ALL", "trend_following", "mean_reversion", "smart_money", "volatility_breakout", "momentum"];
const TIMEFRAMES = ["ALL", "M15", "H1", "H4"];

export function SignalsPage() {
  const [direction, setDirection] = useState("ALL");
  const [outcome, setOutcome] = useState("ALL");
  const [strategy, setStrategy] = useState("ALL");
  const [timeframe, setTimeframe] = useState("ALL");
  const [page, setPage] = useState(1);

  const params: Record<string, string | number> = { page, per_page: 20 };
  if (direction !== "ALL") params.direction = direction;
  if (outcome !== "ALL") params.outcome = outcome;
  if (strategy !== "ALL") params.strategy = strategy;
  if (timeframe !== "ALL") params.timeframe = timeframe;

  const { data, isLoading, refetch } = useQuery({
    queryKey: ["signals", params],
    queryFn: () => signalApi.list(params).then((r) => r.data),
    staleTime: 30_000,
  });

  const signals: Signal[] = data?.signals || [];
  const total = data?.total || 0;
  const pages = data?.pages || 1;

  const exportCSV = () => {
    const rows = [
      ["Direction", "Strategy", "Timeframe", "Entry", "Stop", "TP1", "RR", "Confidence", "Outcome", "PnL Pips", "Generated At"],
      ...signals.map((s) => [
        s.direction, s.strategy_name, s.timeframe,
        s.entry_price, s.stop_loss, s.take_profit_1,
        s.risk_reward_ratio, s.confidence_score.toFixed(0),
        s.outcome, s.pnl_pips || "", s.generated_at,
      ]),
    ];
    const csv = rows.map((r) => r.join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `xauusd_signals_${new Date().toISOString().split("T")[0]}.csv`;
    a.click();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-foreground">Signal History</h1>
        <div className="flex items-center gap-2">
          <button
            onClick={() => refetch()}
            className="text-muted-foreground hover:text-foreground transition-colors"
          >
            <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
          </button>
          <button
            onClick={exportCSV}
            className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground border border-border px-2 py-1 rounded-md transition-colors"
          >
            <Download className="w-3 h-3" /> Export CSV
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-card border border-border rounded-lg p-4">
        <div className="flex items-center gap-2 mb-3">
          <Filter className="w-4 h-4 text-muted-foreground" />
          <span className="text-xs text-muted-foreground font-medium">Filters</span>
          <span className="text-xs text-muted-foreground">{total} total</span>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {[
            { label: "Direction", value: direction, set: setDirection, options: DIRECTIONS },
            { label: "Outcome", value: outcome, set: setOutcome, options: OUTCOMES },
            { label: "Strategy", value: strategy, set: setStrategy, options: STRATEGIES },
            { label: "Timeframe", value: timeframe, set: setTimeframe, options: TIMEFRAMES },
          ].map(({ label, value, set, options }) => (
            <div key={label}>
              <label className="text-xs text-muted-foreground mb-1 block">{label}</label>
              <select
                value={value}
                onChange={(e) => { set(e.target.value); setPage(1); }}
                className="w-full text-xs bg-accent border border-border rounded-md px-2 py-1.5 text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
              >
                {options.map((o) => <option key={o} value={o}>{o === "ALL" ? "All" : o}</option>)}
              </select>
            </div>
          ))}
        </div>
      </div>

      {/* Signal Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="bg-card border border-border rounded-lg h-64 animate-pulse" />
          ))}
        </div>
      ) : signals.length === 0 ? (
        <div className="text-center py-16 text-muted-foreground">
          No signals found for the selected filters
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {signals.map((s) => <SignalCard key={s.id} signal={s} />)}
        </div>
      )}

      {/* Pagination */}
      {pages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            disabled={page === 1}
            onClick={() => setPage((p) => p - 1)}
            className="px-3 py-1 text-xs border border-border rounded-md disabled:opacity-40 hover:bg-accent"
          >
            Previous
          </button>
          <span className="text-xs text-muted-foreground">
            Page {page} of {pages}
          </span>
          <button
            disabled={page === pages}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1 text-xs border border-border rounded-md disabled:opacity-40 hover:bg-accent"
          >
            Next
          </button>
        </div>
      )}
    </div>
  );
}
