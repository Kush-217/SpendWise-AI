import { useCallback, useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ComposedChart,
  Line,
  Area,
  Cell,
} from 'recharts';
import {
  LineChart as LineChartIcon,
  AlertTriangle,
  Sparkles,
  Check,
  RefreshCw,
  Info,
  TrendingUp,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatCard } from '../components/StatCard';
import { LoadingState } from '../components/LoadingState';
import { apiRequest } from '../lib/api';
import { DashboardResponse, InsightItem, PredictionResponse, Transaction } from '../lib/types';
import { formatCurrency, formatDate, formatPercent } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

interface InsightsResponse {
  month: string;
  insights: InsightItem[];
  metrics: {
    highest_category: { category: string; amount: number; percentage: number } | null;
    daily_average_spend: number;
    expense_change_pct: number | null;
    savings_rate: number;
    recurring_burden_pct: number;
  };
}

export function AnalyticsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [prediction, setPrediction] = useState<PredictionResponse | null>(null);
  const [insightsData, setInsightsData] = useState<InsightsResponse | null>(null);
  const [anomalies, setAnomalies] = useState<Transaction[]>([]);
  const [dash, setDash] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [pred, ins, anom, d] = await Promise.all([
        apiRequest<PredictionResponse>('/analytics/predictions'),
        apiRequest<InsightsResponse>('/analytics/insights'),
        apiRequest<{ count: number; items: Transaction[] }>('/analytics/anomalies'),
        apiRequest<DashboardResponse>('/analytics/dashboard'),
      ]);
      setPrediction(pred);
      setInsightsData(ins);
      setAnomalies(anom.items);
      setDash(d);
    } catch (err: any) {
      showToast(err.message || 'Failed to load analytics.', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleRunDetection = async () => {
    setScanning(true);
    try {
      const res = await apiRequest<{ flagged_count: number; items: Transaction[] }>('/analytics/anomalies/detect', {
        method: 'POST',
      });
      setAnomalies(res.items);
      showToast(`Anomaly scan complete: ${res.flagged_count} unusual transaction(s) flagged.`, 'success');
    } catch (err: any) {
      showToast(err.message || 'Scan failed.', 'error');
    } finally {
      setScanning(false);
    }
  };

  const handleDismiss = async (id: string) => {
    try {
      await apiRequest(`/analytics/anomalies/${id}/dismiss`, { method: 'POST' });
      setAnomalies((prev) => prev.filter((a) => a.id !== id));
      showToast('Alert dismissed.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to dismiss alert.', 'error');
    }
  };

  const forecastSeries = prediction
    ? [
        ...prediction.history.map((h) => ({
          month: h.month,
          actual: h.actual_spend,
          predicted: null as number | null,
          range: null as [number, number] | null,
        })),
        {
          month: `${prediction.target_month}*`,
          actual: null as number | null,
          predicted: prediction.predicted_spend,
          range: [prediction.lower_bound, prediction.upper_bound] as [number, number],
        },
      ]
    : [];

  return (
    <Layout
      title="Expense Analytics & ML"
      subtitle="Statistical insights, Ridge spending forecasts, and Isolation Forest anomaly detection"
      actions={
        <button onClick={handleRunDetection} disabled={scanning} className="sw-btn-secondary">
          <RefreshCw className={`w-4 h-4 ${scanning ? 'animate-spin' : ''}`} />
          <span className="hidden sm:inline">{scanning ? 'Scanning...' : 'Re-scan Anomalies'}</span>
        </button>
      }
    >
      {loading ? (
        <LoadingState label="Running analytics and ML models..." />
      ) : (
        <div className="space-y-6">
          {/* Metrics Row */}
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard
              highlight
              label="Next Month Forecast"
              value={formatCurrency(prediction?.predicted_spend || 0, currency)}
              sublabel={
                prediction
                  ? `Confidence: ${prediction.confidence_label.replace('_', ' ')} (${Math.round(prediction.confidence_score * 100)}%)`
                  : undefined
              }
              icon={LineChartIcon}
            />
            <StatCard
              label="Daily Avg Spend"
              value={formatCurrency(insightsData?.metrics.daily_average_spend || 0, currency)}
              sublabel={insightsData?.month || ''}
              icon={TrendingUp}
            />
            <StatCard
              label="Savings Rate"
              value={formatPercent(insightsData?.metrics.savings_rate || 0)}
              trendPct={insightsData?.metrics.expense_change_pct}
              invertTrendColor
              sublabel="Expense delta vs prior"
              icon={Sparkles}
            />
            <StatCard
              label="Recurring Burden"
              value={formatPercent(insightsData?.metrics.recurring_burden_pct || 0)}
              sublabel="Share of monthly spend"
              icon={AlertTriangle}
            />
          </div>

          {/* Forecast Chart */}
          <div className="sw-card p-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
              <div>
                <h2 className="font-display text-base font-semibold">Spending Forecast ({prediction?.target_month})</h2>
                <p className="text-xs text-[var(--sw-text-muted)]">
                  Method: <code className="font-mono">{prediction?.method}</code> · {prediction?.months_analyzed} month(s) analyzed
                  {prediction && prediction.predicted_spend > 0 && (
                    <> · Range: <strong>{formatCurrency(prediction.lower_bound, currency)}</strong> – <strong>{formatCurrency(prediction.upper_bound, currency)}</strong></>
                  )}
                </p>
              </div>
            </div>

            {forecastSeries.length <= 1 ? (
              <p className="text-sm text-[var(--sw-text-muted)] py-10 text-center">
                Import bank statements to unlock historical trends and spending projections.
              </p>
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={forecastSeries} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--sw-border)" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 12, fill: 'var(--sw-text-muted)' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: 'var(--sw-text-muted)' }} axisLine={false} tickLine={false} tickFormatter={(v) => formatCurrency(v, currency, true)} width={68} />
                    <Tooltip
                      contentStyle={{ backgroundColor: 'var(--sw-surface)', borderColor: 'var(--sw-border)', borderRadius: '10px', fontSize: '12px' }}
                      formatter={(val: any, name: any) =>
                        Array.isArray(val)
                          ? [`${formatCurrency(val[0], currency)} – ${formatCurrency(val[1], currency)}`, 'Uncertainty Band']
                          : [formatCurrency(Number(val), currency), name]
                      }
                    />
                    <Area dataKey="range" fill="#1d6b47" fillOpacity={0.18} stroke="none" name="Uncertainty Band" />
                    <Bar dataKey="actual" name="Actual Spend" fill="#143d2b" radius={[6, 6, 0, 0]} maxBarSize={48} />
                    <Line type="monotone" dataKey="predicted" name="Projected" stroke="#10b981" strokeWidth={3} dot={{ r: 6, fill: '#10b981' }} />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            )}

            {prediction?.disclaimer && (
              <div className="mt-4 flex items-start gap-2 text-[11px] text-[var(--sw-text-muted)] bg-[var(--sw-surface-muted)]/60 rounded-xl p-3">
                <Info className="w-4 h-4 shrink-0 mt-0.5 text-[var(--sw-accent)]" />
                <span>{prediction.disclaimer}</span>
              </div>
            )}
          </div>

          {/* Insights + Top Merchants */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="sw-card p-5 lg:col-span-6 space-y-3">
              <h2 className="font-display text-base font-semibold">Actionable Financial Insights</h2>
              {!insightsData?.insights.length ? (
                <p className="text-xs text-[var(--sw-text-muted)] py-6">No insights generated yet. Add or import transactions first.</p>
              ) : (
                insightsData.insights.map((ins, i) => (
                  <div
                    key={i}
                    className={`p-3.5 rounded-xl border text-xs ${
                      ins.severity === 'danger'
                        ? 'border-red-500/30 bg-red-500/8'
                        : ins.severity === 'warning'
                        ? 'border-amber-500/30 bg-amber-500/8'
                        : ins.severity === 'positive'
                        ? 'border-emerald-500/30 bg-emerald-500/8'
                        : 'border-[var(--sw-border)] bg-[var(--sw-surface-muted)]/55'
                    }`}
                  >
                    <div className="font-semibold text-[var(--sw-text)]">{ins.title}</div>
                    <p className="text-[var(--sw-text-secondary)] mt-1 leading-relaxed">{ins.description}</p>
                  </div>
                ))
              )}
            </div>

            <div className="sw-card p-5 lg:col-span-6">
              <h2 className="font-display text-base font-semibold mb-4">Top Spending Categories</h2>
              {!dash?.expense_breakdown.length ? (
                <p className="text-xs text-[var(--sw-text-muted)] py-6">No category expenses in the active period.</p>
              ) : (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dash.expense_breakdown.slice(0, 7)} layout="vertical" margin={{ left: 12, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--sw-border)" horizontal={false} />
                      <XAxis type="number" tick={{ fontSize: 11, fill: 'var(--sw-text-muted)' }} tickFormatter={(v) => formatCurrency(v, currency, true)} />
                      <YAxis type="category" dataKey="category" width={110} tick={{ fontSize: 11, fill: 'var(--sw-text-secondary)' }} axisLine={false} tickLine={false} />
                      <Tooltip
                        contentStyle={{ backgroundColor: 'var(--sw-surface)', borderColor: 'var(--sw-border)', borderRadius: '10px', fontSize: '12px' }}
                        formatter={(val: any) => formatCurrency(Number(val), currency)}
                      />
                      <Bar dataKey="amount" radius={[0, 6, 6, 0]} maxBarSize={24}>
                        {dash.expense_breakdown.slice(0, 7).map((entry) => (
                          <Cell key={entry.category} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          {/* Anomaly Detection Panel */}
          <div className="sw-card p-5">
            <div className="flex items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="font-display text-base font-semibold">Unusual Transaction Alerts ({anomalies.length})</h2>
                <p className="text-xs text-[var(--sw-text-muted)]">
                  Detected via per-category Modified Z-Score (MAD) and Scikit-learn Isolation Forest.
                </p>
              </div>
            </div>
            {anomalies.length === 0 ? (
              <p className="text-xs text-[var(--sw-text-muted)] py-6 text-center">
                No active unusual transaction alerts. Everything looks aligned with your normal spending patterns.
              </p>
            ) : (
              <div className="space-y-3">
                {anomalies.map((txn) => (
                  <div
                    key={txn.id}
                    className="p-4 rounded-xl border border-amber-500/30 bg-amber-500/8 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0" />
                        <span className="font-semibold text-sm">{txn.merchant}</span>
                        <span className="text-xs text-[var(--sw-text-muted)]">
                          {txn.category} · {formatDate(txn.txn_date)}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--sw-text-secondary)]">
                        {txn.anomaly_reason || 'Flagged as unusually large relative to historical spend.'}
                      </p>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className="font-display text-base font-bold tabular-nums">
                        {formatCurrency(txn.amount, currency)}
                      </span>
                      <button
                        onClick={() => handleDismiss(txn.id)}
                        className="sw-btn-secondary py-1.5 px-3 text-xs"
                      >
                        <Check className="w-3.5 h-3.5" /> Dismiss
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </Layout>
  );
}
