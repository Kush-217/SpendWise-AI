import { useCallback, useEffect, useState } from 'react';
import { FileBarChart2, Download, FileText } from 'lucide-react';
import { Layout } from '../components/Layout';
import { LoadingState } from '../components/LoadingState';
import { apiDownload, apiRequest } from '../lib/api';
import { currentMonthStr, formatCurrency, formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

type ReportType = 'monthly' | 'annual' | 'category' | 'subscriptions' | 'income_vs_expense';

const REPORT_TYPES: Array<{ id: ReportType; label: string; desc: string }> = [
  { id: 'monthly', label: 'Monthly Report', desc: 'Income, expenses, categories & full ledger' },
  { id: 'annual', label: 'Annual Report', desc: '12-month summary & category share' },
  { id: 'category', label: 'Category-Wise', desc: 'Focused breakdown per spending category' },
  { id: 'subscriptions', label: 'Subscriptions', desc: 'Active/detected recurring cost inventory' },
  { id: 'income_vs_expense', label: 'Income vs Expenses', desc: 'Multi-month savings rate comparison' },
];

export function ReportsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const currency = user?.currency || 'INR';

  const [reportType, setReportType] = useState<ReportType>('monthly');
  const [month, setMonth] = useState(currentMonthStr());
  const [year, setYear] = useState(new Date().getFullYear());
  const [report, setReport] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState<'csv' | 'pdf' | null>(null);

  const buildQuery = useCallback(() => {
    const p = new URLSearchParams({ report_type: reportType });
    if (reportType === 'monthly' || reportType === 'category') p.set('month', month);
    if (reportType === 'annual') p.set('year', String(year));
    return p.toString();
  }, [reportType, month, year]);

  const fetchPreview = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiRequest(`/reports/preview?${buildQuery()}`);
      setReport(res);
    } catch (err: any) {
      showToast(err.message || 'Failed to generate report preview.', 'error');
    } finally {
      setLoading(false);
    }
  }, [buildQuery, showToast]);

  useEffect(() => {
    fetchPreview();
  }, [fetchPreview]);

  const handleExport = async (fmt: 'csv' | 'pdf') => {
    setDownloading(fmt);
    try {
      await apiDownload(`/reports/export/${fmt}?${buildQuery()}`, `spendwise-${reportType}.${fmt}`);
      showToast(`${fmt.toUpperCase()} report downloaded.`, 'success');
    } catch (err: any) {
      showToast(err.message || `Failed to export ${fmt.toUpperCase()}.`, 'error');
    } finally {
      setDownloading(null);
    }
  };

  return (
    <Layout
      title="Financial Reports"
      subtitle="Preview live database reports and export as formula-safe CSV or branded PDF"
      actions={
        <div className="flex gap-2">
          <button onClick={() => handleExport('csv')} disabled={downloading !== null} className="sw-btn-secondary text-xs">
            <Download className="w-4 h-4" />
            {downloading === 'csv' ? 'Exporting...' : 'CSV'}
          </button>
          <button onClick={() => handleExport('pdf')} disabled={downloading !== null} className="sw-btn-primary text-xs">
            <FileText className="w-4 h-4" />
            {downloading === 'pdf' ? 'Rendering...' : 'PDF Report'}
          </button>
        </div>
      }
    >
      <div className="grid lg:grid-cols-12 gap-5">
        {/* Report Selector */}
        <div className="lg:col-span-4 space-y-2.5">
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.id}
              onClick={() => setReportType(rt.id)}
              className={`w-full text-left sw-card p-4 cursor-pointer transition-all ${
                reportType === rt.id
                  ? 'border-[#143d2b] bg-[#143d2b] dark:bg-[#1e6b47] text-white'
                  : 'sw-card-hover'
              }`}
            >
              <div className="font-display text-sm font-bold flex items-center gap-2">
                <FileBarChart2 className="w-4 h-4" />
                {rt.label}
              </div>
              <p className={`text-xs mt-1 ${reportType === rt.id ? 'text-emerald-100' : 'text-[var(--sw-text-muted)]'}`}>
                {rt.desc}
              </p>
            </button>
          ))}

          {(reportType === 'monthly' || reportType === 'category') && (
            <div className="sw-card p-4">
              <label className="sw-label">Select Month</label>
              <input type="month" className="sw-input" value={month} onChange={(e) => setMonth(e.target.value)} />
            </div>
          )}
          {reportType === 'annual' && (
            <div className="sw-card p-4">
              <label className="sw-label">Select Year</label>
              <input type="number" min="2000" max="2100" className="sw-input" value={year} onChange={(e) => setYear(Number(e.target.value))} />
            </div>
          )}
        </div>

        {/* Live Report Preview */}
        <div className="lg:col-span-8">
          {loading ? (
            <LoadingState label="Generating report preview..." />
          ) : report ? (
            <div className="sw-card overflow-hidden">
              <div className="bg-[#143d2b] dark:bg-[#163a2a] text-white p-6">
                <div className="text-[11px] uppercase tracking-wider text-emerald-200 font-semibold">SpendWise AI Report Preview</div>
                <h2 className="font-display text-xl font-bold mt-1">{report.title}</h2>
                <p className="text-xs text-emerald-100/85 mt-1">Period: {report.period_label}</p>
              </div>

              <div className="p-6 space-y-6">
                {/* KPI grid */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  {Object.entries(report.summary || {}).slice(0, 4).map(([k, v]: [string, any]) => {
                    const isPct = k.includes('percentage') || k.includes('rate');
                    const isCount = k.includes('count') || k === 'months';
                    const isMoney = typeof v === 'number' && !isPct && !isCount;
                    return (
                      <div key={k} className="p-3 rounded-xl bg-[var(--sw-surface-muted)]/75 border border-[var(--sw-border)]">
                        <div className="text-[10px] uppercase tracking-wide text-[var(--sw-text-muted)] font-semibold">
                          {k.replace(/_/g, ' ')}
                        </div>
                        <div className="font-display text-base font-bold tabular-nums mt-1">
                          {v === null || v === undefined
                            ? '—'
                            : isMoney
                            ? formatCurrency(v, currency)
                            : isPct
                            ? `${Number(v).toFixed(1)}%`
                            : String(v)}
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Categories table */}
                {report.categories && report.categories.length > 0 && (
                  <div>
                    <h3 className="font-display text-sm font-semibold mb-2.5">Category Breakdown</h3>
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="text-left text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                            <th className="pb-2">Category</th>
                            <th className="pb-2 text-right">Amount</th>
                            <th className="pb-2 text-right">Share</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--sw-border)]">
                          {report.categories.map((c: any) => (
                            <tr key={c.category}>
                              <td className="py-2 font-medium">{c.category}</td>
                              <td className="py-2 text-right tabular-nums">{formatCurrency(c.amount, currency)}</td>
                              <td className="py-2 text-right tabular-nums">{c.percentage}%</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Annual / Income vs Expense series */}
                {(report.monthly_breakdown || report.series) && (
                  <div>
                    <h3 className="font-display text-sm font-semibold mb-2.5">Monthly Comparison</h3>
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs">
                        <thead>
                          <tr className="text-left text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                            <th className="pb-2">Month</th>
                            <th className="pb-2 text-right">Income</th>
                            <th className="pb-2 text-right">Expenses</th>
                            <th className="pb-2 text-right">Savings</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--sw-border)]">
                          {(report.monthly_breakdown || report.series).map((r: any) => (
                            <tr key={r.month}>
                              <td className="py-2 font-medium">{r.label || r.month}</td>
                              <td className="py-2 text-right tabular-nums text-emerald-700 dark:text-emerald-400">{formatCurrency(r.income, currency)}</td>
                              <td className="py-2 text-right tabular-nums">{formatCurrency(r.expenses, currency)}</td>
                              <td className="py-2 text-right tabular-nums font-semibold">{formatCurrency(r.savings, currency)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Subscriptions table */}
                {report.subscriptions && (
                  <div>
                    <h3 className="font-display text-sm font-semibold mb-2.5">Recurring Subscriptions</h3>
                    {report.subscriptions.length === 0 ? (
                      <p className="text-xs text-[var(--sw-text-muted)]">No subscriptions tracked yet.</p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-xs">
                          <thead>
                            <tr className="text-left text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                              <th className="pb-2">Name</th>
                              <th className="pb-2">Freq</th>
                              <th className="pb-2">Status</th>
                              <th className="pb-2 text-right">Amount</th>
                              <th className="pb-2 text-right">Annual Est.</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--sw-border)]">
                            {report.subscriptions.map((s: any, idx: number) => (
                              <tr key={idx}>
                                <td className="py-2 font-medium">{s.name}</td>
                                <td className="py-2 capitalize">{s.frequency}</td>
                                <td className="py-2 capitalize">{s.status}</td>
                                <td className="py-2 text-right tabular-nums">{formatCurrency(s.amount, currency)}</td>
                                <td className="py-2 text-right tabular-nums font-semibold">{formatCurrency(s.annual_cost, currency)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}

                {/* Transactions preview for monthly */}
                {report.transactions && (
                  <div>
                    <h3 className="font-display text-sm font-semibold mb-2.5">
                      Transactions ({report.transactions.length} total)
                    </h3>
                    {report.transactions.length === 0 ? (
                      <p className="text-xs text-[var(--sw-text-muted)]">No transactions recorded for this month.</p>
                    ) : (
                      <div className="overflow-x-auto max-h-64">
                        <table className="w-full text-xs">
                          <thead>
                            <tr className="text-left text-[var(--sw-text-muted)] border-b border-[var(--sw-border)]">
                              <th className="pb-2">Date</th>
                              <th className="pb-2">Merchant</th>
                              <th className="pb-2">Category</th>
                              <th className="pb-2 text-right">Amount</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[var(--sw-border)]">
                            {report.transactions.slice(0, 40).map((t: any, idx: number) => (
                              <tr key={idx}>
                                <td className="py-2 whitespace-nowrap text-[var(--sw-text-muted)]">{formatDate(t.date)}</td>
                                <td className="py-2 font-medium">{t.merchant}</td>
                                <td className="py-2">{t.category}</td>
                                <td className={`py-2 text-right tabular-nums font-semibold ${t.type === 'credit' ? 'text-emerald-700 dark:text-emerald-400' : ''}`}>
                                  {t.type === 'credit' ? '+' : '−'}{formatCurrency(t.amount, currency)}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </div>
      </div>
    </Layout>
  );
}
