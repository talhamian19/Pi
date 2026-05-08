import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { format, formatDistanceToNow } from "date-fns";
import type { SignalDirection, SignalOutcome, SignalStatus } from "@/types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatPrice(price: number, decimals = 2): string {
  return price.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatPips(pips: number): string {
  const sign = pips >= 0 ? "+" : "";
  return `${sign}${pips.toFixed(1)}`;
}

export function formatPct(pct: number): string {
  const sign = pct >= 0 ? "+" : "";
  return `${sign}${pct.toFixed(2)}%`;
}

export function formatTimestamp(ts: string): string {
  return format(new Date(ts), "MMM dd HH:mm");
}

export function timeAgo(ts: string): string {
  return formatDistanceToNow(new Date(ts), { addSuffix: true });
}

export function getDirectionColor(direction: SignalDirection): string {
  if (direction === "BUY") return "text-green-400";
  if (direction === "SELL") return "text-red-400";
  return "text-yellow-400";
}

export function getDirectionBg(direction: SignalDirection): string {
  if (direction === "BUY") return "bg-green-400/10 text-green-400 border-green-400/20";
  if (direction === "SELL") return "bg-red-400/10 text-red-400 border-red-400/20";
  return "bg-yellow-400/10 text-yellow-400 border-yellow-400/20";
}

export function getOutcomeColor(outcome: SignalOutcome): string {
  if (outcome === "win") return "text-green-400";
  if (outcome === "loss") return "text-red-400";
  if (outcome === "breakeven") return "text-yellow-400";
  return "text-muted-foreground";
}

export function getStatusColor(status: SignalStatus): string {
  const map: Record<string, string> = {
    active: "text-yellow-400",
    hit_tp: "text-green-400",
    hit_sl: "text-red-400",
    expired: "text-muted-foreground",
    cancelled: "text-muted-foreground",
    partial_tp: "text-blue-400",
  };
  return map[status] || "text-muted-foreground";
}

export function getConfidenceColor(score: number): string {
  if (score >= 75) return "text-green-400";
  if (score >= 60) return "text-yellow-400";
  if (score >= 45) return "text-orange-400";
  return "text-red-400";
}

export function getConfidenceGrade(score: number): string {
  if (score >= 80) return "A";
  if (score >= 70) return "B";
  if (score >= 60) return "C";
  if (score >= 50) return "D";
  return "F";
}

export function formatStrategyName(name: string): string {
  return name
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export function formatSession(session: string): string {
  const map: Record<string, string> = {
    london: "London",
    new_york: "New York",
    asian: "Asian",
    overlap_close: "Overlap/Close",
    off_hours: "Off Hours",
  };
  return map[session] || session;
}

export function formatRegime(regime: string): string {
  const map: Record<string, string> = {
    trending_up: "Trending Up",
    trending_down: "Trending Down",
    ranging: "Ranging",
    transitioning: "Transitioning",
    volatile: "Volatile",
    unknown: "Unknown",
  };
  return map[regime] || regime;
}

export function getRegimeColor(regime: string): string {
  if (regime === "trending_up") return "text-green-400";
  if (regime === "trending_down") return "text-red-400";
  if (regime === "ranging") return "text-blue-400";
  if (regime === "volatile") return "text-orange-400";
  return "text-muted-foreground";
}
