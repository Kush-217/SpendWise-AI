import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import {
  Wallet,
  TrendingUp,
  TrendingDown,
  PiggyBank,
  Upload,
  Repeat,
  AlertTriangle,
  Search,
  FlaskConical,
  ArrowRight,
  CalendarRange,
  Sparkles,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatCard } from '../components/StatCard';
import { LoadingState } from '../components/LoadingState';
import { EmptyState } from '../components/EmptyState';
import { apiRequest } from '../lib/api';
import { DashboardResponse } from '../lib/types';
import { formatCurrency, formatDate, formatMonthLabel, formatPercent } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export function DashboardPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [data, setData] = useState<DashboardResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [month, setMonth] = useState<string>('');
  const [customRange, setCustomRange] = useState(false);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [search, setSearch] = useState('');
  const [loadingDemo, setLoadingDemo] = useState(false);

  const fetchDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      if (customRange && startDate && endDate) {
        params.set('start_date', startDate);
        params.set('end_date', endDate);
      } else if (month) {
        params.set('month', month);
      }
      if (search.trim()) params.set('search', search.trim());
      const res = await apiRequest<DashboardResponse>(`/analytics/dashboard?${params.toString()}`);
      setData(res);
      if (!month && !customRange) {
        setMonth(res.period.month);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  }, [month, customRange, startDate, endDate, search]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchDashboard();
    }, search ? 250 : 0);
    return () => window.clearTimeout(timer);
  }, [fetchDashboard, search]);

  const handleLoadDemo = async () => {
    setLoadingDemo(true);
    try {
      await apiRequest('/auth/demo/load', { method: 'POST' });
      await refreshUser();
      setMonth('');
      setCustomRange(false);
      showToast('Demo dataset loaded! Clearly tagged as demo data.', 'success');
      fetchDashboard();
    } catch (err: any) {
      showToast(err.message || 'Failed to load demo data.', 'error');
    } finally {
      setLoadingDemo(false);
    }
  };

  const actions = (
    <Link to="/import" className="sw-btn-primary">
      <Upload className="w-4 h-4" />
      <span className="hidden sm:inline">Import CSV</span>
    </Link>
  );

  return (
    <Layout
      title="Financial Dashboard"
      subtitle="Live figures computed directly from your stored transactions"
      actions={actions}
    >
      {/* Filters Bar */}
      <div className="sw-card p-3.5 mb-6 flex flex-col md:flex-row md:items-center gap-3">
        <div className="relative flex-1 min-w-[180px]">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
          <input
            type="text"
            className="sw-input pl-9 py-2"
            placeholder="Search merchants, descriptions, categories..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setCustomRange((v) => !v)}
            className={`sw-btn-secondary py-2 text-xs ${customRange ? 'border-[var(--sw-accent)] text-[var(--sw-accent)]' : ''}`}
          >
            <CalendarRange className="w-3.5 h-3.5" />
            {customRange ? 'Monthly View' : 'Custom Range'}
          </button>

          {!customRange ? (
            <select
              className="sw-input w-auto py-2 pr-8 text-xs font-medium"
              value={month || data?.period.month || ''}
              onChange={(e) => setMonth(e.target.value)}
              aria-label="Filter by month"
            >
              {(data?.period.available_months || [month || '']).filter(Boolean).map((m) => (
                <option key={m} value={m}>
                  {formatMonthLabel(m)}
                </option>
              ))}
            </select>
          ) : (
            <div className="flex items-center gap-2">
              <input
                type="date"
                className="sw-input w-auto py-2 text-xs"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                aria-label="Start date"
              />
              <span className="text-xs text-[var(--sw-text-muted)]">to</span>
              <input
                type="date"
                className="sw-input w-auto py-2 text-xs"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                aria-label="End date"
              />
            </div>
          )}
        </div>
      </div>

      {error && (
        <div className="sw-card p-4 mb-6 border-red-500/30 bg-red-500/8 text-red-700 dark:text-red-300 text-sm">
          {error}
        </div>
      )}

      {loading && !data ? (
        <LoadingState />
      ) : data && data.summary.total_transaction_count === 0 ? (
        <EmptyState
          icon={Upload}
          title="No transactions yet — start with your bank CSV"
          description="Upload a CSV statement from HDFC, ICICI, SBI, Axis, Kotak, or any bank to see live charts, automatic categorization, subscription detection, and AI insights. Or explore with clearly labelled demo data."
          action={
            <>
              <Link to="/import" className="sw-btn-primary">
                <Upload className="w-4 h-4" /> Upload Bank CSV
              </Link>
              <Link to="/transactions" className="sw-btn-secondary">
                Add manually
              </Link>
              <button onClick={handleLoadDemo} disabled={loadingDemo} className="sw-btn-secondary">
                <FlaskConical className="w-4 h-4" />
                {loadingDemo ? 'Loading demo...' : 'Try Demo Mode'}
              </button>
            </>
          }
        />
      ) : data ? (
        <div className="space-y-6">
          {data.summary.has_demo_data && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-800 dark:text-amber-300 text-xs font-medium">
              <div className="flex items-center gap-2">
                <FlaskConical className="w-4 h-4 shrink-0" />
                <span>
                  Demo Mode data is active. All numbers below are calculated from clearly labelled sample records.
                </span>
              </div>
              <Link to="/settings" className="underline font-semibold whitespace-nowrap">
                Manage or clear demo data
              </Link>
            </div>
          )}

          {/* Top KPI Row */}
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard
              highlight
              label="Net Balance"
              value={formatCurrency(data.summary.total_balance, currency)}
              sublabel={
                data.summary.latest_statement_balance !== null
                  ? `Stmt bal: ${formatCurrency(data.summary.latest_statement_balance, currency)}`
                  : `${data.summary.total_transaction_count} stored txns`
              }
              icon={Wallet}
            />
            <StatCard
              label="Period Income"
              value={formatCurrency(data.summary.monthly_income, currency)}
              trendPct={data.comparison.income_change_pct}
              sublabel={`Prev: ${formatCurrency(data.comparison.previous_income, currency)}`}
              icon={TrendingUp}
            />
            <StatCard
              label="Period Expenses"
              value={formatCurrency(data.summary.monthly_expenses, currency)}
              trendPct={data.comparison.expense_change_pct}
              invertTrendColor
              sublabel={`Avg ${formatCurrency(data.summary.daily_average_spend, currency)}/day`}
              icon={TrendingDown}
            />
            <StatCard
              label="Net Savings"
              value={formatCurrency(data.summary.monthly_savings, currency)}
              trendPct={data.comparison.savings_change_pct}
              sublabel={`Savings rate: ${formatPercent(data.summary.savings_percentage)}`}
              icon={PiggyBank}
            />
          </div>

          {/* Secondary Status Strip */}
          <div className="grid sm:grid-cols-3 gap-4">
            <Link to="/subscriptions" className="sw-card sw-card-hover p-4 flex items-center justify-between gap-3">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-[var(--sw-text-muted)]">
                  Subscriptions / mo
                </div>
                <div className="font-display text-lg font-bold tabular-nums mt-1">
                  {formatCurrency(data.summary.subscription_monthly_cost, currency)}
                </div>
                <div className="text-xs text-[var(--sw-text-muted)] mt-0.5">
                  {data.summary.active_subscription_count} active · {formatCurrency(data.summary.subscription_annual_cost, currency)}/yr
                </div>
              </div>
              <div className="w-10 h-10 rounded-xl bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] flex items-center justify-center">
                <Repeat className="w-5 h-5" />
              </div>
            </Link>

            <Link to="/budgets" className="sw-card sw-card-hover p-4">
              <div className="flex items-center justify-between mb-1">
                <span className="text-xs font-semibold uppercase tracking-wide text-[var(--sw-text-muted)]">
                  Budget Utilization
                </span>
                <span className="text-xs font-bold tabular-nums text-[var(--sw-accent)]">
                  {data.summary.budget_utilization_pct !== null ? `${data.summary.budget_utilization_pct}%` : 'Not set'}
                </span>
              </div>
              <div className="font-display text-lg font-bold tabular-nums">
                {data.summary.budget_total_limit !== null
                  ? formatCurrency(data.summary.budget_total_limit, currency)
                  : 'Set monthly limit'}
              </div>
              <div className="mt-2 h-2 rounded-full bg-[var(--sw-surface-muted)] overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    (data.summary.budget_utilization_pct || 0) > 100
                      ? 'bg-red-500'
                      : (data.summary.budget_utilization_pct || 0) >= 80
                      ? 'bg-amber-500'
                      : 'bg-[#1d6b47] dark:bg-emerald-400'
                  }`}
                  style={{ width: `${Math.min(100, data.summary.budget_utilization_pct || 0)}%` }}
                />
              </div>
            </Link>

            <Link to="/analytics" className="sw-card sw-card-hover p-4 flex items-center justify-between gap-3">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wide text-[var(--sw-text-muted)]">
                  Anomaly Alerts
                </div>
                <div className="font-display text-lg font-bold tabular-nums mt-1">
                  {data.summary.anomaly_count} flagged
                </div>
                <div className="text-xs text-[var(--sw-text-muted)] mt-0.5">
                  Statistical + Isolation Forest review
                </div>
              </div>
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center ${
                  data.summary.anomaly_count > 0
                    ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400'
                    : 'bg-[var(--sw-forest-soft)] text-[var(--sw-accent)]'
                }`}
              >
                <AlertTriangle className="w-5 h-5" />
              </div>
            </Link>
          </div>

          {/* Charts Row */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="sw-card p-5 lg:col-span-8">
              <div className="flex items-center justify-between gap-3 mb-4">
                <div>
                  <h2 className="font-display text-base font-semibold">Income vs Spending Trends</h2>
                  <p className="text-xs text-[var(--sw-text-muted)]">Historical monthly cashflow from stored records</p>
                </div>
                <Link to="/assistant" className="text-xs font-semibold text-[var(--sw-accent)] inline-flex items-center gap-1 hover:underline">
                  <Sparkles className="w-3.5 h-3.5" /> Ask AI
                </Link>
              </div>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.spending_trend} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="incFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#1d6b47" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#1d6b47" stopOpacity={0.0} />
                      </linearGradient>
                      <linearGradient id="expFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#d97706" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#d97706" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--sw-border)" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 12, fill: 'var(--sw-text-muted)' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: 'var(--sw-text-muted)' }} axisLine={false} tickLine={false} tickFormatter={(v) => formatCurrency(v, currency, true)} width={68} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--sw-surface)',
                        borderColor: 'var(--sw-border)',
                        borderRadius: '10px',
                        fontSize: '12px',
                      }}
                      formatter={(val: any) => formatCurrency(Number(val), currency)}
                    />
                    <Area type="monotone" dataKey="income" name="Income" stroke="#1d6b47" strokeWidth={2.5} fill="url(#incFill)" />
                    <Area type="monotone" dataKey="expenses" name="Expenses" stroke="#d97706" strokeWidth={2.5} fill="url(#expFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="sw-card p-5 lg:col-span-4 flex flex-col">
              <div className="mb-3">
                <h2 className="font-display text-base font-semibold">Expense Breakdown</h2>
                <p className="text-xs text-[var(--sw-text-muted)]">
                  {formatDate(data.period.start_date)} – {formatDate(data.period.end_date)}
                </p>
              </div>
              {data.expense_breakdown.length === 0 ? (
                <div className="flex-1 flex items-center justify-center text-xs text-[var(--sw-text-muted)] py-12">
                  No expenses in selected period.
                </div>
              ) : (
                <>
                  <div className="h-48">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={data.expense_breakdown.slice(0, 7)}
                          dataKey="amount"
                          nameKey="category"
                          cx="50%"
                          cy="50%"
                          innerRadius={48}
                          outerRadius={76}
                          paddingAngle={2}
                        >
                          {data.expense_breakdown.slice(0, 7).map((entry) => (
                            <Cell key={entry.category} fill={entry.color} />
                          ))}
                        </Pie>
                        <Tooltip
                          contentStyle={{
                            backgroundColor: 'var(--sw-surface)',
                            borderColor: 'var(--sw-border)',
                            borderRadius: '10px',
                            fontSize: '12px',
                          }}
                          formatter={(val: any) => formatCurrency(Number(val), currency)}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="space-y-2 mt-2 flex-1 overflow-y-auto">
                    {data.top_categories.map((cat) => (
                      <div key={cat.category} className="flex items-center justify-between text-xs gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: cat.color }} />
                          <span className="truncate font-medium">{cat.category}</span>
                        </div>
                        <div className="tabular-nums text-right shrink-0">
                          <span className="font-semibold">{formatCurrency(cat.amount, currency)}</span>
                          <span className="text-[var(--sw-text-muted)] ml-1.5">{cat.percentage}%</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>

          {/* Bottom Grid: Recent Transactions + Budget Snapshot */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="sw-card p-5 lg:col-span-8">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-display text-base font-semibold">Recent Transactions</h2>
                <Link to="/transactions" className="text-xs font-semibold text-[var(--sw-accent)] inline-flex items-center gap-1 hover:underline">
                  View all <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
              {data.recent_transactions.length === 0 ? (
                <p className="text-sm text-[var(--sw-text-muted)] py-8 text-center">No matching transactions in this range.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                        <th className="pb-2.5 pr-3 font-semibold">Date</th>
                        <th className="pb-2.5 pr-3 font-semibold">Merchant</th>
                        <th className="pb-2.5 pr-3 font-semibold">Category</th>
                        <th className="pb-2.5 font-semibold text-right">Amount</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--sw-border)]">
                      {data.recent_transactions.map((txn) => (
                        <tr key={txn.id} className="hover:bg-[var(--sw-surface-muted)]/50">
                          <td className="py-3 pr-3 text-xs text-[var(--sw-text-muted)] whitespace-nowrap">
                            {formatDate(txn.txn_date)}
                          </td>
                          <td className="py-3 pr-3">
                            <div className="font-medium flex items-center gap-1.5 flex-wrap">
                              <span>{txn.merchant}</span>
                              {txn.is_recurring && (
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] font-semibold">
                                  Recurring
                                </span>
                              )}
                              {txn.is_anomaly && (
                                <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 font-semibold">
                                  Flagged
                                </span>
                              )}
                            </div>
                          </td>
                          <td className="py-3 pr-3 text-xs text-[var(--sw-text-secondary)]">{txn.category}</td>
                          <td
                            className={`py-3 text-right font-semibold tabular-nums whitespace-nowrap ${
                              txn.txn_type === 'credit'
                                ? 'text-emerald-700 dark:text-emerald-400'
                                : 'text-[var(--sw-text)]'
                            }`}
                          >
                            {txn.txn_type === 'credit' ? '+' : '−'}
                            {formatCurrency(txn.amount, currency)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="sw-card p-5 lg:col-span-4 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-base font-semibold">Budget Watchlist</h2>
                <Link to="/budgets" className="text-xs font-semibold text-[var(--sw-accent)] hover:underline">
                  Manage
                </Link>
              </div>
              {data.budget_statuses.length === 0 ? (
                <div className="text-center py-8 space-y-2">
                  <p className="text-xs text-[var(--sw-text-muted)]">No budgets configured for {formatMonthLabel(data.period.month)}.</p>
                  <Link to="/budgets" className="sw-btn-secondary text-xs py-1.5 px-3">
                    Create budgets
                  </Link>
                </div>
              ) : (
                <div className="space-y-3.5">
                  {data.budget_statuses.map((b) => (
                    <div key={b.id}>
                      <div className="flex items-center justify-between text-xs mb-1">
                        <span className="font-semibold">{b.category === 'TOTAL' ? 'Overall Monthly' : b.category}</span>
                        <span className="tabular-nums text-[var(--sw-text-muted)]">
                          {formatCurrency(b.spent_amount, currency)} / {formatCurrency(b.limit_amount, currency)}
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-[var(--sw-surface-muted)] overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            b.alert_level === 'exceeded'
                              ? 'bg-red-500'
                              : b.alert_level === 'warning'
                              ? 'bg-amber-500'
                              : 'bg-[#1d6b47] dark:bg-emerald-400'
                          }`}
                          style={{ width: `${Math.min(100, b.utilization_pct)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </Layout>
  );
}
