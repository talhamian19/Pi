"use client";
import { MainLayout } from "@/components/layout/MainLayout";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { backtestApi } from "@/lib/api";
import { cn } from "@/lib/utils";
import { FlaskConical, Play, CheckCircle, Clock, XCircle } from "lucide-react";
import toast from "react-hot-toast";
import type { BacktestResult } from "@/types";

const STRATEGIES = ["trend_following", "mean_reversion", "smart_money", "volatility_breakout", "momentum"];
const TIMEFRAMES = ["M15", "H1", "H4"];

export default function BacktestsPage() {
  const [form, setForm] = useState({
    strategy_name: "trend_following",
    timeframe: "H1",
    start_date: "2024-01-01",
    end_date: "2024-12-31",
    initial_balance: 10000,
    risk_per_trade_pct: 0.5,
    spread_pips: 3.0,
    slippage_pips: 1.0,
    walk_forward: false,
    monte_carlo_runs: 0,
  });

  const { data: runs, refetch } = useQuery({
    queryKey: ["backtests"],
    queryFn: () => backtestApi.list().then((r) => r.data),
    refetchInterval: 5000,
  });

  const { mutate: runBacktest, isPending } = useMutation({
    mutationFn: () => backtestApi.run({
      ...form,
      start_date: new Date(form.start_date).toISOString(),
      end_date: new Date(form.end_date).toISOString(),
    }),
    onSuccess: () => {
      toast.success("Backtest started");
      refetch();
    },
    onError: () => toast.error("Failed to start backtest"),
  });

  return (
    <MainLayout>
      <div className="space-y-6">
        <h1 className="text-xl font-bold text-foreground flex items-center gap-2">
          <FlaskConical className="w-5 h-5 text-primary" />
          Backtesting Engine
        </h1>

        <div className="bg-amber-400/10 border border-amber-400/20 rounded-lg p-3">
          <p className="text-xs text-amber-400">
            <strong>Important:</strong> Backtests include realistic spread ({form.spread_pips} pips) and slippage ({form.slippage_pips} pips).
            Walk-forward mode only reports out-of-sample results. Past performance does NOT guarantee future results.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Config Panel */}
          <div className="bg-card border border-border rounded-lg p-4 space-y-4">
            <h2 className="text-sm font-semibold text-foreground">Configuration</h2>

            {[
              { label: "Strategy", key: "strategy_name", options: STRATEGIES },
              { label: "Timeframe", key: "timeframe", options: TIMEFRAMES },
            ].map(({ label, key, options }) => (
              <div key={key}>
                <label className="text-xs text-muted-foreground mb-1 block">{label}</label>
                <select
                  value={(form as Record<string, string | number | boolean>)[key] as string}
                  onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
                  className="w-full text-xs bg-accent border border-border rounded-md px-2 py-1.5 text-foreground"
                >
                  {options.map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              </div>
            ))}

            {[
              { label: "Start Date", key: "start_date", type: "date" },
              { label: "End Date", key: "end_date", type: "date" },
              { label: "Initial Balance ($)", key: "initial_balance", type: "number" },
              { label: "Risk per Trade (%)", key: "risk_per_trade_pct", type: "number", step: "0.25" },
              { label: "Spread (pips)", key: "spread_pips", type: "number", step: "0.5" },
              { label: "Slippage (pips)", key: "slippage_pips", type: "number", step: "0.5" },
              { label: "Monte Carlo Runs (0=skip)", key: "monte_carlo_runs", type: "number", step: "100" },
            ].map(({ label, key, type, step }) => (
              <div key={key}>
                <label className="text-xs text-muted-foreground mb-1 block">{label}</label>
                <input
                  type={type}
                  value={(form as Record<string, string | number | boolean>)[key] as string}
                  step={step}
                  onChange={(e) => setForm((f) => ({
                    ...f,
                    [key]: type === "number" ? parseFloat(e.target.value) : e.target.value,
                  }))}
                  className="w-full text-xs bg-accent border border-border rounded-md px-2 py-1.5 text-foreground"
                />
              </div>
            ))}

            <div className="flex items-center gap-2">
              <input
                type="checkbox"
                id="walk_forward"
                checked={form.walk_forward}
                onChange={(e) => setForm((f) => ({ ...f, walk_forward: e.target.checked }))}
                className="rounded"
              />
              <label htmlFor="walk_forward" className="text-xs text-foreground">Walk-Forward Testing</label>
            </div>

            <button
              onClick={() => runBacktest()}
              disabled={isPending}
              className={cn(
                "w-full py-2.5 rounded-md text-sm font-semibold flex items-center justify-center gap-2 transition-all",
                "bg-primary text-primary-foreground hover:bg-primary/90",
                "disabled:opacity-50 disabled:cursor-not-allowed"
              )}
            >
              <Play className="w-4 h-4" />
              {isPending ? "Starting..." : "Run Backtest"}
            </button>
          </div>

          {/* Results */}
          <div className="lg:col-span-2 space-y-3">
            <h2 className="text-sm font-semibold text-foreground">Backtest History</h2>
            {!runs || runs.length === 0 ? (
              <div className="text-center py-16 text-muted-foreground">
                <FlaskConical className="w-8 h-8 mx-auto mb-2 opacity-30" />
                <p className="text-sm">No backtests yet — run your first above</p>
              </div>
            ) : (
              (runs as BacktestResult[]).map((run) => (
                <div key={run.id} className="bg-card border border-border rounded-lg p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-foreground">{run.strategy_name}</span>
                      <span className="text-xs text-muted-foreground bg-accent px-2 py-0.5 rounded">{run.timeframe}</span>
                    </div>
                    <div className={cn("flex items-center gap-1 text-xs", {
                      "text-green-400": run.status === "completed",
                      "text-yellow-400": run.status === "running" || run.status === "pending",
                      "text-red-400": run.status === "failed",
                    })}>
                      {run.status === "completed" && <CheckCircle className="w-3 h-3" />}
                      {(run.status === "running" || run.status === "pending") && <Clock className="w-3 h-3" />}
                      {run.status === "failed" && <XCircle className="w-3 h-3" />}
                      {run.status}
                    </div>
                  </div>
                  {run.status === "completed" && (
                    <div className="grid grid-cols-4 md:grid-cols-6 gap-3 text-center mt-3">
                      {[
                        { label: "Trades", value: String(run.total_trades) },
                        { label: "Win Rate", value: `${(run.win_rate * 100).toFixed(0)}%`, positive: run.win_rate > 0.5 },
                        { label: "Profit Factor", value: run.profit_factor.toFixed(2), positive: run.profit_factor >= 1.5 },
                        { label: "Max DD", value: `${run.max_drawdown_pct.toFixed(1)}%`, negative: run.max_drawdown_pct > 10 },
                        { label: "Total Pips", value: `${run.total_pnl_pips >= 0 ? "+" : ""}${run.total_pnl_pips.toFixed(0)}`, positive: run.total_pnl_pips > 0 },
                        { label: "Expectancy", value: `${run.expectancy_pips >= 0 ? "+" : ""}${run.expectancy_pips.toFixed(1)}`, positive: run.expectancy_pips > 0 },
                      ].map(({ label, value, positive, negative }) => (
                        <div key={label}>
                          <div className="text-xs text-muted-foreground">{label}</div>
                          <div className={cn("text-sm font-mono font-bold", {
                            "text-green-400": positive,
                            "text-red-400": negative,
                            "text-foreground": !positive && !negative,
                          })}>{value}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </MainLayout>
  );
}
