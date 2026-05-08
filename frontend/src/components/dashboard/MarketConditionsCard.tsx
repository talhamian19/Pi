"use client";
import { useMarketStore } from "@/store/useMarketStore";
import { formatRegime, getRegimeColor, formatSession, cn } from "@/lib/utils";

export function MarketConditionsCard() {
  const { marketConditions } = useMarketStore();

  if (!marketConditions) {
    return (
      <div className="bg-card border border-border rounded-lg p-4 animate-pulse h-48" />
    );
  }

  const mc = marketConditions;

  const indicators = [
    { label: "RSI", value: mc.rsi?.toFixed(1), status: mc.rsi > 70 ? "overbought" : mc.rsi < 30 ? "oversold" : "neutral" },
    { label: "ADX", value: mc.adx?.toFixed(1), status: mc.adx > 30 ? "strong" : mc.adx > 20 ? "moderate" : "weak" },
    { label: "ATR", value: mc.atr?.toFixed(2), status: mc.atr > 5 ? "high" : "normal" },
    { label: "Spread", value: `${(mc.spread * 100).toFixed(1)}pts`, status: "neutral" },
  ];

  return (
    <div className="bg-card border border-border rounded-lg p-4 card-hover">
      <h3 className="text-sm font-semibold text-foreground mb-4">Market Conditions</h3>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Regime</span>
          <span className={cn("text-xs font-semibold", getRegimeColor(mc.regime))}>
            {formatRegime(mc.regime)}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Session</span>
          <span className="text-xs font-medium text-foreground capitalize">
            {formatSession(mc.session)}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Trend</span>
          <span className={cn("text-xs font-medium", mc.trend_direction === "bullish" ? "text-green-400" : "text-red-400")}>
            {mc.trend_direction}
          </span>
        </div>

        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">Volatility</span>
          <span className={cn("text-xs font-medium", mc.volatility_level === "high" ? "text-orange-400" : "text-foreground")}>
            {mc.volatility_level}
          </span>
        </div>

        {mc.is_news_window && (
          <div className="bg-orange-400/10 border border-orange-400/20 rounded-md p-2">
            <span className="text-xs text-orange-400 font-medium">⚠ News Window — Signals Paused</span>
          </div>
        )}
      </div>

      <div className="mt-4 pt-3 border-t border-border grid grid-cols-2 gap-2">
        {indicators.map(({ label, value }) => (
          <div key={label} className="text-center">
            <div className="text-xs text-muted-foreground">{label}</div>
            <div className="text-sm font-mono font-semibold text-foreground">{value}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
