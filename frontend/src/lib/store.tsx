"use client";

import { createContext, useContext, useState, useCallback, ReactNode } from "react";
import type { IngestionResponse, PredictionResponse, AlertResponse, SummaryResponse } from "./types";
import * as api from "./api";

interface AppState {
  // Data
  ingestionData: IngestionResponse | null;
  predictions: PredictionResponse | null;
  alerts: AlertResponse | null;
  summary: SummaryResponse | null;

  // Loading states
  uploading: boolean;
  loadingPredictions: boolean;
  loadingAlerts: boolean;
  loadingSummary: boolean;

  // Error
  error: string | null;

  // Whether user has data loaded (from upload or DB)
  hasData: boolean;

  // Actions
  uploadFile: (file: File) => Promise<void>;
  generateSample: (months?: number, style?: string, crisis?: boolean) => Promise<void>;
  loadPredictions: () => Promise<void>;
  loadAlerts: () => Promise<void>;
  loadSummary: () => Promise<void>;
  loadAll: () => Promise<void>;
  clearError: () => void;
}

const AppContext = createContext<AppState | null>(null);

export function AppProvider({ children }: { children: ReactNode }) {
  const [ingestionData, setIngestionData] = useState<IngestionResponse | null>(null);
  const [predictions, setPredictions] = useState<PredictionResponse | null>(null);
  const [alerts, setAlerts] = useState<AlertResponse | null>(null);
  const [summary, setSummary] = useState<SummaryResponse | null>(null);
  const [uploading, setUploading] = useState(false);
  const [loadingPredictions, setLoadingPredictions] = useState(false);
  const [loadingAlerts, setLoadingAlerts] = useState(false);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hasData, setHasData] = useState(false);

  const clearError = useCallback(() => setError(null), []);

  const uploadFile = useCallback(async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      const result = await api.uploadTransactions(file);
      setIngestionData(result);
      setHasData(true);
      // Auto-load predictions after upload
      await loadAllInternal();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }, []);

  const generateSampleData = useCallback(async (months = 12, style = "moderate", crisis = true) => {
    setUploading(true);
    setError(null);
    try {
      const result = await api.generateSample(months, style, crisis);
      setIngestionData(result);
      setHasData(true);
      // Auto-load predictions after generating
      await loadAllInternal();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Generation failed");
    } finally {
      setUploading(false);
    }
  }, []);

  const loadPredictions = useCallback(async () => {
    setLoadingPredictions(true);
    try {
      const result = await api.getPredictions();
      setPredictions(result);
      setHasData(true);
    } catch {
      // No data yet — that's ok
    } finally {
      setLoadingPredictions(false);
    }
  }, []);

  const loadAlerts = useCallback(async () => {
    setLoadingAlerts(true);
    try {
      const result = await api.getAlerts();
      setAlerts(result);
    } catch {
      // No data yet
    } finally {
      setLoadingAlerts(false);
    }
  }, []);

  const loadSummary = useCallback(async () => {
    setLoadingSummary(true);
    try {
      const result = await api.getSummary();
      setSummary(result);
      if (result.has_data) setHasData(true);
    } catch {
      // No data yet
    } finally {
      setLoadingSummary(false);
    }
  }, []);

  async function loadAllInternal() {
    await Promise.all([
      loadPredictions(),
      loadAlerts(),
      loadSummary(),
    ]);
  }

  const loadAll = useCallback(async () => {
    await loadAllInternal();
  }, []);

  return (
    <AppContext.Provider
      value={{
        ingestionData,
        predictions,
        alerts,
        summary,
        uploading,
        loadingPredictions,
        loadingAlerts,
        loadingSummary,
        error,
        hasData,
        uploadFile,
        generateSample: generateSampleData,
        loadPredictions,
        loadAlerts,
        loadSummary,
        loadAll,
        clearError,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppState {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error("useApp must be used within AppProvider");
  }
  return context;
}
