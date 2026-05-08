"use client";
import { useEffect, useRef, useState } from "react";
import { createChart, ColorType, CrosshairMode, IChartApi, ISeriesApi, CandlestickData, Time } from "lightweight-charts";
import { useQuery } from "@tanstack/react-query";
import { marketApi } from "@/lib/api";
import { useMarketStore } from "@/store/useMarketStore";
import type { Candle } from "@/types";
import { cn } from "@/lib/utils";
import { BarChart, RefreshCw } from "lucide-react";

const TIMEFRAMES = ["M15", "H1", "H4"];

export function PriceChart() {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candlestickSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const [selectedTf, setSelectedTf] = useState("H1");
  const { tick } = useMarketStore();

  const { data: candlesData, isLoading, refetch } = useQuery({
    queryKey: ["candles", selectedTf],
    queryFn: () => marketApi.candles(selectedTf, 500).then((r) => r.data),
    staleTime: 60_000,
  });

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      width: chartContainerRef.current.clientWidth,
      height: 320,
      layout: {
        background: { type: ColorType.Solid, color: "hsl(224, 71%, 4%)" },
        textColor: "hsl(215.4, 16.3%, 56.9%)",
      },
      grid: {
        vertLines: { color: "hsl(216, 34%, 12%)" },
        horzLines: { color: "hsl(216, 34%, 12%)" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: "hsl(216, 34%, 17%)",
      },
      timeScale: {
        borderColor: "hsl(216, 34%, 17%)",
        timeVisible: true,
        secondsVisible: false,
      },
    });

    const candlestickSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderUpColor: "#22c55e",
      borderDownColor: "#ef4444",
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    chartRef.current = chart;
    candlestickSeriesRef.current = candlestickSeries;

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, []);

  useEffect(() => {
    if (!candlestickSeriesRef.current || !candlesData?.candles) return;
    const formatted: CandlestickData[] = candlesData.candles
      .filter((c: Candle) => c.open && c.high && c.low && c.close)
      .map((c: Candle) => ({
        time: (new Date(c.timestamp).getTime() / 1000) as Time,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
    candlestickSeriesRef.current.setData(formatted);
    chartRef.current?.timeScale().fitContent();
  }, [candlesData]);

  // Update last candle on tick
  useEffect(() => {
    if (!tick || !candlestickSeriesRef.current || !candlesData?.candles?.length) return;
    const last = candlesData.candles[candlesData.candles.length - 1] as Candle;
    candlestickSeriesRef.current.update({
      time: (new Date(last.timestamp).getTime() / 1000) as Time,
      open: last.open,
      high: Math.max(last.high, tick.mid),
      low: Math.min(last.low, tick.mid),
      close: tick.mid,
    });
  }, [tick?.mid]);

  return (
    <div className="bg-card border border-border rounded-lg overflow-hidden">
      <div className="flex items-center justify-between p-4 border-b border-border">
        <div className="flex items-center gap-2">
          <BarChart className="w-4 h-4 text-primary" />
          <span className="text-sm font-semibold text-foreground">XAU/USD</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex gap-1">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                onClick={() => setSelectedTf(tf)}
                className={cn(
                  "px-2 py-1 text-xs rounded-md transition-colors",
                  selectedTf === tf
                    ? "bg-primary/20 text-primary"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                {tf}
              </button>
            ))}
          </div>
          <button
            onClick={() => refetch()}
            className="text-muted-foreground hover:text-foreground transition-colors"
          >
            <RefreshCw className={cn("w-4 h-4", isLoading && "animate-spin")} />
          </button>
        </div>
      </div>

      {isLoading && (
        <div className="h-80 flex items-center justify-center">
          <RefreshCw className="w-6 h-6 text-muted-foreground animate-spin" />
        </div>
      )}

      <div ref={chartContainerRef} className={cn("w-full", isLoading && "hidden")} />
    </div>
  );
}
