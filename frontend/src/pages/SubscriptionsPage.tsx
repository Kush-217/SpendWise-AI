import React, { useCallback, useEffect, useState } from 'react';
import {
  Repeat,
  Plus,
  Sparkles,
  CheckCircle2,
  Ban,
  Pencil,
  Trash2,
  CalendarClock,
  Info,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatCard } from '../components/StatCard';
import { Modal } from '../components/Modal';
import { LoadingState } from '../components/LoadingState';
import { EmptyState } from '../components/EmptyState';
import { apiRequest } from '../lib/api';
import { Subscription } from '../lib/types';
import { formatCurrency, formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

interface SubsResponse {
  items: Subscription[];
  summary: {
    total_count: number;
    active_count: number;
    detected_pending_confirmation: number;
    monthly_estimated_cost: number;
    annual_estimated_cost: number;
  };
  upcoming_30_days: Subscription[];
}

const EMPTY_SUB = {
  name: '',
  merchant: '',
  amount: '',
  frequency: 'monthly' as Subscription['frequency'],
  last_payment_date: '',
  next_payment_date: '',
  category: 'Subscriptions',
  status: 'active' as Subscription['status'],
  notes: '',
};

export function SubscriptionsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [data, setData] = useState<SubsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [detecting, setDetecting] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Subscription | null>(null);
  const [form, setForm] = useState(EMPTY_SUB);
  const [saving, setSaving] = useState(false);

  const fetchSubs = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiRequest<SubsResponse>('/subscriptions');
      setData(res);
    } catch (err: any) {
      showToast(err.message || 'Failed to load subscriptions.', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchSubs();
  }, [fetchSubs]);

  const handleDetect = async () => {
    setDetecting(true);
    try {
      const res = await apiRequest<{ detected_count: number }>('/subscriptions/detect', { method: 'POST' });
      showToast(`Scan complete: ${res.detected_count} recurring pattern(s) identified.`, 'success');
      fetchSubs();
    } catch (err: any) {
      showToast(err.message || 'Detection failed.', 'error');
    } finally {
      setDetecting(false);
    }
  };

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_SUB);
    setModalOpen(true);
  };

  const openEdit = (s: Subscription) => {
    setEditing(s);
    setForm({
      name: s.name,
      merchant: s.merchant,
      amount: String(s.amount),
      frequency: s.frequency,
      last_payment_date: s.last_payment_date || '',
      next_payment_date: s.next_payment_date || '',
      category: s.category,
      status: s.status,
      notes: s.notes || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const body = {
        name: form.name.trim(),
        merchant: form.merchant.trim() || form.name.trim(),
        amount: Number(form.amount),
        frequency: form.frequency,
        last_payment_date: form.last_payment_date || null,
        next_payment_date: form.next_payment_date || null,
        category: form.category,
        status: form.status,
        notes: form.notes.trim() || null,
      };
      if (editing) {
        await apiRequest(`/subscriptions/${editing.id}`, { method: 'PUT', body: JSON.stringify(body) });
        showToast('Subscription updated.', 'success');
      } else {
        await apiRequest('/subscriptions', { method: 'POST', body: JSON.stringify(body) });
        showToast('Subscription added.', 'success');
      }
      setModalOpen(false);
      fetchSubs();
    } catch (err: any) {
      showToast(err.message || 'Could not save subscription.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const quickUpdate = async (sub: Subscription, patch: Partial<Subscription>, msg: string) => {
    try {
      await apiRequest(`/subscriptions/${sub.id}`, { method: 'PUT', body: JSON.stringify(patch) });
      showToast(msg, 'success');
      fetchSubs();
    } catch (err: any) {
      showToast(err.message || 'Update failed.', 'error');
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm('Remove this subscription from your tracker?')) return;
    try {
      await apiRequest(`/subscriptions/${id}`, { method: 'DELETE' });
      showToast('Subscription removed.', 'success');
      fetchSubs();
    } catch (err: any) {
      showToast(err.message || 'Delete failed.', 'error');
    }
  };

  return (
    <Layout
      title="Subscription Manager"
      subtitle="Recurring charge detection with confidence scoring and upcoming bill calendar"
      actions={
        <div className="flex gap-2">
          <button onClick={handleDetect} disabled={detecting} className="sw-btn-secondary">
            <Sparkles className="w-4 h-4" />
            <span className="hidden sm:inline">{detecting ? 'Scanning...' : 'Run Auto-Detection'}</span>
          </button>
          <button onClick={openCreate} className="sw-btn-primary">
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">Add Manual</span>
          </button>
        </div>
      }
    >
      <div className="mb-5 flex items-start gap-2.5 p-3.5 rounded-xl bg-[var(--sw-forest-soft)] border border-[var(--sw-accent)]/20 text-xs text-[var(--sw-text-secondary)]">
        <Info className="w-4 h-4 text-[var(--sw-accent)] shrink-0 mt-0.5" />
        <span>
          SpendWise AI <strong>never cancels real-world subscriptions automatically</strong>. Marking a subscription as cancelled only updates your tracker after you cancel directly with the provider.
        </span>
      </div>

      {loading ? (
        <LoadingState />
      ) : data ? (
        <div className="space-y-6">
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard highlight label="Est. Monthly Cost" value={formatCurrency(data.summary.monthly_estimated_cost, currency)} icon={Repeat} />
            <StatCard label="Est. Annual Cost" value={formatCurrency(data.summary.annual_estimated_cost, currency)} icon={CalendarClock} />
            <StatCard label="Active Subscriptions" value={String(data.summary.active_count)} sublabel={`${data.summary.total_count} total tracked`} icon={CheckCircle2} />
            <StatCard label="Pending Review" value={String(data.summary.detected_pending_confirmation)} sublabel="Auto-detected items" icon={Sparkles} />
          </div>

          {data.upcoming_30_days.length > 0 && (
            <div className="sw-card p-5">
              <h2 className="font-display text-base font-semibold mb-3">Upcoming Payments (Next 30 Days)</h2>
              <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                {data.upcoming_30_days.map((s) => (
                  <div key={s.id} className="p-3.5 rounded-xl bg-[var(--sw-surface-muted)]/70 border border-[var(--sw-border)] flex items-center justify-between">
                    <div className="min-w-0">
                      <div className="text-sm font-semibold truncate">{s.name}</div>
                      <div className="text-xs text-[var(--sw-text-muted)]">Due {formatDate(s.next_payment_date)}</div>
                    </div>
                    <div className="font-display font-bold tabular-nums text-sm shrink-0 ml-2">
                      {formatCurrency(s.amount, currency)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {data.items.length === 0 ? (
            <EmptyState
              icon={Repeat}
              title="No subscriptions tracked yet"
              description="Import at least 2 months of bank statements and run Auto-Detection, or add recurring bills manually."
              action={
                <>
                  <button onClick={handleDetect} className="sw-btn-secondary"><Sparkles className="w-4 h-4" /> Scan transactions</button>
                  <button onClick={openCreate} className="sw-btn-primary"><Plus className="w-4 h-4" /> Add subscription</button>
                </>
              }
            />
          ) : (
            <div className="grid md:grid-cols-2 gap-4">
              {data.items.map((sub) => (
                <div key={sub.id} className={`sw-card p-5 flex flex-col justify-between gap-4 ${sub.status === 'cancelled' ? 'opacity-65' : ''}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-display text-base font-bold truncate">{sub.name}</h3>
                        <span
                          className={`text-[10px] font-semibold px-2 py-0.5 rounded-full capitalize ${
                            sub.status === 'active'
                              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                              : sub.status === 'paused'
                              ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                              : 'bg-slate-500/15 text-slate-600 dark:text-slate-300'
                          }`}
                        >
                          {sub.status}
                        </span>
                        <span
                          className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                            sub.is_confirmed
                              ? 'bg-[var(--sw-forest-soft)] text-[var(--sw-accent)]'
                              : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                          }`}
                        >
                          {sub.origin === 'detected' ? (sub.is_confirmed ? 'Detected · Confirmed' : 'Auto-detected') : 'Manual'}
                        </span>
                      </div>
                      <p className="text-xs text-[var(--sw-text-muted)] mt-1">
                        {sub.merchant} · {sub.category} · {sub.occurrence_count} payment(s) seen
                      </p>
                    </div>
                    <div className="text-right shrink-0">
                      <div className="font-display text-lg font-bold tabular-nums">{formatCurrency(sub.amount, currency)}</div>
                      <div className="text-[11px] text-[var(--sw-text-muted)] capitalize">/{sub.frequency}</div>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-xs bg-[var(--sw-surface-muted)]/60 rounded-xl p-3">
                    <div>
                      <div className="text-[10px] text-[var(--sw-text-muted)]">Last Paid</div>
                      <div className="font-medium mt-0.5">{formatDate(sub.last_payment_date)}</div>
                    </div>
                    <div>
                      <div className="text-[10px] text-[var(--sw-text-muted)]">Next Est.</div>
                      <div className="font-medium mt-0.5">{formatDate(sub.next_payment_date)}</div>
                    </div>
                    <div>
                      <div className="text-[10px] text-[var(--sw-text-muted)]">Annual Est.</div>
                      <div className="font-semibold tabular-nums mt-0.5">{formatCurrency(sub.annual_cost, currency)}</div>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="text-[11px] text-[var(--sw-text-muted)]">
                      Confidence: <strong className="text-[var(--sw-text)]">{Math.round(sub.confidence * 100)}%</strong>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {!sub.is_confirmed && (
                        <button
                          onClick={() => quickUpdate(sub, { is_confirmed: true }, 'Subscription confirmed!')}
                          className="sw-btn-primary py-1.5 px-2.5 text-xs"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Confirm
                        </button>
                      )}
                      {sub.status !== 'cancelled' && (
                        <button
                          onClick={() => quickUpdate(sub, { status: 'cancelled' }, 'Marked as cancelled in tracker.')}
                          className="sw-btn-secondary py-1.5 px-2.5 text-xs"
                          title="Mark cancelled"
                        >
                          <Ban className="w-3.5 h-3.5" /> Cancel
                        </button>
                      )}
                      <button onClick={() => openEdit(sub)} className="p-1.5 rounded-lg hover:bg-[var(--sw-surface-muted)] cursor-pointer" aria-label="Edit">
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button onClick={() => handleDelete(sub.id)} className="p-1.5 rounded-lg hover:bg-red-500/10 text-[var(--sw-text-muted)] hover:text-red-600 cursor-pointer" aria-label="Delete">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Subscription' : 'Add Subscription'}>
        <form onSubmit={handleSave} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Name</label>
              <input type="text" required className="sw-input" placeholder="Netflix Premium" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Merchant</label>
              <input type="text" required className="sw-input" placeholder="Netflix" value={form.merchant} onChange={(e) => setForm({ ...form, merchant: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Amount ({currency})</label>
              <input type="number" step="0.01" min="0.01" required className="sw-input" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Billing frequency</label>
              <select className="sw-input" value={form.frequency} onChange={(e) => setForm({ ...form, frequency: e.target.value as Subscription['frequency'] })}>
                <option value="weekly">Weekly</option>
                <option value="monthly">Monthly</option>
                <option value="quarterly">Quarterly</option>
                <option value="yearly">Yearly</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Last payment date</label>
              <input type="date" className="sw-input" value={form.last_payment_date} onChange={(e) => setForm({ ...form, last_payment_date: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Next estimated date</label>
              <input type="date" className="sw-input" value={form.next_payment_date} onChange={(e) => setForm({ ...form, next_payment_date: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Category</label>
              <input type="text" className="sw-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Status</label>
              <select className="sw-input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value as Subscription['status'] })}>
                <option value="active">Active</option>
                <option value="paused">Paused</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>
          </div>
          <div>
            <label className="sw-label">Notes</label>
            <textarea className="sw-input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="sw-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="sw-btn-primary">{saving ? 'Saving...' : 'Save'}</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}
