import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Upload,
  FileSpreadsheet,
  CheckCircle2,
  AlertCircle,
  Copy,
  XCircle,
  RefreshCw,
  Download,
  ShieldCheck,
} from 'lucide-react';
import { Layout } from '../components/Layout';
import { apiRequest } from '../lib/api';
import { ColumnMapping, ImportHistoryItem, ImportPreviewResponse } from '../lib/types';
import { formatCurrency, formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

const MAPPING_FIELDS: Array<{ key: keyof ColumnMapping; label: string; required?: boolean }> = [
  { key: 'date', label: 'Transaction Date', required: true },
  { key: 'description', label: 'Description / Narration', required: true },
  { key: 'debit', label: 'Debit / Withdrawal' },
  { key: 'credit', label: 'Credit / Deposit' },
  { key: 'amount', label: 'Single Amount (optional)' },
  { key: 'type', label: 'Dr/Cr Indicator (optional)' },
  { key: 'balance', label: 'Closing Balance' },
  { key: 'reference', label: 'Reference / UTR No.' },
];

const SAMPLE_INDIAN_CSV = `Date,Narration,Chq./Ref.No.,Withdrawal Amt.,Deposit Amt.,Closing Balance
01/11/2026,NEFT CR-TECH CORP INDIA-SALARY,NEFT10021,,85000.00,145200.00
03/11/2026,UPI/LANDLORD/HOUSE RENT PAYMENT/OKHDFCBANK,UPI44012,21000.00,,124200.00
05/11/2026,UPI/NETFLIX.COM/MONTHLY SUBSCRIPTION/HDFC,UPI44019,649.00,,123551.00
08/11/2026,UPI/SWIGGY/DINNER ORDER/OKICICI,UPI44055,685.50,,122865.50
10/11/2026,ACH DR/ZERODHA COIN/MUTUAL FUND SIP,ACH90012,12000.00,,110865.50
14/11/2026,UPI/AIRTEL FIBER/BROADBAND BILL/PAYTM,UPI44110,1179.00,,109686.50
18/11/2026,POS/INDIAN OIL/FUEL/CARD XX1234,POS88101,2350.00,,107336.50
`;

export function CsvImportPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null);
  const [mapping, setMapping] = useState<ColumnMapping>({});
  const [skipDuplicates, setSkipDuplicates] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [remapping, setRemapping] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [resultSummary, setResultSummary] = useState<any | null>(null);
  const [history, setHistory] = useState<ImportHistoryItem[]>([]);

  const fetchHistory = useCallback(async () => {
    try {
      const list = await apiRequest<ImportHistoryItem[]>('/imports/history');
      setHistory(list);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    fetchHistory();
  }, [fetchHistory]);

  const handleUpload = async (file: File) => {
    setResultSummary(null);
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await apiRequest<ImportPreviewResponse>('/imports/preview', {
        method: 'POST',
        body: fd,
      });
      setPreview(res);
      setMapping(res.detected_mapping);
      showToast(`Parsed ${res.total_rows} rows from ${res.filename}. Review before confirming.`, 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to parse CSV file.', 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleFileInput = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleUpload(file);
    e.target.value = '';
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleUpload(file);
  };

  const handleApplyMapping = async () => {
    if (!preview) return;
    setRemapping(true);
    try {
      const res = await apiRequest<ImportPreviewResponse>(`/imports/${preview.import_id}/remap`, {
        method: 'POST',
        body: JSON.stringify({ mapping }),
      });
      setPreview(res);
      showToast('Column mapping updated and preview refreshed.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to remap columns.', 'error');
    } finally {
      setRemapping(false);
    }
  };

  const handleConfirm = async () => {
    if (!preview) return;
    setConfirming(true);
    try {
      const res = await apiRequest(`/imports/${preview.import_id}/confirm`, {
        method: 'POST',
        body: JSON.stringify({ mapping, skip_duplicates: skipDuplicates }),
      });
      setResultSummary(res);
      setPreview(null);
      showToast(`Imported ${res.imported_count} transaction(s)!`, 'success');
      fetchHistory();
    } catch (err: any) {
      showToast(err.message || 'Import confirmation failed.', 'error');
    } finally {
      setConfirming(false);
    }
  };

  const handleCancel = async () => {
    if (!preview) return;
    try {
      await apiRequest(`/imports/${preview.import_id}/cancel`, { method: 'POST' });
      setPreview(null);
      showToast('Import cancelled. No transactions were saved.', 'info');
      fetchHistory();
    } catch (err: any) {
      showToast(err.message || 'Failed to cancel import.', 'error');
    }
  };

  const downloadSample = () => {
    const blob = new Blob([SAMPLE_INDIAN_CSV], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'sample-hdfc-statement.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Layout
      title="Bank Statement CSV Import"
      subtitle="Upload CSV exports from HDFC, ICICI, SBI, Axis, Kotak, or any bank format"
      actions={
        <button onClick={downloadSample} className="sw-btn-secondary text-xs">
          <Download className="w-4 h-4" /> Sample CSV
        </button>
      }
    >
      {/* Post-import Summary */}
      {resultSummary && (
        <div className="sw-card p-5 mb-6 border-emerald-500/40 bg-emerald-500/8">
          <div className="flex items-start justify-between gap-4 flex-wrap">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="w-6 h-6 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <h2 className="font-display text-base font-bold">Import completed: {resultSummary.filename}</h2>
                <p className="text-xs text-[var(--sw-text-secondary)] mt-1">
                  <strong>{resultSummary.imported_count}</strong> imported ·{' '}
                  <strong>{resultSummary.duplicate_count}</strong> duplicates skipped ·{' '}
                  <strong>{resultSummary.error_count}</strong> row errors ·{' '}
                  <strong>{resultSummary.subscriptions_detected}</strong> recurring pattern(s) scanned ·{' '}
                  <strong>{resultSummary.anomalies_flagged}</strong> anomalies flagged.
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <Link to="/transactions" className="sw-btn-primary text-xs py-2">View Transactions</Link>
              <Link to="/dashboard" className="sw-btn-secondary text-xs py-2">Open Dashboard</Link>
            </div>
          </div>
        </div>
      )}

      {/* Upload Dropzone */}
      {!preview && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={handleDrop}
          className={`sw-card p-10 text-center border-2 border-dashed transition-colors ${
            dragActive ? 'border-[var(--sw-accent)] bg-[var(--sw-forest-soft)]' : 'border-[var(--sw-border)]'
          }`}
        >
          <div className="w-14 h-14 mx-auto rounded-2xl bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] flex items-center justify-center mb-4">
            <Upload className="w-7 h-7" />
          </div>
          <h2 className="font-display text-lg font-bold">
            {uploading ? 'Parsing bank statement...' : 'Drop your bank CSV statement here'}
          </h2>
          <p className="text-sm text-[var(--sw-text-muted)] max-w-lg mx-auto mt-1.5">
            Supports separate Debit/Credit or signed Amount columns, ₹ / commas, Indian DD/MM/YYYY dates, and metadata preamble rows.
          </p>
          <label className="sw-btn-primary mt-6 inline-flex cursor-pointer">
            <FileSpreadsheet className="w-4 h-4" />
            Choose CSV File
            <input type="file" accept=".csv,.txt,text/csv" className="hidden" onChange={handleFileInput} disabled={uploading} />
          </label>
          <div className="mt-5 inline-flex items-center gap-1.5 text-[11px] text-[var(--sw-text-muted)] block mx-auto">
            <ShieldCheck className="w-3.5 h-3.5 text-[var(--sw-accent)]" />
            Files are parsed safely as untrusted input. Never upload bank passwords or OTPs.
          </div>
        </div>
      )}

      {/* Preview & Column Mapping */}
      {preview && (
        <div className="space-y-5">
          {/* Summary header */}
          <div className="sw-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="font-display text-lg font-bold">{preview.filename}</h2>
                {preview.bank_label && (
                  <span className="text-xs px-2.5 py-0.5 rounded-full bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] font-semibold">
                    {preview.bank_label}
                  </span>
                )}
              </div>
              {preview.file_already_imported && (
                <p className="text-xs text-amber-700 dark:text-amber-300 mt-1 font-medium">
                  Heads up: this exact file hash was imported before — duplicates will be flagged automatically.
                </p>
              )}
              <div className="flex flex-wrap gap-4 mt-3 text-xs font-medium">
                <span className="text-emerald-700 dark:text-emerald-400 inline-flex items-center gap-1">
                  <CheckCircle2 className="w-4 h-4" /> {preview.valid_count} valid
                </span>
                <span className="text-amber-700 dark:text-amber-300 inline-flex items-center gap-1">
                  <Copy className="w-4 h-4" /> {preview.duplicate_count} duplicate(s)
                </span>
                <span className="text-red-700 dark:text-red-300 inline-flex items-center gap-1">
                  <AlertCircle className="w-4 h-4" /> {preview.error_count} error(s)
                </span>
                <span className="text-[var(--sw-text-muted)]">Total rows: {preview.total_rows}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <label className="text-xs inline-flex items-center gap-1.5 mr-2 cursor-pointer">
                <input type="checkbox" checked={skipDuplicates} onChange={(e) => setSkipDuplicates(e.target.checked)} />
                Skip duplicates
              </label>
              <button onClick={handleCancel} className="sw-btn-secondary text-xs">
                <XCircle className="w-4 h-4" /> Cancel
              </button>
              <button onClick={handleConfirm} disabled={confirming || preview.valid_count === 0 && skipDuplicates} className="sw-btn-primary text-xs">
                {confirming ? 'Importing...' : `Confirm Import (${skipDuplicates ? preview.valid_count : preview.valid_count + preview.duplicate_count})`}
              </button>
            </div>
          </div>

          {/* Column Mapping Controls */}
          <div className="sw-card p-5">
            <div className="flex items-center justify-between gap-3 mb-3">
              <div>
                <h3 className="font-display text-sm font-semibold">Column Mapping</h3>
                <p className="text-xs text-[var(--sw-text-muted)]">Adjust mappings if auto-detection missed a column, then refresh preview.</p>
              </div>
              <button onClick={handleApplyMapping} disabled={remapping} className="sw-btn-secondary text-xs py-1.5">
                <RefreshCw className={`w-3.5 h-3.5 ${remapping ? 'animate-spin' : ''}`} /> Re-parse preview
              </button>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {MAPPING_FIELDS.map((field) => (
                <div key={field.key}>
                  <label className="sw-label text-[11px]">
                    {field.label} {field.required && <span className="text-red-500">*</span>}
                  </label>
                  <select
                    className="sw-input py-1.5 text-xs"
                    value={mapping[field.key] || ''}
                    onChange={(e) => setMapping({ ...mapping, [field.key]: e.target.value || null })}
                  >
                    <option value="">— Not mapped —</option>
                    {preview.headers.map((h) => (
                      <option key={h} value={h}>{h}</option>
                    ))}
                  </select>
                </div>
              ))}
            </div>
          </div>

          {/* Errors Summary */}
          {preview.errors.length > 0 && (
            <div className="sw-card p-4 border-red-500/30 bg-red-500/6">
              <h3 className="text-xs font-bold uppercase tracking-wide text-red-700 dark:text-red-300 mb-2">
                Row Warnings / Errors ({preview.errors.length})
              </h3>
              <ul className="space-y-1 text-xs text-[var(--sw-text-secondary)] max-h-40 overflow-y-auto">
                {preview.errors.slice(0, 20).map((e, idx) => (
                  <li key={idx}>
                    <strong>Row {e.row_number}:</strong> {e.error} {e.raw ? `— "${e.raw}"` : ''}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Preview Table */}
          <div className="sw-card overflow-hidden">
            <div className="px-4 py-3 border-b border-[var(--sw-border)] text-xs font-semibold text-[var(--sw-text-muted)]">
              Preview (showing {preview.preview_rows.length} of {preview.total_rows} rows)
            </div>
            <div className="overflow-x-auto max-h-[460px]">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-[var(--sw-surface-muted)] z-10">
                  <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--sw-text-muted)]">
                    <th className="py-2.5 pl-4 pr-2">#</th>
                    <th className="py-2.5 pr-3">Status</th>
                    <th className="py-2.5 pr-3">Date</th>
                    <th className="py-2.5 pr-3">Merchant</th>
                    <th className="py-2.5 pr-3">Category</th>
                    <th className="py-2.5 pr-4 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--sw-border)]">
                  {preview.preview_rows.map((row) => (
                    <tr key={row.row_number} className={row.status === 'error' ? 'bg-red-500/6' : row.status === 'duplicate' ? 'bg-amber-500/6' : ''}>
                      <td className="py-2.5 pl-4 pr-2 text-[var(--sw-text-muted)]">{row.row_number}</td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">
                        <span
                          className={`px-2 py-0.5 rounded-full font-semibold text-[10px] ${
                            row.status === 'valid'
                              ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                              : row.status === 'duplicate'
                              ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                              : 'bg-red-500/15 text-red-700 dark:text-red-300'
                          }`}
                        >
                          {row.status}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">{row.txn_date || '—'}</td>
                      <td className="py-2.5 pr-3 max-w-xs">
                        <div className="font-semibold truncate">{row.merchant || '—'}</div>
                        <div className="text-[var(--sw-text-muted)] truncate">{row.error || row.raw_description}</div>
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap">{row.category}</td>
                      <td className={`py-2.5 pr-4 text-right font-semibold tabular-nums whitespace-nowrap ${row.txn_type === 'credit' ? 'text-emerald-700 dark:text-emerald-400' : ''}`}>
                        {row.amount !== null ? `${row.txn_type === 'credit' ? '+' : '−'}${formatCurrency(row.amount, currency)}` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Import History */}
      <div className="sw-card p-5 mt-6">
        <h3 className="font-display text-base font-semibold mb-3">Import History</h3>
        {history.length === 0 ? (
          <p className="text-xs text-[var(--sw-text-muted)] py-4">No CSV imports recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-[11px] uppercase tracking-wider text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                  <th className="pb-2.5 pr-3">File</th>
                  <th className="pb-2.5 pr-3">Format</th>
                  <th className="pb-2.5 pr-3">Status</th>
                  <th className="pb-2.5 pr-3 text-right">Imported</th>
                  <th className="pb-2.5 pr-3 text-right">Duplicates</th>
                  <th className="pb-2.5 pr-3 text-right">Errors</th>
                  <th className="pb-2.5 text-right">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--sw-border)]">
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="py-2.5 pr-3 font-medium">{h.filename}</td>
                    <td className="py-2.5 pr-3 text-[var(--sw-text-muted)]">{h.bank_label || 'CSV'}</td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold capitalize ${
                          h.status === 'completed'
                            ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                            : h.status === 'cancelled'
                            ? 'bg-slate-500/15 text-slate-600 dark:text-slate-300'
                            : 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                        }`}
                      >
                        {h.status}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{h.imported_count}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{h.duplicate_count}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{h.error_count}</td>
                    <td className="py-2.5 text-right text-[var(--sw-text-muted)] whitespace-nowrap">{formatDate(h.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </Layout>
  );
}
