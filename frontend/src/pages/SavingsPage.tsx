import React, { useCallback, useEffect, useState } from 'react';
import { PiggyBank, Plus, Trash2, Pencil, CheckCircle2, PlusCircle } from 'lucide-react';
import { Layout } from '../components/Layout';
import { StatCard } from '../components/StatCard';
import { Modal } from '../components/Modal';
import { LoadingState } from '../components/LoadingState';
import { EmptyState } from '../components/EmptyState';
import { apiRequest } from '../lib/api';
import { SavingsGoal } from '../lib/types';
import { formatCurrency, formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

interface GoalsResponse {
  items: SavingsGoal[];
  summary: {
    total_goals: number;
    completed_goals: number;
    total_target: number;
    total_saved: number;
    overall_progress_pct: number;
    monthly_target_total: number;
  };
}

const EMPTY_GOAL = {
  title: '',
  target_amount: '',
  current_amount: '0',
  monthly_target: '',
  target_date: '',
  category: 'Safety Net',
  notes: '',
};

export function SavingsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [data, setData] = useState<GoalsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SavingsGoal | null>(null);
  const [form, setForm] = useState(EMPTY_GOAL);
  const [saving, setSaving] = useState(false);

  const [contribGoal, setContribGoal] = useState<SavingsGoal | null>(null);
  const [contribAmt, setContribAmt] = useState('');

  const loadGoals = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiRequest<GoalsResponse>('/savings-goals');
      setData(res);
    } catch (err: any) {
      showToast(err.message || 'Failed to load savings goals.', 'error');
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadGoals();
  }, [loadGoals]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_GOAL);
    setModalOpen(true);
  };

  const openEdit = (g: SavingsGoal) => {
    setEditing(g);
    setForm({
      title: g.title,
      target_amount: String(g.target_amount),
      current_amount: String(g.current_amount),
      monthly_target: g.monthly_target !== null ? String(g.monthly_target) : '',
      target_date: g.target_date || '',
      category: g.category,
      notes: g.notes || '',
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const body = {
        title: form.title.trim(),
        target_amount: Number(form.target_amount),
        current_amount: Number(form.current_amount || 0),
        monthly_target: form.monthly_target ? Number(form.monthly_target) : null,
        target_date: form.target_date || null,
        category: form.category.trim() || 'General',
        notes: form.notes.trim() || null,
      };
      if (editing) {
        await apiRequest(`/savings-goals/${editing.id}`, { method: 'PUT', body: JSON.stringify(body) });
        showToast('Savings goal updated.', 'success');
      } else {
        await apiRequest('/savings-goals', { method: 'POST', body: JSON.stringify(body) });
        showToast('Savings goal created.', 'success');
      }
      setModalOpen(false);
      loadGoals();
    } catch (err: any) {
      showToast(err.message || 'Could not save goal.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleContribute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!contribGoal) return;
    try {
      await apiRequest(`/savings-goals/${contribGoal.id}/contribute`, {
        method: 'POST',
        body: JSON.stringify({ amount: Number(contribAmt) }),
      });
      showToast(`Added ${formatCurrency(Number(contribAmt), currency)} to ${contribGoal.title}!`, 'success');
      setContribGoal(null);
      setContribAmt('');
      loadGoals();
    } catch (err: any) {
      showToast(err.message || 'Contribution failed.', 'error');
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm('Delete this savings goal?')) return;
    try {
      await apiRequest(`/savings-goals/${id}`, { method: 'DELETE' });
      showToast('Savings goal deleted.', 'success');
      loadGoals();
    } catch (err: any) {
      showToast(err.message || 'Delete failed.', 'error');
    }
  };

  return (
    <Layout
      title="Savings Tracker"
      subtitle="Define savings targets, log contributions, and monitor milestone progress"
      actions={
        <button onClick={openCreate} className="sw-btn-primary">
          <Plus className="w-4 h-4" />
          <span className="hidden sm:inline">New Goal</span>
        </button>
      }
    >
      {loading ? (
        <LoadingState />
      ) : data ? (
        <div className="space-y-6">
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <StatCard highlight label="Total Saved" value={formatCurrency(data.summary.total_saved, currency)} sublabel={`${data.summary.overall_progress_pct}% of total target`} icon={PiggyBank} />
            <StatCard label="Combined Target" value={formatCurrency(data.summary.total_target, currency)} icon={CheckCircle2} />
            <StatCard label="Monthly Target Sum" value={formatCurrency(data.summary.monthly_target_total, currency)} sublabel="Across active goals" icon={PlusCircle} />
            <StatCard label="Goals Completed" value={`${data.summary.completed_goals} / ${data.summary.total_goals}`} icon={CheckCircle2} />
          </div>

          {data.items.length === 0 ? (
            <EmptyState
              icon={PiggyBank}
              title="No savings goals yet"
              description="Create an emergency fund, travel budget, or purchase goal and track contributions over time."
              action={<button onClick={openCreate} className="sw-btn-primary"><Plus className="w-4 h-4" /> Create first goal</button>}
            />
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {data.items.map((goal) => (
                <div key={goal.id} className="sw-card p-5 flex flex-col justify-between gap-4">
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[var(--sw-forest-soft)] text-[var(--sw-accent)]">
                          {goal.category}
                        </span>
                        <h3 className="font-display text-base font-bold mt-2">{goal.title}</h3>
                      </div>
                      <div className="flex items-center gap-1">
                        <button onClick={() => openEdit(goal)} className="p-1.5 rounded-lg hover:bg-[var(--sw-surface-muted)] cursor-pointer" aria-label="Edit">
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button onClick={() => handleDelete(goal.id)} className="p-1.5 rounded-lg hover:bg-red-500/10 text-[var(--sw-text-muted)] hover:text-red-600 cursor-pointer" aria-label="Delete">
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="mt-4">
                      <div className="flex items-baseline justify-between gap-2 mb-1.5">
                        <span className="font-display text-xl font-bold tabular-nums">{formatCurrency(goal.current_amount, currency)}</span>
                        <span className="text-xs text-[var(--sw-text-muted)] tabular-nums">of {formatCurrency(goal.target_amount, currency)}</span>
                      </div>
                      <div className="h-2.5 rounded-full bg-[var(--sw-surface-muted)] overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all ${goal.progress_pct >= 100 ? 'bg-emerald-500' : 'bg-[#1d6b47] dark:bg-emerald-400'}`}
                          style={{ width: `${Math.min(100, goal.progress_pct)}%` }}
                        />
                      </div>
                      <div className="flex justify-between text-[11px] text-[var(--sw-text-muted)] mt-1.5 tabular-nums">
                        <span className="font-semibold text-[var(--sw-accent)]">{goal.progress_pct}%</span>
                        <span>{formatCurrency(goal.remaining_amount, currency)} left</span>
                      </div>
                    </div>
                  </div>

                  <div className="pt-3 border-t border-[var(--sw-border)] flex items-center justify-between gap-2 text-xs">
                    <div className="text-[var(--sw-text-muted)]">
                      {goal.target_date ? `Target: ${formatDate(goal.target_date)}` : goal.monthly_target ? `${formatCurrency(goal.monthly_target, currency)}/mo` : 'Flexible timeline'}
                    </div>
                    <button
                      onClick={() => {
                        setContribGoal(goal);
                        setContribAmt(goal.monthly_target ? String(goal.monthly_target) : '');
                      }}
                      className="sw-btn-primary py-1.5 px-3 text-xs"
                    >
                      + Contribute
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : null}

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title={editing ? 'Edit Savings Goal' : 'Create Savings Goal'}>
        <form onSubmit={handleSave} className="space-y-3.5">
          <div>
            <label className="sw-label">Goal title</label>
            <input type="text" required className="sw-input" placeholder="Emergency Fund" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Target Amount ({currency})</label>
              <input type="number" step="0.01" min="1" required className="sw-input" value={form.target_amount} onChange={(e) => setForm({ ...form, target_amount: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Saved So Far ({currency})</label>
              <input type="number" step="0.01" min="0" className="sw-input" value={form.current_amount} onChange={(e) => setForm({ ...form, current_amount: e.target.value })} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Monthly Target (optional)</label>
              <input type="number" step="0.01" min="0" className="sw-input" value={form.monthly_target} onChange={(e) => setForm({ ...form, monthly_target: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Target Date (optional)</label>
              <input type="date" className="sw-input" value={form.target_date} onChange={(e) => setForm({ ...form, target_date: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="sw-label">Category</label>
            <input type="text" className="sw-input" placeholder="Safety Net, Travel, Home..." value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="sw-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="sw-btn-primary">{saving ? 'Saving...' : 'Save goal'}</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(contribGoal)} onClose={() => setContribGoal(null)} title="Add Contribution" subtitle={contribGoal?.title}>
        <form onSubmit={handleContribute} className="space-y-4">
          <div>
            <label className="sw-label">Amount to add ({currency})</label>
            <input type="number" step="0.01" min="1" required className="sw-input" value={contribAmt} onChange={(e) => setContribAmt(e.target.value)} autoFocus />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setContribGoal(null)} className="sw-btn-secondary">Cancel</button>
            <button type="submit" className="sw-btn-primary">Log Contribution</button>
          </div>
        </form>
      </Modal>
    </Layout>
  );
}
