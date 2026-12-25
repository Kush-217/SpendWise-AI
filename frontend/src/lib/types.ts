export interface User {
  id: string;
  email: string;
  full_name: string;
  currency: 'INR' | 'USD' | 'EUR' | 'GBP';
  monthly_income_target: number | null;
  theme_preference: 'light' | 'dark';
  ai_insights_enabled: boolean;
  budget_alert_threshold: number;
  email_notifications: boolean;
  timezone: string;
  phone: string | null;
  occupation: string | null;
  bio: string | null;
  is_demo_data_loaded: boolean;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface Category {
  id: string;
  name: string;
  color: string;
  icon: string;
  description: string | null;
  is_system: boolean;
}

export interface CategoryRule {
  id: string;
  pattern: string;
  category: string;
  priority: number;
  match_count: number;
  source: string;
  created_at: string;
}

export interface Transaction {
  id: string;
  txn_date: string;
  raw_description: string;
  clean_description: string;
  merchant: string;
  amount: number;
  txn_type: 'debit' | 'credit';
  balance_after: number | null;
  reference_no: string | null;
  category: string;
  category_source: string;
  category_confidence: number;
  is_recurring: boolean;
  is_anomaly: boolean;
  anomaly_score: number | null;
  anomaly_reason: string | null;
  anomaly_dismissed: boolean;
  is_demo: boolean;
  notes: string | null;
  import_id: string | null;
  created_at: string;
}

export interface TransactionListResponse {
  items: Transaction[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  total_debits: number;
  total_credits: number;
}

export interface ColumnMapping {
  date?: string | null;
  description?: string | null;
  debit?: string | null;
  credit?: string | null;
  amount?: string | null;
  type?: string | null;
  balance?: string | null;
  reference?: string | null;
}

export interface ImportPreviewRow {
  row_number: number;
  txn_date: string | null;
  raw_description: string;
  clean_description: string;
  merchant: string;
  amount: number | null;
  txn_type: string | null;
  balance_after: number | null;
  reference_no: string | null;
  category: string;
  category_confidence: number;
  status: 'valid' | 'duplicate' | 'error';
  error: string | null;
}

export interface ImportPreviewResponse {
  import_id: string;
  filename: string;
  bank_label: string | null;
  headers: string[];
  detected_mapping: ColumnMapping;
  total_rows: number;
  valid_count: number;
  duplicate_count: number;
  error_count: number;
  preview_rows: ImportPreviewRow[];
  errors: Array<{ row_number: number; error: string; raw?: string }>;
  file_already_imported: boolean;
}

export interface ImportHistoryItem {
  id: string;
  filename: string;
  bank_label: string | null;
  status: string;
  total_rows: number;
  imported_count: number;
  duplicate_count: number;
  error_count: number;
  created_at: string;
  completed_at: string | null;
}

export interface Subscription {
  id: string;
  name: string;
  merchant: string;
  amount: number;
  frequency: 'weekly' | 'monthly' | 'quarterly' | 'yearly';
  last_payment_date: string | null;
  next_payment_date: string | null;
  annual_cost: number;
  category: string;
  origin: 'detected' | 'manual';
  is_confirmed: boolean;
  status: 'active' | 'paused' | 'cancelled';
  confidence: number;
  occurrence_count: number;
  notes: string | null;
  is_demo: boolean;
  created_at: string;
}

export interface BudgetStatus {
  id: string;
  month: string;
  category: string;
  limit_amount: number;
  spent_amount: number;
  remaining_amount: number;
  utilization_pct: number;
  projected_spend: number;
  projected_exceed: boolean;
  alert_level: 'ok' | 'warning' | 'exceeded';
  alert_threshold: number;
  notes: string | null;
}

export interface SavingsGoal {
  id: string;
  title: string;
  target_amount: number;
  current_amount: number;
  monthly_target: number | null;
  target_date: string | null;
  category: string;
  status: 'active' | 'completed' | 'paused';
  notes: string | null;
  is_demo: boolean;
  progress_pct: number;
  remaining_amount: number;
  created_at: string;
}

export interface DashboardResponse {
  period: {
    start_date: string;
    end_date: string;
    month: string;
    prev_start_date: string;
    prev_end_date: string;
    available_months: string[];
  };
  summary: {
    total_balance: number;
    latest_statement_balance: number | null;
    monthly_income: number;
    monthly_expenses: number;
    monthly_savings: number;
    savings_percentage: number;
    daily_average_spend: number;
    transaction_count: number;
    total_transaction_count: number;
    subscription_monthly_cost: number;
    subscription_annual_cost: number;
    active_subscription_count: number;
    budget_total_limit: number | null;
    budget_utilization_pct: number | null;
    anomaly_count: number;
    savings_goals_saved: number;
    savings_goals_target: number;
    has_demo_data: boolean;
  };
  comparison: {
    previous_income: number;
    previous_expenses: number;
    previous_savings: number;
    income_change_pct: number | null;
    expense_change_pct: number | null;
    savings_change_pct: number | null;
  };
  spending_trend: Array<{ month: string; income: number; expenses: number; savings: number }>;
  daily_trend: Array<{ date: string; income: number; expenses: number }>;
  expense_breakdown: Array<{ category: string; amount: number; count: number; percentage: number; color: string }>;
  top_categories: Array<{ category: string; amount: number; count: number; percentage: number; color: string }>;
  top_merchants: Array<{ merchant: string; amount: number; count: number }>;
  budget_statuses: BudgetStatus[];
  recent_transactions: Array<{
    id: string;
    txn_date: string;
    merchant: string;
    clean_description: string;
    category: string;
    amount: number;
    txn_type: 'debit' | 'credit';
    is_recurring: boolean;
    is_anomaly: boolean;
    is_demo: boolean;
  }>;
}

export interface PredictionResponse {
  target_month: string;
  predicted_spend: number;
  lower_bound: number;
  upper_bound: number;
  confidence_label: string;
  confidence_score: number;
  method: string;
  months_analyzed: number;
  history: Array<{ month: string; actual_spend: number }>;
  category_forecasts?: Array<{ category: string; estimated_spend: number }>;
  disclaimer: string;
}

export interface InsightItem {
  type: string;
  severity: 'info' | 'positive' | 'warning' | 'danger';
  title: string;
  description: string;
  value: number;
}

export interface AssistantMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  provider: string;
  model_used: string | null;
  created_at: string;
}
