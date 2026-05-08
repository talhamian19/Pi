"use client";
import { useMarketStore } from "@/store/useMarketStore";
import { formatPrice } from "@/lib/utils";
import { Wifi, WifiOff, TrendingUp, TrendingDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

export function TopBar() {
  const { tick, wsConnected, marketConditions } = useMarketStore();
  const prevPrice = useRef<number | null>(null);
  const [priceClass, setPriceClass] = useState("");

  useEffect(() => {
    if (!tick) return;
    if (prevPrice.current !== null) {
      if (tick.mid > prevPrice.current) {
        setPriceClass("price-up");
      } else if (tick.mid < prevPrice.current) {
        setPriceClass("price-down");
      }
      setTimeout(() => setPriceClass(""), 500);
    }
    prevPrice.current = tick.mid;
  }, [tick?.mid]);

  return (
    <header className="h-16 border-b border-border bg-card px-4 lg:px-6 flex items-center justify-between flex-shrink-0">
      {/* Price Display */}
      <div className="flex items-center gap-6">
        <div className="flex items-center gap-3">
          <span className="text-muted-foreground text-sm font-medium">XAU/USD</span>
          {tick ? (
            <div className={cn("flex items-center gap-2", priceClass)}>
              <span className="text-2xl font-bold font-mono text-gold-400">
                {formatPrice(tick.mid)}
              </span>
              <div className="text-xs text-muted-foreground">
                <div>Bid: {formatPrice(tick.bid)}</div>
                <div>Ask: {formatPrice(tick.ask)}</div>
              </div>
              <div className="text-xs text-muted-foreground bg-accent px-2 py-1 rounded">
                Spread: {(tick.spread * 100).toFixed(1)} pts
              </div>
            </div>
          ) : (
            <span className="text-muted-foreground text-sm animate-pulse">Loading...</span>
          )}
        </div>

        {/* Market conditions quick view */}
        {marketConditions && (
          <div className="hidden md:flex items-center gap-4 text-xs text-muted-foreground">
            <span className={cn(
              "px-2 py-1 rounded-md border font-medium",
              marketConditions.trend_direction === "bullish"
                ? "border-green-400/20 text-green-400 bg-green-400/5"
                : "border-red-400/20 text-red-400 bg-red-400/5"
            )}>
              {marketConditions.trend_direction === "bullish" ? <TrendingUp className="inline w-3 h-3 mr-1" /> : <TrendingDown className="inline w-3 h-3 mr-1" />}
              {marketConditions.trend_direction}
            </span>
            <span className="border border-border px-2 py-1 rounded-md">
              {marketConditions.regime}
            </span>
            <span className="border border-border px-2 py-1 rounded-md capitalize">
              {marketConditions.session}
            </span>
          </div>
        )}
      </div>

      {/* Connection status */}
      <div className="flex items-center gap-3">
        <div className={cn(
          "flex items-center gap-2 text-xs",
          wsConnected ? "text-green-400" : "text-red-400"
        )}>
          {wsConnected ? <Wifi className="w-4 h-4" /> : <WifiOff className="w-4 h-4" />}
          <span className="hidden sm:inline">{wsConnected ? "Live" : "Disconnected"}</span>
        </div>

        <div className="h-4 border-r border-border" />

        <div className="text-xs text-muted-foreground">
          <span className="hidden sm:inline">Paper Trading Mode</span>
        </div>
      </div>
    </header>
  );
}
