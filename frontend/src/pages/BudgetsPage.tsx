import React, { useCallback, useEffect, useState } from 'react';
import { Wallet, Plus, Trash2, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { LoadingState } from '../components/LoadingState';
import { EmptyState } from '../components/EmptyState';
import { apiRequest } from '../lib/api';
import { BudgetStatus, Category } from '../lib/types';
import { currentMonthStr, formatCurrency, formatMonthLabel } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

interface BudgetsResponse {
  month: string;
  total_budget: BudgetStatus | null;
  category_budgets: BudgetStatus[];
  items: BudgetStatus[];
  alerts: BudgetStatus[];
}

export function BudgetsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [month, setMonth] = useState(currentMonthStr());
  const [data, setData] = useState<BudgetsResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [category, setCategory] = useState('TOTAL');
  const [limitAmount, setLimitAmount] = useState('');
  const [alertThreshold, setAlertThreshold] = useState(String(user?.budget_alert_threshold || 80));
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [b, cats] = await Promise.all([
        apiRequest<BudgetsResponse>(`/budgets?month=${month}`),
        apiRequest<Category[]>('/categories'),
      ]);
      setData(b);
      setCategories(cats);
    } catch (err: any) {
      showToast(err.message || 'Failed to load budgets.', 'error');
    } finally {
      setLoading(false);
    }
  }, [month, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openModal = (preset?: BudgetStatus) => {
    if (preset) {
      setCategory(preset.category);
      setLimitAmount(String(preset.limit_amount));
      setAlertThreshold(String(preset.alert_threshold));
      setNotes(preset.notes || '');
    } else {
      setCategory('TOTAL');
      setLimitAmount('');
      setAlertThreshold(String(user?.budget_alert_threshold || 80));
      setNotes('');
    }
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest('/budgets', {
        method: 'PUT',
        body: JSON.stringify({
          month,
          category,
          limit_amount: Number(limitAmount),
          alert_threshold: Number(alertThreshold),
          notes: notes.trim() || null,
        }),
      });
      showToast('Budget saved.', 'success');
      setModalOpen(false);
      loadData();
    } catch (err: any) {
      showToast(err.message || 'Could not save budget.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm('Delete this budget limit?')) return;
    try {
      await apiRequest(`/budgets/${id}`, { method: 'DELETE' });
      showToast('Budget deleted.', 'success');
      loadData();
    } catch (err: any) {
      showToast(err.message || 'Delete failed.', 'error');
    }
  };

  return (
    <Layout
      title="Budget Planner"
      subtitle={`Set overall and category spending limits for ${formatMonthLabel(month)}`}
      actions={
        <div className="flex gap-2 items-center">
          <input
            type="month"
            className="sw-input w-auto py-2 text-xs font-medium"
            value={month}
            onChange={(e) => setMonth(e.target.value)}
          />
          <button onClick={() => openModal()} className="sw-btn-primary">
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">Set Budget</span>
          </button>
        </div>
      }
    >
      {loading ? (
        <LoadingState />
      ) : data && data.items.length === 0 ? (
        <EmptyState
          icon={Wallet}
          title={`No budgets set for ${formatMonthLabel(month)}`}
          description="Set an overall monthly cap and per-category limits to track burn rate and get alerts before overspending."
          action={<button onClick={() => openModal()} className="sw-btn-primary"><Plus className="w-4 h-4" /> Create first budget</button>}
        />
      ) : data ? (
        <div className="space-y-6">
          {data.alerts.length > 0 && (
            <div className="space-y-2">
              {data.alerts.map((a) => (
                <div
                  key={a.id}
                  className={`p-3.5 rounded-xl border text-xs flex items-center gap-2.5 ${
                    a.alert_level === 'exceeded'
                      ? 'border-red-500/35 bg-red-500/8 text-red-700 dark:text-red-300'
                      : 'border-amber-500/35 bg-amber-500/8 text-amber-800 dark:text-amber-300'
                  }`}
                >
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span>
                    <strong>{a.category === 'TOTAL' ? 'Overall Monthly Budget' : a.category}</strong> is at{' '}
                    <strong>{a.utilization_pct}%</strong> ({formatCurrency(a.spent_amount, currency)} of {formatCurrency(a.limit_amount, currency)}).
                    {a.projected_exceed && ` Projected month-end spend: ${formatCurrency(a.projected_spend, currency)}.`}
                  </span>
                </div>
              ))}
            </div>
          )}

          {data.total_budget && (
            <div className="sw-card p-6 bg-[#143d2b] dark:bg-[#163a2a] text-white border-[#143d2b]">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wide text-emerald-200">Overall Monthly Budget</div>
                  <div className="font-display text-3xl font-bold tabular-nums mt-1">
                    {formatCurrency(data.total_budget.spent_amount, currency)}
                    <span className="text-base font-medium text-emerald-200 ml-2">
                      / {formatCurrency(data.total_budget.limit_amount, currency)}
                    </span>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => openModal(data.total_budget!)} className="px-3 py-1.5 rounded-lg bg-white/15 hover:bg-white/25 text-xs font-semibold cursor-pointer">
                    Edit limit
                  </button>
                </div>
              </div>
              <div className="h-3 rounded-full bg-white/15 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    data.total_budget.alert_level === 'exceeded'
                      ? 'bg-red-400'
                      : data.total_budget.alert_level === 'warning'
                      ? 'bg-amber-400'
                      : 'bg-emerald-300'
                  }`}
                  style={{ width: `${Math.min(100, data.total_budget.utilization_pct)}%` }}
                />
              </div>
              <div className="flex flex-wrap justify-between gap-2 text-xs text-emerald-100/90 mt-2.5 tabular-nums">
                <span>{data.total_budget.utilization_pct}% used</span>
                <span>
                  {data.total_budget.remaining_amount >= 0
                    ? `${formatCurrency(data.total_budget.remaining_amount, currency)} remaining`
                    : `${formatCurrency(Math.abs(data.total_budget.remaining_amount), currency)} over budget`}
                </span>
                <span>Projected: {formatCurrency(data.total_budget.projected_spend, currency)}</span>
              </div>
            </div>
          )}

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {data.category_budgets.map((b) => (
              <div key={b.id} className="sw-card p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-display text-base font-bold">{b.category}</h3>
                    {b.notes && <p className="text-xs text-[var(--sw-text-muted)] mt-0.5">{b.notes}</p>}
                  </div>
                  <div className="flex items-center gap-1">
                    {b.alert_level === 'ok' ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    ) : (
                      <AlertTriangle className={`w-4 h-4 ${b.alert_level === 'exceeded' ? 'text-red-500' : 'text-amber-500'}`} />
                    )}
                    <button onClick={() => handleDelete(b.id)} className="p-1 rounded hover:bg-red-500/10 text-[var(--sw-text-muted)] hover:text-red-600 cursor-pointer" aria-label="Delete budget">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="font-display text-lg font-bold tabular-nums">
                  {formatCurrency(b.spent_amount, currency)}
                  <span className="text-xs font-normal text-[var(--sw-text-muted)] ml-1.5">
                    of {formatCurrency(b.limit_amount, currency)}
                  </span>
                </div>

                <div className="h-2.5 rounded-full bg-[var(--sw-surface-muted)] overflow-hidden">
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

                <div className="flex items-center justify-between text-[11px] text-[var(--sw-text-muted)] tabular-nums">
                  <span>{b.utilization_pct}% used (alert @ {b.alert_threshold}%)</span>
                  <button onClick={() => openModal(b)} className="font-semibold text-[var(--sw-accent)] hover:underline cursor-pointer">
                    Edit
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Set Budget Limit" subtitle={`Applies to ${formatMonthLabel(month)}`}>
        <form onSubmit={handleSave} className="space-y-3.5">
          <div>
            <label className="sw-label">Category</label>
            <select className="sw-input" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="TOTAL">Overall Monthly Budget (TOTAL)</option>
              {categories.map((c) => (
                <option key={c.id} value={c.name}>{c.name}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Monthly Limit ({currency})</label>
              <input type="number" step="0.01" min="1" required className="sw-input" value={limitAmount} onChange={(e) => setLimitAmount(e.target.value)} />
            </div>
            <div>
              <label className="sw-label">Alert Threshold (%)</label>
              <input type="number" min="10" max="100" required className="sw-input" value={alertThreshold} onChange={(e) => setAlertThreshold(e.target.value)} />
            </div>
          </div>
          <div>
            <label className="sw-label">Notes (optional)</label>
            <input type="text" className="sw-input" placeholder="e.g. Dining out cap" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="sw-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="sw-btn-primary">{saving ? 'Saving...' : 'Save budget'}</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}
