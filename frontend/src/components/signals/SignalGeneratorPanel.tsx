"use client";
import { useState } from "react";
import { signalApi } from "@/lib/api";
import { useMarketStore } from "@/store/useMarketStore";
import { Zap, RefreshCw, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import toast from "react-hot-toast";

const TIMEFRAMES = ["M15", "H1", "H4"];

export function SignalGeneratorPanel() {
  const [loading, setLoading] = useState(false);
  const [timeframe, setTimeframe] = useState("H1");
  const { setIsGenerating } = useMarketStore();

  const generate = async () => {
    setLoading(true);
    setIsGenerating(true);
    try {
      const res = await signalApi.generate(timeframe);
      const data = res.data;
      const count = data.signals?.length || 0;
      if (count > 0) {
        toast.success(`${count} signal${count > 1 ? "s" : ""} generated`);
      } else {
        toast("No signals — market conditions don't meet criteria", {
          icon: "ℹ️",
        });
      }
    } catch (e) {
      toast.error("Failed to generate signals");
    } finally {
      setLoading(false);
      setIsGenerating(false);
    }
  };

  return (
    <div className="bg-card border border-border rounded-lg p-4">
      <div className="flex items-center gap-2 mb-4">
        <Zap className="w-4 h-4 text-primary" />
        <h3 className="text-sm font-semibold text-foreground">Signal Generator</h3>
      </div>

      <div className="space-y-3">
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Timeframe</label>
          <div className="flex gap-1">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                onClick={() => setTimeframe(tf)}
                className={cn(
                  "flex-1 py-1.5 text-xs rounded-md border transition-colors",
                  timeframe === tf
                    ? "bg-primary/10 border-primary/30 text-primary"
                    : "border-border text-muted-foreground hover:text-foreground hover:border-border/80"
                )}
              >
                {tf}
              </button>
            ))}
          </div>
        </div>

        <button
          onClick={generate}
          disabled={loading}
          className={cn(
            "w-full py-2.5 rounded-md text-sm font-semibold transition-all",
            "bg-primary text-primary-foreground hover:bg-primary/90",
            "disabled:opacity-50 disabled:cursor-not-allowed",
            "flex items-center justify-center gap-2"
          )}
        >
          {loading ? (
            <RefreshCw className="w-4 h-4 animate-spin" />
          ) : (
            <Zap className="w-4 h-4" />
          )}
          {loading ? "Analyzing..." : "Generate Signals"}
        </button>

        <div className="text-xs text-muted-foreground text-center">
          Runs all 5 strategies + ML scoring
        </div>
      </div>
    </div>
  );
}
