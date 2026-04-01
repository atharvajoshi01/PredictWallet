"use client";

import { useEffect, useRef, useMemo } from "react";
import { motion } from "motion/react";
import {
  PieChart as PieChartIcon,
  AlertTriangle,
  Lightbulb,
  TrendingUp,
  TrendingDown,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useApp } from "@/lib/store";
import { formatCurrency, cn } from "@/lib/utils";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";
import Link from "next/link";

interface MonthlyData {
  month: string;
  income: number;
  expenses: number;
}

interface CategoryData {
  category: string;
  amount: number;
}

export default function InsightsPage() {
  const {
    predictions,
    loadingPredictions: loading,
    error,
    loadAll,
  } = useApp();

  const loadedRef = useRef(false);

  useEffect(() => {
    if (!loadedRef.current && predictions === null) {
      loadedRef.current = true;
      loadAll();
    }
  }, [predictions, loadAll]);

  // Compute monthly income vs expenses from forecast data
  const monthlyData = useMemo<MonthlyData[]>(() => {
    if (!predictions) return [];
    const forecast =
      predictions.forecasts.find((f) => f.horizon_days === 90) ??
      predictions.forecasts[predictions.forecasts.length - 1];
    if (!forecast?.daily_forecast) return [];

    const monthMap = new Map<string, { income: number; expenses: number }>();

    forecast.daily_forecast.forEach((point, i) => {
      const date = new Date(point.date);
      const key = date.toLocaleDateString("en-US", {
        month: "short",
        year: "2-digit",
      });

      if (!monthMap.has(key)) {
        monthMap.set(key, { income: 0, expenses: 0 });
      }
      const entry = monthMap.get(key)!;

      // Derive income/expense from day-to-day balance changes
      if (i > 0) {
        const diff =
          point.projected_balance -
          forecast.daily_forecast[i - 1].projected_balance;
        if (diff > 0) {
          entry.income += diff;
        } else {
          entry.expenses += Math.abs(diff);
        }
      }
    });

    return Array.from(monthMap.entries()).map(([month, data]) => ({
      month,
      income: Math.round(data.income),
      expenses: Math.round(data.expenses),
    }));
  }, [predictions]);

  // Compute top spending categories from anomalies
  const categoryData = useMemo<CategoryData[]>(() => {
    if (!predictions) return [];
    const catMap = new Map<string, number>();

    predictions.anomalies.forEach((a) => {
      const amount = Math.abs(a.amount);
      catMap.set(a.category, (catMap.get(a.category) ?? 0) + amount);
    });

    return Array.from(catMap.entries())
      .map(([category, amount]) => ({ category, amount: Math.round(amount) }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 8);
  }, [predictions]);

  // Compute key insights
  const insights = useMemo<string[]>(() => {
    if (!predictions) return [];
    const items: string[] = [];

    const { risk_score, anomalies, forecasts } = predictions;

    // Risk insight
    if (risk_score.level === "healthy") {
      items.push(
        `Your financial risk score is ${risk_score.score}/100 -- in the healthy range. Keep it up!`
      );
    } else if (risk_score.level === "caution") {
      items.push(
        `Your risk score of ${risk_score.score}/100 suggests caution. Consider reviewing your spending habits.`
      );
    } else {
      items.push(
        `Your risk score of ${risk_score.score}/100 indicates a crisis-level situation. Immediate action is recommended.`
      );
    }

    // Anomaly insight
    const flaggedCount = anomalies.filter((a) => a.is_anomaly).length;
    if (flaggedCount > 0) {
      items.push(
        `${flaggedCount} anomalous transaction${flaggedCount > 1 ? "s" : ""} detected that deviate significantly from your usual patterns.`
      );
    }

    // Forecast insight
    const forecast30 = forecasts.find((f) => f.horizon_days === 30);
    if (forecast30) {
      items.push(
        `30-day projected balance: ${formatCurrency(forecast30.projected_balance)} with ${(forecast30.confidence * 100).toFixed(0)}% confidence.`
      );
    }

    const forecast90 =
      forecasts.find((f) => f.horizon_days === 90) ??
      forecasts[forecasts.length - 1];
    if (forecast90) {
      items.push(
        `90-day projected balance: ${formatCurrency(forecast90.projected_balance)}.`
      );
    }

    // Category concentration
    if (categoryData.length > 0) {
      items.push(
        `Your top spending category is "${categoryData[0].category}" at ${formatCurrency(categoryData[0].amount)}.`
      );
    }

    // Risk factors
    if (risk_score.factors.length > 0) {
      items.push(
        `Key risk factor: ${risk_score.factors[0]}`
      );
    }

    return items;
  }, [predictions, categoryData]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-40 animate-pulse rounded bg-zinc-800" />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="h-80 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
          <div className="h-80 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
        </div>
        <div className="h-48 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <AlertTriangle className="mb-4 h-12 w-12 text-amber-400" />
        <p className="text-lg font-medium text-zinc-300">
          Unable to load insights
        </p>
        <p className="mt-1 text-sm text-zinc-500">{error}</p>
        <p className="mt-3 text-xs text-zinc-600">
          Make sure you have uploaded transaction data first.
        </p>
      </div>
    );
  }

  if (!predictions) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <AlertTriangle className="mb-4 h-12 w-12 text-zinc-600" />
        <p className="text-lg font-medium text-zinc-300">
          No data available
        </p>
        <p className="mt-1 text-sm text-zinc-500">
          Upload transaction data first to see financial insights.
        </p>
        <Link
          href="/"
          className="mt-4 text-sm font-medium text-emerald-400 hover:text-emerald-300"
        >
          Go to Upload page
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
      >
        <h1 className="text-3xl font-bold tracking-tight text-zinc-50">
          Financial Insights
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Spending patterns, category breakdowns, and AI-derived observations.
        </p>
      </motion.div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Monthly Income vs Expenses */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
        >
          <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl h-full">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-zinc-100 text-base">
                <TrendingUp className="h-5 w-5 text-emerald-400" />
                Monthly Income vs Expenses
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-72">
                {monthlyData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthlyData} barGap={4}>
                      <CartesianGrid
                        strokeDasharray="3 3"
                        stroke="#27272a"
                        vertical={false}
                      />
                      <XAxis
                        dataKey="month"
                        stroke="#52525b"
                        tick={{ fill: "#71717a", fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <YAxis
                        stroke="#52525b"
                        tick={{ fill: "#71717a", fontSize: 11 }}
                        tickFormatter={(v: number) =>
                          `$${(v / 1000).toFixed(0)}k`
                        }
                        tickLine={false}
                        axisLine={false}
                        width={55}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#18181b",
                          border: "1px solid #3f3f46",
                          borderRadius: "0.75rem",
                          color: "#fafafa",
                          fontSize: "0.8125rem",
                        }}
                        formatter={(value: unknown, name: unknown) => [
                          formatCurrency(Number(value || 0)),
                          String(name) === "income" ? "Income" : "Expenses",
                        ]}
                      />
                      <Bar
                        dataKey="income"
                        fill="#10b981"
                        radius={[4, 4, 0, 0]}
                        maxBarSize={32}
                      />
                      <Bar
                        dataKey="expenses"
                        fill="#ef4444"
                        radius={[4, 4, 0, 0]}
                        maxBarSize={32}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-zinc-600">
                    No monthly data available
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </motion.div>

        {/* Top Spending Categories */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
        >
          <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl h-full">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-zinc-100 text-base">
                <PieChartIcon className="h-5 w-5 text-teal-400" />
                Top Spending Categories
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-72">
                {categoryData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={categoryData}
                      layout="vertical"
                      margin={{ left: 10 }}
                    >
                      <CartesianGrid
                        strokeDasharray="3 3"
                        stroke="#27272a"
                        horizontal={false}
                      />
                      <XAxis
                        type="number"
                        stroke="#52525b"
                        tick={{ fill: "#71717a", fontSize: 11 }}
                        tickFormatter={(v: number) =>
                          `$${(v / 1000).toFixed(0)}k`
                        }
                        tickLine={false}
                        axisLine={false}
                      />
                      <YAxis
                        type="category"
                        dataKey="category"
                        stroke="#52525b"
                        tick={{ fill: "#a1a1aa", fontSize: 11 }}
                        tickLine={false}
                        axisLine={false}
                        width={100}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#18181b",
                          border: "1px solid #3f3f46",
                          borderRadius: "0.75rem",
                          color: "#fafafa",
                          fontSize: "0.8125rem",
                        }}
                        formatter={(value: unknown) => [
                          formatCurrency(Number(value || 0)),
                          "Spending",
                        ]}
                      />
                      <Bar
                        dataKey="amount"
                        fill="#14b8a6"
                        radius={[0, 4, 4, 0]}
                        maxBarSize={24}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-zinc-600">
                    No category data available
                  </div>
                )}
              </div>
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Key Insights */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3 }}
      >
        <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-zinc-100 text-base">
              <Lightbulb className="h-5 w-5 text-amber-400" />
              Key Insights
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-3">
              {insights.map((insight, i) => (
                <li key={i} className="flex items-start gap-3">
                  <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                  <span className="text-sm leading-relaxed text-zinc-400">
                    {insight}
                  </span>
                </li>
              ))}
              {insights.length === 0 && (
                <li className="text-sm text-zinc-600">
                  No insights available. Upload data to get started.
                </li>
              )}
            </ul>
          </CardContent>
        </Card>
      </motion.div>
    </div>
  );
}
