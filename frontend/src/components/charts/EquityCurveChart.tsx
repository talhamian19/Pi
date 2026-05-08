"use client";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from "recharts";
import type { EquityCurvePoint } from "@/types";
import { format } from "date-fns";
import { TrendingUp } from "lucide-react";

interface Props {
  data?: EquityCurvePoint[];
}

export function EquityCurveChart({ data }: Props) {
  if (!data || data.length === 0) {
    return (
      <div className="bg-card border border-border rounded-lg p-4 flex items-center justify-center h-64">
        <div className="text-center">
          <TrendingUp className="w-8 h-8 text-muted-foreground mx-auto mb-2 opacity-30" />
          <p className="text-sm text-muted-foreground">No equity data yet</p>
          <p className="text-xs text-muted-foreground mt-1">Generate signals and close trades to see equity curve</p>
        </div>
      </div>
    );
  }

  const chartData = data.map((d) => ({
    date: format(new Date(d.timestamp), "MMM dd"),
    equity: d.equity,
    drawdown: -d.drawdown,
    pips: d.cumulative_pips,
  }));

  const initialEquity = chartData[0]?.equity || 10000;
  const isProfit = (chartData[chartData.length - 1]?.equity || 0) >= initialEquity;

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <h3 className="text-sm font-semibold text-foreground mb-4 flex items-center gap-2">
        <TrendingUp className="w-4 h-4 text-primary" />
        Equity Curve
      </h3>

      <ResponsiveContainer width="100%" height={220}>
        <AreaChart data={chartData} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="equityGradient" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={isProfit ? "#22c55e" : "#ef4444"} stopOpacity={0.3} />
              <stop offset="95%" stopColor={isProfit ? "#22c55e" : "#ef4444"} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(216 34% 17%)" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 10, fill: "hsl(215.4 16.3% 56.9%)" }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 10, fill: "hsl(215.4 16.3% 56.9%)" }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `$${v.toLocaleString()}`}
            width={60}
          />
          <Tooltip
            contentStyle={{
              background: "hsl(224 71% 6%)",
              border: "1px solid hsl(216 34% 17%)",
              borderRadius: "6px",
              fontSize: "12px",
            }}
            formatter={(value: number) => [`$${value.toFixed(2)}`, "Equity"]}
          />
          <ReferenceLine y={initialEquity} stroke="hsl(215.4 16.3% 56.9%)" strokeDasharray="4 4" />
          <Area
            type="monotone"
            dataKey="equity"
            stroke={isProfit ? "#22c55e" : "#ef4444"}
            strokeWidth={2}
            fill="url(#equityGradient)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
