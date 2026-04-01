"use client";

import { motion } from "motion/react";
import { cn } from "@/lib/utils";
import { AnimatedNumber } from "./animated-number";
import type { LucideIcon } from "lucide-react";

interface MetricCardProps {
  title: string;
  value: number;
  prefix?: string;
  suffix?: string;
  subtitle?: string;
  icon: LucideIcon;
  trend?: "up" | "down" | "neutral";
  trendValue?: string;
  accentColor?: string;
  delay?: number;
}

export function MetricCard({
  title,
  value,
  prefix = "$",
  suffix = "",
  subtitle,
  icon: Icon,
  trend,
  trendValue,
  accentColor = "emerald",
  delay = 0,
}: MetricCardProps) {
  const colorMap: Record<string, string> = {
    emerald: "from-emerald-500/10 to-transparent border-emerald-500/10 text-emerald-400",
    red: "from-red-500/10 to-transparent border-red-500/10 text-red-400",
    amber: "from-amber-500/10 to-transparent border-amber-500/10 text-amber-400",
    blue: "from-blue-500/10 to-transparent border-blue-500/10 text-blue-400",
  };

  const colors = colorMap[accentColor] || colorMap.emerald;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay }}
      whileHover={{ scale: 1.02 }}
      className={cn(
        "relative overflow-hidden rounded-xl border bg-gradient-to-br p-5",
        "backdrop-blur-sm transition-shadow hover:shadow-lg",
        colors
      )}
    >
      <div className="flex items-start justify-between">
        <div className="space-y-2">
          <p className="text-xs font-medium uppercase tracking-wider text-zinc-500">
            {title}
          </p>
          <p className="text-2xl font-bold tracking-tight text-zinc-50">
            <AnimatedNumber value={value} prefix={prefix} suffix={suffix} />
          </p>
          {subtitle && (
            <p className="text-xs text-zinc-500">{subtitle}</p>
          )}
          {trend && trendValue && (
            <p className={cn(
              "text-xs font-medium",
              trend === "up" ? "text-emerald-400" : trend === "down" ? "text-red-400" : "text-zinc-400"
            )}>
              {trend === "up" ? "↑" : trend === "down" ? "↓" : "→"} {trendValue}
            </p>
          )}
        </div>
        <div className={cn("rounded-lg p-2.5 bg-zinc-800/50")}>
          <Icon className="h-5 w-5 text-zinc-400" />
        </div>
      </div>
    </motion.div>
  );
}
