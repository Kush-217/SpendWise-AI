import React, { useCallback, useEffect, useState } from 'react';
import {
  Plus,
  Search,
  Pencil,
  Trash2,
  Wand2,
  ChevronLeft,
  ChevronRight,
  Tags,
  AlertTriangle,
  Repeat,
  ArrowLeftRight,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { Modal } from '../components/Modal';
import { LoadingState } from '../components/LoadingState';
import { EmptyState } from '../components/EmptyState';
import { apiRequest } from '../lib/api';
import { Category, CategoryRule, Transaction, TransactionListResponse } from '../lib/types';
import { formatCurrency, formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const EMPTY_FORM = {
  txn_date: new Date().toISOString().slice(0, 10),
  description: '',
  merchant: '',
  amount: '',
  txn_type: 'debit' as 'debit' | 'credit',
  category: '',
  reference_no: '',
  notes: '',
  save_rule: true,
};

export function TransactionsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [resp, setResp] = useState<TransactionListResponse | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [rules, setRules] = useState<CategoryRule[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [onlyRecurring, setOnlyRecurring] = useState(false);
  const [onlyAnomalies, setOnlyAnomalies] = useState(false);
  const [page, setPage] = useState(1);

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [bulkCategory, setBulkCategory] = useState('');

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Transaction | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const [rulesModalOpen, setRulesModalOpen] = useState(false);
  const [newRulePattern, setNewRulePattern] = useState('');
  const [newRuleCategory, setNewRuleCategory] = useState('Food & Dining');

  const fetchAll = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '25' });
      if (search.trim()) params.set('search', search.trim());
      if (categoryFilter) params.set('category', categoryFilter);
      if (typeFilter) params.set('txn_type', typeFilter);
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      if (onlyRecurring) params.set('only_recurring', 'true');
      if (onlyAnomalies) params.set('only_anomalies', 'true');

      const [listData, cats] = await Promise.all([
        apiRequest<TransactionListResponse>(`/transactions?${params.toString()}`),
        apiRequest<Category[]>('/categories'),
      ]);
      setResp(listData);
      setCategories(cats);
      setSelectedIds([]);
    } catch (err: any) {
      showToast(err.message || 'Failed to load transactions.', 'error');
    } finally {
      setLoading(false);
    }
  }, [page, search, categoryFilter, typeFilter, startDate, endDate, onlyRecurring, onlyAnomalies, showToast]);

  const fetchRules = useCallback(async () => {
    try {
      const list = await apiRequest<CategoryRule[]>('/category-rules');
      setRules(list);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(fetchAll, search ? 250 : 0);
    return () => window.clearTimeout(t);
  }, [fetchAll, search]);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (txn: Transaction) => {
    setEditing(txn);
    setForm({
      txn_date: txn.txn_date,
      description: txn.raw_description,
      merchant: txn.merchant,
      amount: String(txn.amount),
      txn_type: txn.txn_type,
      category: txn.category,
      reference_no: txn.reference_no || '',
      notes: txn.notes || '',
      save_rule: true,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const amt = Number(form.amount);
    if (!Number.isFinite(amt) || amt <= 0) {
      showToast('Enter a valid amount greater than 0.', 'error');
      return;
    }
    setSaving(true);
    try {
      const body = {
        txn_date: form.txn_date,
        description: form.description.trim(),
        merchant: form.merchant.trim() || undefined,
        amount: amt,
        txn_type: form.txn_type,
        category: form.category || undefined,
        reference_no: form.reference_no.trim() || undefined,
        notes: form.notes.trim() || undefined,
        save_rule: form.save_rule,
      };
      if (editing) {
        await apiRequest(`/transactions/${editing.id}`, { method: 'PUT', body: JSON.stringify(body) });
        showToast('Transaction updated.', 'success');
      } else {
        await apiRequest('/transactions', { method: 'POST', body: JSON.stringify(body) });
        showToast('Transaction added.', 'success');
      }
      setModalOpen(false);
      fetchAll();
    } catch (err: any) {
      showToast(err.message || 'Could not save transaction.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm('Delete this transaction permanently?')) return;
    try {
      await apiRequest(`/transactions/${id}`, { method: 'DELETE' });
      showToast('Transaction deleted.', 'success');
      fetchAll();
    } catch (err: any) {
      showToast(err.message || 'Delete failed.', 'error');
    }
  };

  const handleBulkCategorize = async () => {
    if (!selectedIds.length || !bulkCategory) return;
    try {
      const res = await apiRequest<{ updated: number }>('/transactions/bulk-categorize', {
        method: 'POST',
        body: JSON.stringify({ transaction_ids: selectedIds, category: bulkCategory, save_rule: true }),
      });
      showToast(`Updated ${res.updated} transaction(s) to ${bulkCategory}.`, 'success');
      setBulkCategory('');
      fetchAll();
    } catch (err: any) {
      showToast(err.message || 'Bulk update failed.', 'error');
    }
  };

  const handleAutoRecategorize = async () => {
    try {
      const res = await apiRequest<{ updated: number }>('/transactions/recategorize-auto?only_other=true', {
        method: 'POST',
      });
      showToast(`Re-categorized ${res.updated} uncategorized transaction(s).`, 'success');
      fetchAll();
    } catch (err: any) {
      showToast(err.message || 'Auto-categorize failed.', 'error');
    }
  };

  const handleAddRule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newRulePattern.trim().length < 2) return;
    try {
      await apiRequest('/category-rules', {
        method: 'POST',
        body: JSON.stringify({ pattern: newRulePattern.trim(), category: newRuleCategory }),
      });
      setNewRulePattern('');
      showToast('Category rule saved.', 'success');
      fetchRules();
    } catch (err: any) {
      showToast(err.message || 'Could not add rule.', 'error');
    }
  };

  const handleDeleteRule = async (id: string) => {
    try {
      await apiRequest(`/category-rules/${id}`, { method: 'DELETE' });
      fetchRules();
    } catch (err: any) {
      showToast(err.message || 'Failed to delete rule.', 'error');
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const items = resp?.items || [];

  return (
    <Layout
      title="Transactions"
      subtitle="Search, edit, categorize, and manage custom auto-categorization rules"
      actions={
        <div className="flex gap-2">
          <button
            onClick={() => {
              fetchRules();
              setRulesModalOpen(true);
            }}
            className="sw-btn-secondary"
          >
            <Tags className="w-4 h-4" />
            <span className="hidden sm:inline">Rules</span>
          </button>
          <button onClick={openCreate} className="sw-btn-primary">
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">Add Transaction</span>
          </button>
        </div>
      }
    >
      {/* Filters */}
      <div className="sw-card p-4 mb-5 space-y-3">
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="relative lg:col-span-2">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
            <input
              type="text"
              className="sw-input pl-9 py-2"
              placeholder="Search merchant, narration, reference..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
            />
          </div>
          <select
            className="sw-input py-2"
            value={categoryFilter}
            onChange={(e) => {
              setPage(1);
              setCategoryFilter(e.target.value);
            }}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.name}>{c.name}</option>
            ))}
          </select>
          <select
            className="sw-input py-2"
            value={typeFilter}
            onChange={(e) => {
              setPage(1);
              setTypeFilter(e.target.value);
            }}
          >
            <option value="">Debit & Credit</option>
            <option value="debit">Expenses (Debit)</option>
            <option value="credit">Income (Credit)</option>
          </select>
          <button onClick={handleAutoRecategorize} className="sw-btn-secondary py-2 text-xs">
            <Wand2 className="w-3.5 h-3.5" /> Auto-Categorize "Other"
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-3 text-xs">
            <input type="date" className="sw-input w-auto py-1.5 text-xs" value={startDate} onChange={(e) => { setPage(1); setStartDate(e.target.value); }} />
            <span className="text-[var(--sw-text-muted)]">to</span>
            <input type="date" className="sw-input w-auto py-1.5 text-xs" value={endDate} onChange={(e) => { setPage(1); setEndDate(e.target.value); }} />
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={onlyRecurring} onChange={(e) => { setPage(1); setOnlyRecurring(e.target.checked); }} />
              Recurring only
            </label>
            <label className="inline-flex items-center gap-1.5 cursor-pointer">
              <input type="checkbox" checked={onlyAnomalies} onChange={(e) => { setPage(1); setOnlyAnomalies(e.target.checked); }} />
              Anomalies only
            </label>
          </div>
          {resp && (
            <div className="text-xs text-[var(--sw-text-muted)] tabular-nums">
              {resp.total} matches · Debits: <strong className="text-[var(--sw-text)]">{formatCurrency(resp.total_debits, currency)}</strong> · Credits: <strong className="text-emerald-700 dark:text-emerald-400">{formatCurrency(resp.total_credits, currency)}</strong>
            </div>
          )}
        </div>
      </div>

      {/* Bulk action bar */}
      {selectedIds.length > 0 && (
        <div className="sw-card p-3 mb-4 flex flex-wrap items-center justify-between gap-3 bg-[var(--sw-forest-soft)] border-[var(--sw-accent)]/30">
          <span className="text-xs font-semibold text-[var(--sw-accent)]">{selectedIds.length} selected</span>
          <div className="flex items-center gap-2">
            <select className="sw-input w-auto py-1.5 text-xs" value={bulkCategory} onChange={(e) => setBulkCategory(e.target.value)}>
              <option value="">Choose category...</option>
              {categories.map((c) => (
                <option key={c.id} value={c.name}>{c.name}</option>
              ))}
            </select>
            <button onClick={handleBulkCategorize} disabled={!bulkCategory} className="sw-btn-primary py-1.5 text-xs">
              Apply & Learn Rule
            </button>
          </div>
        </div>
      )}

      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState
          icon={ArrowLeftRight}
          title="No transactions match your filters"
          description="Try clearing filters, adding a manual entry, or uploading a bank statement CSV."
          action={<button onClick={openCreate} className="sw-btn-primary"><Plus className="w-4 h-4" /> Add transaction</button>}
        />
      ) : (
        <div className="sw-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--sw-text-muted)] bg-[var(--sw-surface-muted)]/60 border-b border-[var(--sw-border)]">
                  <th className="py-3 pl-4 pr-2 w-10">
                    <input
                      type="checkbox"
                      aria-label="Select all"
                      checked={items.length > 0 && selectedIds.length === items.length}
                      onChange={(e) => setSelectedIds(e.target.checked ? items.map((i) => i.id) : [])}
                    />
                  </th>
                  <th className="py-3 pr-3 font-semibold">Date</th>
                  <th className="py-3 pr-3 font-semibold">Merchant / Description</th>
                  <th className="py-3 pr-3 font-semibold">Category</th>
                  <th className="py-3 pr-3 font-semibold text-right">Amount</th>
                  <th className="py-3 pr-4 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--sw-border)]">
                {items.map((txn) => (
                  <tr key={txn.id} className="hover:bg-[var(--sw-surface-muted)]/45">
                    <td className="py-3 pl-4 pr-2">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(txn.id)}
                        onChange={() => toggleSelect(txn.id)}
                        aria-label={`Select ${txn.merchant}`}
                      />
                    </td>
                    <td className="py-3 pr-3 text-xs text-[var(--sw-text-muted)] whitespace-nowrap">
                      {formatDate(txn.txn_date)}
                    </td>
                    <td className="py-3 pr-3 max-w-md">
                      <div className="font-semibold text-[var(--sw-text)] flex items-center gap-1.5 flex-wrap">
                        <span>{txn.merchant}</span>
                        {txn.is_recurring && (
                          <span className="inline-flex items-center gap-0.5 text-[10px] px-1.5 py-0.5 rounded bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] font-semibold">
                            <Repeat className="w-2.5 h-2.5" /> Recurring
                          </span>
                        )}
                        {txn.is_anomaly && !txn.anomaly_dismissed && (
                          <span className="inline-flex items-center gap-0.5 text-[10px] px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 font-semibold" title={txn.anomaly_reason || ''}>
                            <AlertTriangle className="w-2.5 h-2.5" /> Unusual
                          </span>
                        )}
                        {txn.is_demo && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-500/15 text-slate-600 dark:text-slate-300 font-medium">
                            Demo
                          </span>
                        )}
                      </div>
                      <div className="text-xs text-[var(--sw-text-muted)] truncate mt-0.5" title={txn.raw_description}>
                        {txn.clean_description}
                      </div>
                    </td>
                    <td className="py-3 pr-3 whitespace-nowrap">
                      <div className="text-xs font-medium">{txn.category}</div>
                      <div className="text-[10px] text-[var(--sw-text-muted)] capitalize">
                        {txn.category_source.replace('_', ' ')} · {Math.round(txn.category_confidence * 100)}%
                      </div>
                    </td>
                    <td
                      className={`py-3 pr-3 text-right font-semibold tabular-nums whitespace-nowrap ${
                        txn.txn_type === 'credit' ? 'text-emerald-700 dark:text-emerald-400' : 'text-[var(--sw-text)]'
                      }`}
                    >
                      {txn.txn_type === 'credit' ? '+' : '−'}
                      {formatCurrency(txn.amount, currency)}
                    </td>
                    <td className="py-3 pr-4 text-right whitespace-nowrap">
                      <button
                        onClick={() => openEdit(txn)}
                        className="p-1.5 rounded-lg hover:bg-[var(--sw-surface-muted)] text-[var(--sw-text-secondary)] cursor-pointer"
                        title="Edit"
                        aria-label="Edit transaction"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(txn.id)}
                        className="p-1.5 rounded-lg hover:bg-red-500/10 text-[var(--sw-text-muted)] hover:text-red-600 cursor-pointer ml-1"
                        title="Delete"
                        aria-label="Delete transaction"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {resp && resp.total_pages > 1 && (
            <div className="px-4 py-3 border-t border-[var(--sw-border)] flex items-center justify-between text-xs">
              <span className="text-[var(--sw-text-muted)]">
                Page {resp.page} of {resp.total_pages}
              </span>
              <div className="flex gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="sw-btn-secondary py-1.5 px-2.5 text-xs"
                >
                  <ChevronLeft className="w-4 h-4" /> Prev
                </button>
                <button
                  disabled={page >= resp.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="sw-btn-secondary py-1.5 px-2.5 text-xs"
                >
                  Next <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? 'Edit Transaction' : 'Add Transaction'}
        subtitle="Leave category blank on new entries to auto-categorize."
      >
        <form onSubmit={handleSave} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Date</label>
              <input type="date" required className="sw-input" value={form.txn_date} onChange={(e) => setForm({ ...form, txn_date: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Type</label>
              <select className="sw-input" value={form.txn_type} onChange={(e) => setForm({ ...form, txn_type: e.target.value as 'debit' | 'credit' })}>
                <option value="debit">Expense (Debit)</option>
                <option value="credit">Income (Credit)</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Amount ({currency})</label>
              <input type="number" step="0.01" min="0.01" required className="sw-input" placeholder="0.00" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Category</label>
              <select className="sw-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                <option value="">Auto-detect</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.name}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="sw-label">Description / Narration</label>
            <input type="text" required className="sw-input" placeholder="e.g. UPI/SWIGGY/FOOD ORDER" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="sw-label">Merchant (optional)</label>
              <input type="text" className="sw-input" placeholder="Auto-extracted if empty" value={form.merchant} onChange={(e) => setForm({ ...form, merchant: e.target.value })} />
            </div>
            <div>
              <label className="sw-label">Reference No. (optional)</label>
              <input type="text" className="sw-input" placeholder="UTR / Chq ref" value={form.reference_no} onChange={(e) => setForm({ ...form, reference_no: e.target.value })} />
            </div>
          </div>

          <div>
            <label className="sw-label">Notes (optional)</label>
            <textarea className="sw-input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>

          <label className="flex items-center gap-2 text-xs text-[var(--sw-text-secondary)] cursor-pointer">
            <input type="checkbox" checked={form.save_rule} onChange={(e) => setForm({ ...form, save_rule: e.target.checked })} />
            Remember this merchant-to-category correction for future imports
          </label>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="sw-btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="sw-btn-primary">
              {saving ? 'Saving...' : editing ? 'Save changes' : 'Add transaction'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Rules Modal */}
      <Modal
        open={rulesModalOpen}
        onClose={() => setRulesModalOpen(false)}
        title="Custom Category Rules"
        subtitle="Rules override keyword matching and run first on every CSV import."
      >
        <form onSubmit={handleAddRule} className="flex flex-col sm:flex-row gap-2 mb-4">
          <input
            type="text"
            className="sw-input flex-1"
            placeholder="Keyword / merchant (e.g. blue tokai)"
            value={newRulePattern}
            onChange={(e) => setNewRulePattern(e.target.value)}
            required
          />
          <select className="sw-input sm:w-44" value={newRuleCategory} onChange={(e) => setNewRuleCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c.id} value={c.name}>{c.name}</option>
            ))}
          </select>
          <button type="submit" className="sw-btn-primary shrink-0">Add</button>
        </form>

        {rules.length === 0 ? (
          <p className="text-xs text-[var(--sw-text-muted)] text-center py-6">
            No custom rules yet. Edit a transaction category or add one above.
          </p>
        ) : (
          <div className="divide-y divide-[var(--sw-border)] max-h-64 overflow-y-auto">
            {rules.map((r) => (
              <div key={r.id} className="py-2.5 flex items-center justify-between gap-2 text-xs">
                <div>
                  <span className="font-mono font-semibold text-[var(--sw-accent)]">{r.pattern}</span>
                  <span className="text-[var(--sw-text-muted)] mx-2">→</span>
                  <span className="font-medium">{r.category}</span>
                  <span className="text-[var(--sw-text-muted)] ml-2">({r.source}, {r.match_count} hits)</span>
                </div>
                <button onClick={() => handleDeleteRule(r.id)} className="text-[var(--sw-text-muted)] hover:text-red-600 p-1 cursor-pointer">
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </Modal>
    </Layout>
  );
}
