"use client";
import { MainLayout } from "@/components/layout/MainLayout";
import { useQuery } from "@tanstack/react-query";
import { analyticsApi } from "@/lib/api";
import { MetricsRow } from "@/components/dashboard/MetricsRow";
import { EquityCurveChart } from "@/components/charts/EquityCurveChart";
import { StrategyBreakdownTable } from "@/components/analytics/StrategyBreakdownTable";
import { SessionBreakdownChart } from "@/components/analytics/SessionBreakdownChart";
import { useState } from "react";
import { cn } from "@/lib/utils";

const PERIODS = [7, 30, 90, 180, 365];

export default function AnalyticsPageRoute() {
  const [days, setDays] = useState(30);

  const { data, isLoading } = useQuery({
    queryKey: ["analytics", days],
    queryFn: () => analyticsApi.summary(days).then((r) => r.data),
    staleTime: 60_000,
  });

  return (
    <MainLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold text-foreground">Analytics</h1>
          <div className="flex gap-1">
            {PERIODS.map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={cn(
                  "px-3 py-1.5 text-xs rounded-md border transition-colors",
                  days === d
                    ? "bg-primary/10 border-primary/30 text-primary"
                    : "border-border text-muted-foreground hover:text-foreground"
                )}
              >
                {d}d
              </button>
            ))}
          </div>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="bg-card border border-border rounded-lg h-24 animate-pulse" />
            ))}
          </div>
        ) : (
          <MetricsRow analytics={data} />
        )}

        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <EquityCurveChart data={data?.equity_curve} />
          <SessionBreakdownChart sessions={data?.session_breakdown} />
        </div>

        <StrategyBreakdownTable strategies={data?.strategy_breakdown} />

        {/* Risk Stats */}
        {data && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { label: "Max Drawdown", value: `${data.max_drawdown_pct.toFixed(2)}%`, danger: data.max_drawdown_pct > 5 },
              { label: "Current DD", value: `${data.current_drawdown_pct.toFixed(2)}%`, danger: data.current_drawdown_pct > 3 },
              { label: "Consec. Losses", value: String(data.consecutive_losses), danger: data.consecutive_losses >= 3 },
              { label: "Consec. Wins", value: String(data.consecutive_wins), positive: data.consecutive_wins >= 3 },
            ].map(({ label, value, danger, positive }) => (
              <div key={label} className="bg-card border border-border rounded-lg p-4">
                <div className="text-xs text-muted-foreground mb-1">{label}</div>
                <div className={cn(
                  "text-2xl font-bold font-mono",
                  danger ? "text-red-400" : positive ? "text-green-400" : "text-foreground"
                )}>{value}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </MainLayout>
  );
}
