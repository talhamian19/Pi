"use client";
import type { StrategyStats } from "@/types";
import { formatStrategyName, cn } from "@/lib/utils";
import { BarChart2 } from "lucide-react";

interface Props {
  strategies?: StrategyStats[];
}

export function StrategyBreakdownTable({ strategies }: Props) {
  if (!strategies || strategies.length === 0) {
    return (
      <div className="bg-card border border-border rounded-lg p-4 flex items-center justify-center h-64">
        <div className="text-center">
          <BarChart2 className="w-8 h-8 text-muted-foreground mx-auto mb-2 opacity-30" />
          <p className="text-sm text-muted-foreground">No strategy data yet</p>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <h3 className="text-sm font-semibold text-foreground mb-4 flex items-center gap-2">
        <BarChart2 className="w-4 h-4 text-primary" />
        Strategy Performance
      </h3>

      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-border">
              <th className="text-left pb-2 text-muted-foreground font-medium">Strategy</th>
              <th className="text-right pb-2 text-muted-foreground font-medium">Trades</th>
              <th className="text-right pb-2 text-muted-foreground font-medium">Win%</th>
              <th className="text-right pb-2 text-muted-foreground font-medium">PF</th>
              <th className="text-right pb-2 text-muted-foreground font-medium">Pips</th>
              <th className="text-right pb-2 text-muted-foreground font-medium">Exp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {strategies
              .sort((a, b) => b.total_pips - a.total_pips)
              .map((s) => (
                <tr key={s.strategy_name} className="hover:bg-accent/50 transition-colors">
                  <td className="py-2 font-medium text-foreground">
                    {formatStrategyName(s.strategy_name)}
                  </td>
                  <td className="py-2 text-right text-muted-foreground">{s.total_signals}</td>
                  <td className={cn(
                    "py-2 text-right font-mono font-semibold",
                    s.win_rate >= 0.5 ? "text-green-400" : s.win_rate >= 0.4 ? "text-yellow-400" : "text-red-400"
                  )}>
                    {(s.win_rate * 100).toFixed(0)}%
                  </td>
                  <td className={cn(
                    "py-2 text-right font-mono",
                    s.profit_factor >= 1.5 ? "text-green-400" : s.profit_factor >= 1.0 ? "text-yellow-400" : "text-red-400"
                  )}>
                    {s.profit_factor.toFixed(2)}
                  </td>
                  <td className={cn(
                    "py-2 text-right font-mono",
                    s.total_pips >= 0 ? "text-green-400" : "text-red-400"
                  )}>
                    {s.total_pips >= 0 ? "+" : ""}{s.total_pips.toFixed(1)}
                  </td>
                  <td className={cn(
                    "py-2 text-right font-mono",
                    s.expectancy >= 0 ? "text-green-400" : "text-red-400"
                  )}>
                    {s.expectancy >= 0 ? "+" : ""}{s.expectancy.toFixed(1)}
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
