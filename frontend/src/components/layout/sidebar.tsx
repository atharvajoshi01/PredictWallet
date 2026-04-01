"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  TrendingUp,
  Bell,
  BarChart3,
  Bot,
  Upload,
  Shield,
} from "lucide-react";

const navItems = [
  { href: "/", label: "Upload", icon: Upload },
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/predictions", label: "Predictions", icon: TrendingUp },
  { href: "/insights", label: "Insights", icon: BarChart3 },
  { href: "/advisor", label: "AI Advisor", icon: Bot },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="fixed left-0 top-0 z-40 flex h-screen w-64 flex-col border-r border-zinc-800/50 bg-zinc-950/80 backdrop-blur-xl">
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 border-b border-zinc-800/50 px-6">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 border border-emerald-500/20">
          <Shield className="h-4 w-4 text-emerald-400" />
        </div>
        <div>
          <h1 className="text-sm font-semibold tracking-tight">PredictWallet</h1>
          <p className="text-[10px] text-zinc-500 font-mono">v0.1 — 100% Private</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 p-3">
        {navItems.map((item) => {
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-200",
                isActive
                  ? "bg-emerald-500/10 text-emerald-400 shadow-[0_0_20px_rgba(0,229,160,0.05)]"
                  : "text-zinc-400 hover:bg-zinc-800/50 hover:text-zinc-200"
              )}
            >
              <item.icon className={cn("h-4 w-4", isActive && "drop-shadow-[0_0_6px_rgba(0,229,160,0.5)]")} />
              {item.label}
              {isActive && (
                <div className="ml-auto h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_6px_rgba(0,229,160,0.8)]" />
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer */}
      <div className="border-t border-zinc-800/50 p-4">
        <p className="text-[10px] text-zinc-600 text-center font-mono">
          Your data never leaves your device
        </p>
      </div>
    </aside>
  );
}
