"use client";

import { useEffect, useRef } from "react";
import { motion } from "motion/react";
import {
  Shield,
  AlertTriangle,
  TrendingUp,
  Bug,
  ChevronRight,
} from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useApp } from "@/lib/store";
import {
  formatCurrency,
  formatDate,
  cn,
  getRiskColor,
  getRiskBgColor,
  getSeverityColor,
} from "@/lib/utils";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";
import Link from "next/link";

export default function PredictionsPage() {
  const {
    predictions,
    alerts,
    hasData,
    loadingPredictions: loading,
    error,
    loadAll,
  } = useApp();

  const loadedRef = useRef(false);

  useEffect(() => {
    if (!loadedRef.current && predictions === null && !hasData) {
      loadedRef.current = true;
      loadAll();
    }
  }, [predictions, hasData, loadAll]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-48 animate-pulse rounded bg-zinc-800" />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="h-48 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
          <div className="col-span-2 h-48 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
        </div>
        <div className="h-80 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
        <div className="h-64 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <AlertTriangle className="mb-4 h-12 w-12 text-amber-400" />
        <p className="text-lg font-medium text-zinc-300">
          Unable to load predictions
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
          Upload transaction data first to generate predictions.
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

  const { risk_score, anomalies, forecasts } = predictions;
  const forecast90 = forecasts.find((f) => f.horizon_days === 90) ?? forecasts[forecasts.length - 1];
  const chartData = forecast90?.daily_forecast ?? [];

  return (
    <div className="space-y-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
      >
        <h1 className="text-3xl font-bold tracking-tight text-zinc-50">
          Predictions &amp; Alerts
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          AI-powered risk assessment, cash flow forecasts, and early warnings.
        </p>
      </motion.div>

      {/* Risk Score + Factors */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Risk Score Card */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
        >
          <Card
            className={cn(
              "border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl h-full"
            )}
          >
            <CardContent className="flex flex-col items-center justify-center py-8">
              <Shield className="mb-3 h-8 w-8 text-zinc-500" />
              <p className="text-xs font-medium uppercase tracking-wider text-zinc-500">
                Risk Score
              </p>
              <p
                className={cn(
                  "mt-2 text-6xl font-bold tabular-nums",
                  getRiskColor(risk_score.level)
                )}
              >
                {risk_score.score}
              </p>
              <Badge
                className={cn(
                  "mt-3 border text-xs font-medium capitalize",
                  getRiskBgColor(risk_score.level),
                  getRiskColor(risk_score.level)
                )}
              >
                {risk_score.level}
              </Badge>
            </CardContent>
          </Card>
        </motion.div>

        {/* Risk Factors */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.2 }}
          className="lg:col-span-2"
        >
          <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl h-full">
            <CardHeader>
              <CardTitle className="text-zinc-100 text-base">
                Risk Factors
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="space-y-3">
                {risk_score.factors.map((factor, i) => (
                  <li key={i} className="flex items-start gap-3">
                    <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-zinc-600" />
                    <span className="text-sm text-zinc-400">{factor}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </motion.div>
      </div>

      {/* Cash Flow Forecast Chart */}
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, delay: 0.3 }}
      >
        <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl">
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-zinc-100">
              <TrendingUp className="h-5 w-5 text-emerald-400" />
              Cash Flow Forecast
              <Badge
                variant="outline"
                className="ml-2 border-zinc-700 font-normal text-zinc-400"
              >
                {forecast90?.horizon_days ?? 90}-day outlook
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <defs>
                    <linearGradient
                      id="balancePositive"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#10b981"
                        stopOpacity={0.3}
                      />
                      <stop
                        offset="100%"
                        stopColor="#10b981"
                        stopOpacity={0}
                      />
                    </linearGradient>
                    <linearGradient
                      id="balanceNegative"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#ef4444"
                        stopOpacity={0.3}
                      />
                      <stop
                        offset="100%"
                        stopColor="#ef4444"
                        stopOpacity={0}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="#27272a"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="date"
                    stroke="#52525b"
                    tick={{ fill: "#71717a", fontSize: 11 }}
                    tickFormatter={(v: string) =>
                      new Date(String(v)).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                      })
                    }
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
                    width={60}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#18181b",
                      border: "1px solid #3f3f46",
                      borderRadius: "0.75rem",
                      color: "#fafafa",
                      fontSize: "0.8125rem",
                    }}
                    labelFormatter={(v: unknown) =>
                      new Date(String(v)).toLocaleDateString("en-US", {
                        month: "long",
                        day: "numeric",
                        year: "numeric",
                      })
                    }
                    formatter={(value: unknown) => [
                      formatCurrency(Number(value || 0)),
                      "Projected Balance",
                    ]}
                  />
                  <ReferenceLine y={0} stroke="#52525b" strokeDasharray="4 4" />
                  <Area
                    type="monotone"
                    dataKey="projected_balance"
                    stroke="#10b981"
                    strokeWidth={2}
                    fill="url(#balancePositive)"
                    dot={false}
                    activeDot={{
                      r: 4,
                      fill: "#10b981",
                      stroke: "#18181b",
                      strokeWidth: 2,
                    }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      </motion.div>

      {/* Alerts Section */}
      {alerts && alerts.alerts.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.4 }}
          className="space-y-4"
        >
          <h2 className="text-xl font-semibold text-zinc-100">
            Active Alerts
            <Badge
              variant="outline"
              className="ml-3 border-zinc-700 font-normal text-zinc-400"
            >
              {alerts.alerts.length}
            </Badge>
          </h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {alerts.alerts.map((alert, i) => (
              <Card
                key={i}
                className={cn(
                  "border-l-4 border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl",
                  getSeverityColor(alert.severity)
                )}
              >
                <CardContent className="pt-5">
                  <div className="mb-2 flex items-center gap-2">
                    <AlertTriangle
                      className={cn(
                        "h-4 w-4",
                        alert.severity === "critical"
                          ? "text-red-400"
                          : alert.severity === "warning"
                            ? "text-amber-400"
                            : "text-blue-400"
                      )}
                    />
                    <Badge
                      variant="outline"
                      className={cn(
                        "text-xs capitalize",
                        alert.severity === "critical"
                          ? "border-red-500/30 text-red-400"
                          : alert.severity === "warning"
                            ? "border-amber-500/30 text-amber-400"
                            : "border-blue-500/30 text-blue-400"
                      )}
                    >
                      {alert.severity}
                    </Badge>
                  </div>
                  <p className="font-medium text-zinc-200">{alert.message}</p>
                  <p className="mt-1 text-sm text-zinc-500">{alert.details}</p>
                  {alert.recommended_actions.length > 0 && (
                    <div className="mt-3">
                      <p className="mb-1.5 text-xs font-medium uppercase tracking-wider text-zinc-600">
                        Recommended Actions
                      </p>
                      <ul className="space-y-1">
                        {alert.recommended_actions.map((action, j) => (
                          <li
                            key={j}
                            className="flex items-start gap-2 text-sm text-zinc-400"
                          >
                            <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-zinc-600" />
                            {action}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </motion.div>
      )}

      {/* Anomalies Section */}
      {anomalies.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.5 }}
        >
          <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-zinc-100">
                <Bug className="h-5 w-5 text-amber-400" />
                Detected Anomalies
                <Badge
                  variant="outline"
                  className="ml-2 border-zinc-700 font-normal text-zinc-400"
                >
                  {anomalies.filter((a) => a.is_anomaly).length} flagged
                </Badge>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="max-h-[400px] overflow-auto rounded-lg">
                <Table>
                  <TableHeader>
                    <TableRow className="border-zinc-800 hover:bg-transparent">
                      <TableHead className="text-zinc-500">Date</TableHead>
                      <TableHead className="text-zinc-500">
                        Description
                      </TableHead>
                      <TableHead className="text-right text-zinc-500">
                        Amount
                      </TableHead>
                      <TableHead className="text-zinc-500">Category</TableHead>
                      <TableHead className="text-zinc-500">
                        Anomaly Score
                      </TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {anomalies
                      .filter((a) => a.is_anomaly)
                      .sort((a, b) => b.anomaly_score - a.anomaly_score)
                      .map((anomaly) => (
                        <TableRow
                          key={anomaly.transaction_id}
                          className="border-zinc-800/50 hover:bg-zinc-800/30"
                        >
                          <TableCell className="text-sm text-zinc-400">
                            {formatDate(anomaly.date)}
                          </TableCell>
                          <TableCell className="max-w-[200px] truncate text-sm font-medium text-zinc-300">
                            {anomaly.description}
                          </TableCell>
                          <TableCell
                            className={cn(
                              "text-right font-mono text-sm font-medium",
                              anomaly.amount >= 0
                                ? "text-emerald-400"
                                : "text-red-400"
                            )}
                          >
                            {formatCurrency(anomaly.amount)}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className="border-zinc-700/50 bg-zinc-800/50 text-xs font-normal text-zinc-400"
                            >
                              {anomaly.category}
                            </Badge>
                          </TableCell>
                          <TableCell className="w-40">
                            <div className="flex items-center gap-2">
                              <Progress
                                value={anomaly.anomaly_score * 100}
                                className="h-2 bg-zinc-800"
                              />
                              <span className="text-xs tabular-nums text-zinc-500">
                                {(anomaly.anomaly_score * 100).toFixed(0)}%
                              </span>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        </motion.div>
      )}
    </div>
  );
}
