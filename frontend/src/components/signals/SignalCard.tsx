"use client";
import type { Signal } from "@/types";
import {
  formatPrice, formatPips, formatPct, formatTimestamp, timeAgo,
  getDirectionBg, getOutcomeColor, getStatusColor, getConfidenceColor,
  formatStrategyName, formatSession, cn
} from "@/lib/utils";
import { TrendingUp, TrendingDown, Clock, Target, Shield, ChevronDown, ChevronUp } from "lucide-react";
import { useState } from "react";

interface SignalCardProps {
  signal: Signal;
}

export function SignalCard({ signal }: SignalCardProps) {
  const [expanded, setExpanded] = useState(false);
  const isBuy = signal.direction === "BUY";
  const riskPips = Math.abs(signal.entry_price - signal.stop_loss);
  const rewardPips = Math.abs(signal.take_profit_1 - signal.entry_price);

  return (
    <div className={cn(
      "bg-card border rounded-lg overflow-hidden transition-all duration-200 card-hover",
      signal.status === "active" ? "border-primary/30" : "border-border",
    )}>
      {/* Signal Quality Stripe */}
      <div className={cn(
        "h-1",
        signal.confidence_score >= 75 ? "bg-green-400" :
        signal.confidence_score >= 60 ? "bg-yellow-400" :
        signal.confidence_score >= 45 ? "bg-orange-400" : "bg-red-400"
      )} />

      <div className="p-4">
        {/* Header Row */}
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <span className={cn("px-2 py-1 rounded border text-xs font-bold", getDirectionBg(signal.direction))}>
              {isBuy ? <TrendingUp className="w-3 h-3 inline mr-1" /> : <TrendingDown className="w-3 h-3 inline mr-1" />}
              {signal.direction}
            </span>
            <span className="text-xs text-muted-foreground bg-accent px-2 py-1 rounded">
              {signal.timeframe}
            </span>
            <span className="text-xs text-muted-foreground">
              {formatStrategyName(signal.strategy_name)}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <div className="text-right">
              <div className={cn("text-sm font-bold", getConfidenceColor(signal.confidence_score))}>
                {signal.confidence_score.toFixed(0)}%
              </div>
              <div className="text-xs text-muted-foreground">confidence</div>
            </div>
            {signal.status !== "active" && (
              <span className={cn("text-xs font-semibold", getStatusColor(signal.status))}>
                {signal.status.replace("_", " ").toUpperCase()}
              </span>
            )}
          </div>
        </div>

        {/* Price Levels */}
        <div className="grid grid-cols-3 gap-2 mb-3">
          <div className="text-center">
            <div className="text-xs text-muted-foreground mb-1 flex items-center justify-center gap-1">
              <Target className="w-3 h-3" /> Entry
            </div>
            <div className="text-sm font-mono font-bold text-foreground">
              {formatPrice(signal.entry_price)}
            </div>
          </div>
          <div className="text-center">
            <div className="text-xs text-muted-foreground mb-1 flex items-center justify-center gap-1">
              <Shield className="w-3 h-3" /> Stop
            </div>
            <div className="text-sm font-mono font-bold text-red-400">
              {formatPrice(signal.stop_loss)}
            </div>
          </div>
          <div className="text-center">
            <div className="text-xs text-muted-foreground mb-1 flex items-center justify-center gap-1">
              <Target className="w-3 h-3" /> TP1
            </div>
            <div className="text-sm font-mono font-bold text-green-400">
              {formatPrice(signal.take_profit_1)}
            </div>
          </div>
        </div>

        {/* Risk/Reward Bar */}
        <div className="mb-3">
          <div className="flex justify-between text-xs text-muted-foreground mb-1">
            <span>Risk: {riskPips.toFixed(1)} pips</span>
            <span className="font-semibold text-foreground">RR: 1:{signal.risk_reward_ratio.toFixed(2)}</span>
            <span>Reward: {rewardPips.toFixed(1)} pips</span>
          </div>
          <div className="h-2 bg-accent rounded-full overflow-hidden flex">
            <div
              className="h-full bg-red-400/60"
              style={{ width: `${100 / (1 + signal.risk_reward_ratio)}%` }}
            />
            <div
              className="h-full bg-green-400/60"
              style={{ width: `${(100 * signal.risk_reward_ratio) / (1 + signal.risk_reward_ratio)}%` }}
            />
          </div>
        </div>

        {/* Context Row */}
        <div className="flex flex-wrap gap-2 mb-3">
          {signal.session && (
            <span className="text-xs bg-accent text-muted-foreground px-2 py-0.5 rounded">
              {formatSession(signal.session)}
            </span>
          )}
          {signal.market_regime && (
            <span className="text-xs bg-accent text-muted-foreground px-2 py-0.5 rounded capitalize">
              {signal.market_regime.replace("_", " ")}
            </span>
          )}
          {signal.htf_bias && (
            <span className={cn(
              "text-xs px-2 py-0.5 rounded",
              signal.htf_bias === "bullish" ? "bg-green-400/10 text-green-400" :
              signal.htf_bias === "bearish" ? "bg-red-400/10 text-red-400" :
              "bg-accent text-muted-foreground"
            )}>
              HTF: {signal.htf_bias}
            </span>
          )}
          {signal.ml_score && (
            <span className="text-xs bg-primary/10 text-primary px-2 py-0.5 rounded">
              ML: {signal.ml_score.toFixed(0)}%
            </span>
          )}
        </div>

        {/* Outcome (if closed) */}
        {signal.outcome !== "pending" && signal.pnl_pips !== undefined && (
          <div className={cn(
            "flex items-center justify-between p-2 rounded-md border mb-3",
            signal.outcome === "win"
              ? "bg-green-400/5 border-green-400/20"
              : "bg-red-400/5 border-red-400/20"
          )}>
            <span className={cn("text-sm font-bold", getOutcomeColor(signal.outcome))}>
              {signal.outcome.toUpperCase()}
            </span>
            <span className={cn("text-sm font-mono font-bold", getOutcomeColor(signal.outcome))}>
              {formatPips(signal.pnl_pips || 0)} pips
            </span>
          </div>
        )}

        {/* Footer */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-1 text-xs text-muted-foreground">
            <Clock className="w-3 h-3" />
            {timeAgo(signal.generated_at)}
          </div>

          <button
            onClick={() => setExpanded(!expanded)}
            className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors"
          >
            Details
            {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        </div>

        {/* Expanded Details */}
        {expanded && (
          <div className="mt-3 pt-3 border-t border-border space-y-2 animate-fade-in">
            {/* Indicators */}
            {(signal.rsi_value || signal.adx_value) && (
              <div className="grid grid-cols-3 gap-2">
                {signal.rsi_value && (
                  <div className="text-center bg-accent rounded-md p-2">
                    <div className="text-xs text-muted-foreground">RSI</div>
                    <div className="text-sm font-mono">{signal.rsi_value.toFixed(1)}</div>
                  </div>
                )}
                {signal.adx_value && (
                  <div className="text-center bg-accent rounded-md p-2">
                    <div className="text-xs text-muted-foreground">ADX</div>
                    <div className="text-sm font-mono">{signal.adx_value.toFixed(1)}</div>
                  </div>
                )}
                {signal.atr_at_signal && (
                  <div className="text-center bg-accent rounded-md p-2">
                    <div className="text-xs text-muted-foreground">ATR</div>
                    <div className="text-sm font-mono">{signal.atr_at_signal.toFixed(2)}</div>
                  </div>
                )}
              </div>
            )}

            {/* Reasoning */}
            {signal.reasoning && (
              <div className="bg-accent rounded-md p-2">
                <div className="text-xs text-muted-foreground mb-1">Analysis</div>
                <div className="text-xs text-foreground leading-relaxed">{signal.reasoning}</div>
              </div>
            )}

            {/* Conditions */}
            {signal.conditions_met && signal.conditions_met.length > 0 && (
              <div>
                <div className="text-xs text-muted-foreground mb-1">Conditions Met ({signal.conditions_met.length})</div>
                <div className="space-y-1">
                  {signal.conditions_met.map((c, i) => (
                    <div key={i} className="flex items-start gap-1 text-xs text-green-400">
                      <span className="mt-0.5">✓</span>
                      <span>{c}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {signal.take_profit_2 && (
              <div className="flex justify-between text-xs">
                <span className="text-muted-foreground">TP2</span>
                <span className="font-mono text-green-400">{formatPrice(signal.take_profit_2)}</span>
              </div>
            )}
            {signal.take_profit_3 && (
              <div className="flex justify-between text-xs">
                <span className="text-muted-foreground">TP3</span>
                <span className="font-mono text-green-400">{formatPrice(signal.take_profit_3)}</span>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
