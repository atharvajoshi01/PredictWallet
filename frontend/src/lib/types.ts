// TypeScript types mirroring FastAPI Pydantic schemas

export type TransactionType = "income" | "expense" | "transfer";
export type RiskLevel = "healthy" | "caution" | "crisis";
export type AlertSeverity = "critical" | "warning" | "info";
export type AlertType = "shortfall" | "spending_spike" | "income_gap" | "bill_collision" | "savings_erosion";

export interface Transaction {
  id: number;
  date: string;
  amount: number;
  description: string;
  transaction_type: TransactionType;
  category: string;
  category_confidence: number;
  is_recurring: boolean;
}

export interface IngestionStats {
  total_transactions: number;
  date_range_start: string;
  date_range_end: string;
  income_count: number;
  expense_count: number;
  categories: Record<string, number>;
  low_confidence_count: number;
  duplicates_removed: number;
}

export interface IngestionResponse {
  success: boolean;
  stats: IngestionStats;
  transactions: Transaction[];
}

export interface ForecastPoint {
  date: string;
  projected_balance: number;
  lower_bound: number;
  upper_bound: number;
}

export interface Forecast {
  horizon_days: number;
  projected_balance: number;
  confidence: number;
  daily_forecast: ForecastPoint[];
}

export interface AnomalyRecord {
  transaction_id: number;
  date: string;
  amount: number;
  category: string;
  description: string;
  anomaly_score: number;
  is_anomaly: boolean;
}

export interface RiskScore {
  score: number;
  level: RiskLevel;
  factors: string[];
}

export interface PredictionResponse {
  forecasts: Forecast[];
  risk_score: RiskScore;
  anomalies: AnomalyRecord[];
}

export interface Alert {
  severity: AlertSeverity;
  alert_type: AlertType;
  message: string;
  details: string;
  recommended_actions: string[];
}

export interface AlertResponse {
  alerts: Alert[];
  evaluation_timestamp: string;
}

export interface SummaryResponse {
  has_data: boolean;
  transaction_count: number;
  risk_score?: number;
  risk_level?: RiskLevel;
  projection_30d?: number;
  alert_count?: number;
  top_alert?: string;
}
