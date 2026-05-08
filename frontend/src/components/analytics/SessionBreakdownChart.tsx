"use client";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from "recharts";
import type { SessionStats } from "@/types";
import { formatSession } from "@/lib/utils";

interface Props {
  sessions?: SessionStats[];
}

const COLORS = ["#22c55e", "#eab308", "#3b82f6", "#8b5cf6", "#ef4444"];

export function SessionBreakdownChart({ sessions }: Props) {
  if (!sessions || sessions.length === 0) {
    return (
      <div className="bg-card border border-border rounded-lg p-4 flex items-center justify-center h-64">
        <p className="text-sm text-muted-foreground">No session data yet</p>
      </div>
    );
  }

  const data = sessions.map((s) => ({
    session: formatSession(s.session),
    winRate: Math.round(s.win_rate * 100),
    avgPips: s.avg_pips,
    signals: s.signals,
  }));

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <h3 className="text-sm font-semibold text-foreground mb-4">Session Performance</h3>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={data} margin={{ top: 5, right: 10, left: 0, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(216 34% 17%)" />
          <XAxis
            dataKey="session"
            tick={{ fontSize: 10, fill: "hsl(215.4 16.3% 56.9%)" }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 10, fill: "hsl(215.4 16.3% 56.9%)" }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `${v}%`}
          />
          <Tooltip
            contentStyle={{
              background: "hsl(224 71% 6%)",
              border: "1px solid hsl(216 34% 17%)",
              borderRadius: "6px",
              fontSize: "12px",
            }}
            formatter={(value: number) => [`${value}%`, "Win Rate"]}
          />
          <Bar dataKey="winRate" radius={[4, 4, 0, 0]}>
            {data.map((_, index) => (
              <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} opacity={0.8} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
