// API client for FastAPI backend

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:5001";

import type {
  IngestionResponse,
  PredictionResponse,
  AlertResponse,
  SummaryResponse,
} from "./types";

async function fetchAPI<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `API Error: ${res.status}`);
  }

  return res.json();
}

// --- Transactions ---

export async function uploadTransactions(file: File): Promise<IngestionResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/api/transactions/upload`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || "Upload failed");
  }

  return res.json();
}

export async function generateSample(
  months = 12,
  style = "moderate",
  crisis = true,
  seed = 42
): Promise<IngestionResponse> {
  return fetchAPI<IngestionResponse>(
    `/api/transactions/generate-sample?months=${months}&spending_style=${style}&inject_crisis=${crisis}&seed=${seed}`,
    { method: "POST" }
  );
}

export async function getStoredTransactions(): Promise<{ count: number; transactions: unknown[] }> {
  return fetchAPI("/api/transactions/stored");
}

// --- Predictions ---

export async function getPredictions(horizons = "30,60,90"): Promise<PredictionResponse> {
  return fetchAPI<PredictionResponse>(`/api/predictions?horizon=${horizons}`);
}

export async function getAlerts(): Promise<AlertResponse> {
  return fetchAPI<AlertResponse>("/api/predictions/alerts");
}

export async function getSummary(): Promise<SummaryResponse> {
  return fetchAPI<SummaryResponse>("/api/predictions/summary");
}

// --- Health ---

export async function getHealth(): Promise<{ status: string }> {
  return fetchAPI("/health");
}
