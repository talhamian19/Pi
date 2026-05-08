"use client";
import { useQuery } from "@tanstack/react-query";
import { analyticsApi, signalApi, marketApi } from "@/lib/api";
import { useMarketStore } from "@/store/useMarketStore";
import { useEffect } from "react";
import { MetricsRow } from "./MetricsRow";
import { ActiveSignalsPanel } from "@/components/signals/ActiveSignalsPanel";
import { SignalGeneratorPanel } from "@/components/signals/SignalGeneratorPanel";
import { MarketConditionsCard } from "./MarketConditionsCard";
import { EquityCurveChart } from "@/components/charts/EquityCurveChart";
import { StrategyBreakdownTable } from "@/components/analytics/StrategyBreakdownTable";
import { PriceChart } from "@/components/charts/PriceChart";

export function DashboardPage() {
  const { setAnalytics, setMarketConditions, setActiveSignals } = useMarketStore();

  const { data: analyticsData } = useQuery({
    queryKey: ["analytics", 30],
    queryFn: () => analyticsApi.summary(30).then((r) => r.data),
    refetchInterval: 60_000,
  });

  const { data: marketData } = useQuery({
    queryKey: ["market-conditions"],
    queryFn: () => analyticsApi.marketConditions().then((r) => r.data),
    refetchInterval: 30_000,
  });

  const { data: liveSignals } = useQuery({
    queryKey: ["live-signals"],
    queryFn: () => signalApi.getLive().then((r) => r.data),
    refetchInterval: 30_000,
  });

  useEffect(() => {
    if (analyticsData) setAnalytics(analyticsData);
  }, [analyticsData]);

  useEffect(() => {
    if (marketData) setMarketConditions(marketData);
  }, [marketData]);

  useEffect(() => {
    if (liveSignals) setActiveSignals(liveSignals);
  }, [liveSignals]);

  return (
    <div className="space-y-6">
      {/* Metrics Row */}
      <MetricsRow analytics={analyticsData} />

      {/* Main Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Price Chart — 2/3 width */}
        <div className="xl:col-span-2">
          <PriceChart />
        </div>

        {/* Right Column */}
        <div className="flex flex-col gap-6">
          <MarketConditionsCard />
          <SignalGeneratorPanel />
        </div>
      </div>

      {/* Active Signals */}
      <ActiveSignalsPanel />

      {/* Analytics Row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <EquityCurveChart data={analyticsData?.equity_curve} />
        <StrategyBreakdownTable strategies={analyticsData?.strategy_breakdown} />
      </div>
    </div>
  );
}
