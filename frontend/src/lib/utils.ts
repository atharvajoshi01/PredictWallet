import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatCurrency(amount: number): string {
  const abs = Math.abs(amount);
  const formatted = new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(abs);
  return amount < 0 ? `-${formatted}` : formatted;
}

export function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function getRiskColor(level: string): string {
  switch (level) {
    case "healthy": return "text-emerald-400";
    case "caution": return "text-amber-400";
    case "crisis": return "text-red-400";
    default: return "text-zinc-400";
  }
}

export function getRiskBgColor(level: string): string {
  switch (level) {
    case "healthy": return "bg-emerald-400/10 border-emerald-400/20";
    case "caution": return "bg-amber-400/10 border-amber-400/20";
    case "crisis": return "bg-red-400/10 border-red-400/20";
    default: return "bg-zinc-400/10 border-zinc-400/20";
  }
}

export function getSeverityColor(severity: string): string {
  switch (severity) {
    case "critical": return "border-l-red-500 bg-red-500/5";
    case "warning": return "border-l-amber-500 bg-amber-500/5";
    case "info": return "border-l-blue-500 bg-blue-500/5";
    default: return "border-l-zinc-500";
  }
}
