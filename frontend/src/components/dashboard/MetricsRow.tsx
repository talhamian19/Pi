"use client";
import type { AnalyticsSummary } from "@/types";
import { formatPct, formatPips } from "@/lib/utils";
import { TrendingUp, TrendingDown, Target, Activity, BarChart2, Shield } from "lucide-react";

interface MetricCardProps {
  label: string;
  value: string;
  subtitle?: string;
  icon: React.ReactNode;
  positive?: boolean;
  negative?: boolean;
}

function MetricCard({ label, value, subtitle, icon, positive, negative }: MetricCardProps) {
  return (
    <div className="bg-card border border-border rounded-lg p-4 card-hover">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-muted-foreground font-medium uppercase tracking-wider">{label}</span>
        <div className="text-muted-foreground opacity-50">{icon}</div>
      </div>
      <div className={`text-2xl font-bold font-mono ${
        positive ? "text-green-400" : negative ? "text-red-400" : "text-foreground"
      }`}>
        {value}
      </div>
      {subtitle && (
        <div className="text-xs text-muted-foreground mt-1">{subtitle}</div>
      )}
    </div>
  );
}

export function MetricsRow({ analytics }: { analytics?: AnalyticsSummary }) {
  if (!analytics) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {Array.from({ length: 6 }).map((_, i) => (
          <div key={i} className="bg-card border border-border rounded-lg p-4 animate-pulse h-24" />
        ))}
      </div>
    );
  }

  const metrics = [
    {
      label: "Win Rate",
      value: `${(analytics.win_rate * 100).toFixed(1)}%`,
      subtitle: `${analytics.total_trades} trades`,
      icon: <Target className="w-4 h-4" />,
      positive: analytics.win_rate > 0.5,
      negative: analytics.win_rate < 0.4,
    },
    {
      label: "Expectancy",
      value: formatPips(analytics.expectancy_pips),
      subtitle: "pips per trade",
      icon: <TrendingUp className="w-4 h-4" />,
      positive: analytics.expectancy_pips > 0,
      negative: analytics.expectancy_pips < 0,
    },
    {
      label: "Profit Factor",
      value: analytics.profit_factor.toFixed(2),
      subtitle: "> 1.5 is good",
      icon: <BarChart2 className="w-4 h-4" />,
      positive: analytics.profit_factor >= 1.5,
      negative: analytics.profit_factor < 1.0,
    },
    {
      label: "Sharpe Ratio",
      value: analytics.sharpe_ratio ? analytics.sharpe_ratio.toFixed(2) : "N/A",
      subtitle: "> 1.0 target",
      icon: <Activity className="w-4 h-4" />,
      positive: (analytics.sharpe_ratio || 0) >= 1.0,
      negative: (analytics.sharpe_ratio || 0) < 0,
    },
    {
      label: "Max Drawdown",
      value: formatPct(-Math.abs(analytics.max_drawdown_pct)),
      subtitle: `${analytics.max_drawdown_pips.toFixed(0)} pips`,
      icon: <TrendingDown className="w-4 h-4" />,
      negative: analytics.max_drawdown_pct > 5,
    },
    {
      label: "Total PnL",
      value: formatPips(analytics.total_pips),
      subtitle: formatPct(analytics.total_pct),
      icon: <Shield className="w-4 h-4" />,
      positive: analytics.total_pips > 0,
      negative: analytics.total_pips < 0,
    },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
      {metrics.map((m) => (
        <MetricCard key={m.label} {...m} />
      ))}
    </div>
  );
}
