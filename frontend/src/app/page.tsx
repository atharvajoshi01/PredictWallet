"use client";

import { useState, useCallback, useEffect } from "react";
import { motion } from "motion/react";
import {
  Upload,
  FileSpreadsheet,
  Sparkles,
  CheckCircle2,
  TrendingUp,
  TrendingDown,
  Activity,
  Hash,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { MetricCard } from "@/components/shared/metric-card";
import { useApp } from "@/lib/store";
import { formatCurrency, formatDate, cn } from "@/lib/utils";

export default function UploadPage() {
  const {
    ingestionData: data,
    uploading: loading,
    error,
    uploadFile,
    generateSample,
    loadSummary,
    clearError,
  } = useApp();

  const [dragActive, setDragActive] = useState(false);

  // On mount, check if data already exists in the DB
  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  const handleFile = useCallback(
    async (file: File) => {
      const ext = file.name.split(".").pop()?.toLowerCase() || "";
      if (!["csv", "pdf", "png", "jpg", "jpeg"].includes(ext)) {
        // We can't set error directly on the store, so we just return
        return;
      }
      clearError();
      await uploadFile(file);
    },
    [uploadFile, clearError]
  );

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragActive(false);
      const file = e.dataTransfer.files?.[0];
      if (file) handleFile(file);
    },
    [handleFile]
  );

  const handleFileInput = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const file = e.target.files?.[0];
      if (file) handleFile(file);
    },
    [handleFile]
  );

  const handleGenerate = useCallback(async () => {
    clearError();
    await generateSample();
  }, [generateSample, clearError]);

  const totalIncome = data
    ? data.transactions
        .filter((t) => t.transaction_type === "income")
        .reduce((sum, t) => sum + t.amount, 0)
    : 0;

  const totalExpenses = data
    ? data.transactions
        .filter((t) => t.transaction_type === "expense")
        .reduce((sum, t) => sum + Math.abs(t.amount), 0)
    : 0;

  const netCashFlow = totalIncome - totalExpenses;

  return (
    <div className="space-y-8">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
      >
        <h1 className="text-3xl font-bold tracking-tight text-zinc-50">
          Upload &amp; Analyze
        </h1>
        <p className="mt-1 text-sm text-zinc-500">
          Import your transaction data or generate a sample to get started with
          AI-powered financial insights.
        </p>
      </motion.div>

      {/* Upload Section */}
      {!data && !loading && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="space-y-6"
        >
          {/* Drag and Drop Zone */}
          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            className={cn(
              "relative flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-12 transition-all duration-300",
              "bg-zinc-900/50 backdrop-blur-xl",
              dragActive
                ? "border-emerald-500 bg-emerald-500/5 shadow-lg shadow-emerald-500/10"
                : "border-zinc-700/50 hover:border-zinc-600 hover:bg-zinc-900/70"
            )}
          >
            <input
              type="file"
              accept=".csv,.pdf,.png,.jpg,.jpeg"
              onChange={handleFileInput}
              className="hidden"
            />
            <div
              className={cn(
                "mb-4 rounded-full p-4 transition-colors",
                dragActive ? "bg-emerald-500/10" : "bg-zinc-800/80"
              )}
            >
              <Upload
                className={cn(
                  "h-8 w-8 transition-colors",
                  dragActive ? "text-emerald-400" : "text-zinc-500"
                )}
              />
            </div>
            <p className="text-lg font-medium text-zinc-300">
              {dragActive
                ? "Drop your file here"
                : "Drag & drop your bank statement"}
            </p>
            <p className="mt-1 text-sm text-zinc-600">
              or click to browse from your computer
            </p>
            <div className="mt-4 flex items-center gap-2 rounded-lg bg-zinc-800/50 px-3 py-1.5 text-xs text-zinc-500">
              <FileSpreadsheet className="h-3.5 w-3.5" />
              Supports CSV, PDF bank statements, and screenshots (PNG, JPG)
            </div>
          </label>

          {/* OR Divider */}
          <div className="flex items-center gap-4">
            <div className="h-px flex-1 bg-zinc-800" />
            <span className="text-xs font-medium uppercase tracking-widest text-zinc-600">
              or
            </span>
            <div className="h-px flex-1 bg-zinc-800" />
          </div>

          {/* Generate Sample Button */}
          <div className="flex justify-center">
            <Button
              size="lg"
              onClick={handleGenerate}
              disabled={loading}
              className="gap-2 bg-emerald-600 text-white hover:bg-emerald-500 disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              Generate Sample Data
            </Button>
          </div>
        </motion.div>
      )}

      {/* Loading State */}
      {loading && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="space-y-4"
        >
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[...Array(4)].map((_, i) => (
              <div
                key={i}
                className="h-32 animate-pulse rounded-xl border border-zinc-800/50 bg-zinc-900/50"
              >
                <div className="space-y-3 p-5">
                  <div className="h-3 w-20 rounded bg-zinc-800" />
                  <div className="h-7 w-28 rounded bg-zinc-800" />
                  <div className="h-3 w-16 rounded bg-zinc-800" />
                </div>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-center py-12">
            <div className="flex flex-col items-center gap-3">
              <div className="h-8 w-8 animate-spin rounded-full border-2 border-emerald-500 border-t-transparent" />
              <p className="text-sm text-zinc-500">Processing transactions...</p>
            </div>
          </div>
        </motion.div>
      )}

      {/* Error State */}
      {error && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-400"
        >
          {error}
        </motion.div>
      )}

      {/* Success State */}
      {data && !loading && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.4 }}
          className="space-y-8"
        >
          {/* Success Message */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            className="flex items-center gap-3 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4"
          >
            <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" />
            <div>
              <p className="font-medium text-emerald-300">
                Data loaded successfully
              </p>
              <p className="text-sm text-emerald-400/70">
                {data.stats.total_transactions} transactions processed from{" "}
                {formatDate(data.stats.date_range_start)} to{" "}
                {formatDate(data.stats.date_range_end)}
              </p>
            </div>
          </motion.div>

          {/* Metric Cards */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              title="Total Income"
              value={totalIncome}
              icon={TrendingUp}
              accentColor="emerald"
              subtitle={`${data.stats.income_count} transactions`}
              delay={0}
            />
            <MetricCard
              title="Total Expenses"
              value={totalExpenses}
              icon={TrendingDown}
              accentColor="red"
              subtitle={`${data.stats.expense_count} transactions`}
              delay={0.1}
            />
            <MetricCard
              title="Net Cash Flow"
              value={netCashFlow}
              icon={Activity}
              accentColor="blue"
              subtitle={netCashFlow >= 0 ? "Positive flow" : "Negative flow"}
              delay={0.2}
            />
            <MetricCard
              title="Transactions"
              value={data.stats.total_transactions}
              prefix=""
              icon={Hash}
              accentColor="amber"
              subtitle={`${Object.keys(data.stats.categories).length} categories`}
              delay={0.3}
            />
          </div>

          {/* Transaction Table */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
          >
            <Card className="border-zinc-800/50 bg-zinc-900/50 backdrop-blur-xl">
              <CardHeader>
                <CardTitle className="text-zinc-100">
                  Transactions
                  <Badge
                    variant="outline"
                    className="ml-3 border-zinc-700 font-normal text-zinc-400"
                  >
                    {data.transactions.length} records
                  </Badge>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="max-h-[480px] overflow-auto rounded-lg">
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
                        <TableHead className="text-zinc-500">
                          Category
                        </TableHead>
                        <TableHead className="text-center text-zinc-500">
                          Confidence
                        </TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {data.transactions.slice(0, 100).map((tx) => (
                        <TableRow
                          key={tx.id}
                          className="border-zinc-800/50 hover:bg-zinc-800/30"
                        >
                          <TableCell className="text-sm text-zinc-400">
                            {formatDate(tx.date)}
                          </TableCell>
                          <TableCell className="max-w-[250px] truncate text-sm font-medium text-zinc-300">
                            {tx.description}
                          </TableCell>
                          <TableCell
                            className={cn(
                              "text-right font-mono text-sm font-medium",
                              tx.amount >= 0
                                ? "text-emerald-400"
                                : "text-red-400"
                            )}
                          >
                            {formatCurrency(tx.amount)}
                          </TableCell>
                          <TableCell>
                            <Badge
                              variant="outline"
                              className="border-zinc-700/50 bg-zinc-800/50 text-xs font-normal text-zinc-400"
                            >
                              {tx.category}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-center">
                            <span
                              className={cn(
                                "inline-block h-2.5 w-2.5 rounded-full",
                                tx.category_confidence > 0.8
                                  ? "bg-emerald-400 shadow-sm shadow-emerald-400/50"
                                  : tx.category_confidence > 0.6
                                    ? "bg-amber-400 shadow-sm shadow-amber-400/50"
                                    : "bg-red-400 shadow-sm shadow-red-400/50"
                              )}
                              title={`${(tx.category_confidence * 100).toFixed(0)}%`}
                            />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </div>
              </CardContent>
            </Card>
          </motion.div>
        </motion.div>
      )}
    </div>
  );
}
