"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, TrendingUp, BarChart2, FlaskConical,
  Settings, BookOpen, Zap, Activity
} from "lucide-react";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/", icon: LayoutDashboard, label: "Dashboard" },
  { href: "/signals", icon: Zap, label: "Signals" },
  { href: "/analytics", icon: BarChart2, label: "Analytics" },
  { href: "/backtests", icon: FlaskConical, label: "Backtests" },
  { href: "/strategies", icon: TrendingUp, label: "Strategies" },
  { href: "/journal", icon: BookOpen, label: "Trade Journal" },
  { href: "/monitor", icon: Activity, label: "Live Monitor" },
  { href: "/settings", icon: Settings, label: "Settings" },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden lg:flex flex-col w-64 bg-card border-r border-border">
      {/* Logo */}
      <div className="h-16 flex items-center px-6 border-b border-border">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
            <span className="text-primary-foreground font-bold text-sm">Au</span>
          </div>
          <div>
            <div className="text-sm font-bold text-foreground">XAUUSD</div>
            <div className="text-xs text-muted-foreground">Signal Platform</div>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {navItems.map(({ href, icon: Icon, label }) => {
          const active = pathname === href;
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors",
                active
                  ? "bg-primary/10 text-primary border border-primary/20"
                  : "text-muted-foreground hover:text-foreground hover:bg-accent"
              )}
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              {label}
            </Link>
          );
        })}
      </nav>

      {/* Disclaimer */}
      <div className="p-3 border-t border-border">
        <div className="text-xs text-muted-foreground bg-accent rounded-md p-2 text-center">
          Research & Paper Trading Only.
          <br />
          Past performance ≠ future results.
        </div>
      </div>
    </aside>
  );
}
