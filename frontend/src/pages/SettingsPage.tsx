import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FlaskConical, Trash2, Save, ShieldAlert } from 'lucide-react';
import { Layout } from '../components/Layout';
import { apiRequest } from '../lib/api';
import { User } from '../lib/types';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';

export function SettingsPage() {
  const { user, setUser, refreshUser, logout } = useAuth();
  const { setTheme } = useTheme();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [currency, setCurrency] = useState(user?.currency || 'INR');
  const [themePref, setThemePref] = useState<'light' | 'dark'>(user?.theme_preference || 'light');
  const [aiEnabled, setAiEnabled] = useState(user?.ai_insights_enabled ?? true);
  const [threshold, setThreshold] = useState(user?.budget_alert_threshold ?? 80);
  const [emailNotif, setEmailNotif] = useState(user?.email_notifications ?? true);
  const [timezone, setTimezone] = useState(user?.timezone || 'Asia/Kolkata');
  const [saving, setSaving] = useState(false);
  const [busy, setBusy] = useState(false);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await apiRequest<User>('/auth/settings', {
        method: 'PUT',
        body: JSON.stringify({
          currency,
          theme_preference: themePref,
          ai_insights_enabled: aiEnabled,
          budget_alert_threshold: Number(threshold),
          email_notifications: emailNotif,
          timezone,
        }),
      });
      setUser(updated);
      setTheme(themePref);
      showToast('Settings saved successfully.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to save settings.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleLoadDemo = async () => {
    setBusy(true);
    try {
      await apiRequest('/auth/demo/load', { method: 'POST' });
      await refreshUser();
      showToast('Clearly labelled Demo Mode data loaded.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to load demo data.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleClearDemo = async () => {
    setBusy(true);
    try {
      await apiRequest('/auth/demo/clear', { method: 'POST' });
      await refreshUser();
      showToast('Demo data removed. Your imported records remain intact.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Failed to clear demo data.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleResetData = async () => {
    if (!window.confirm('Permanently delete ALL your transactions, budgets, subscriptions, goals, rules, and chat history?')) return;
    setBusy(true);
    try {
      await apiRequest('/auth/data/reset', { method: 'POST' });
      await refreshUser();
      showToast('All financial data deleted.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Reset failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm('This permanently deletes your SpendWise AI account and all data. Continue?')) return;
    setBusy(true);
    try {
      await apiRequest('/auth/account', { method: 'DELETE' });
      logout();
      showToast('Account deleted.', 'info');
      navigate('/');
    } catch (err: any) {
      showToast(err.message || 'Account deletion failed.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Layout title="User Settings" subtitle="Customize currency, appearance, AI privacy, alerts, and data controls">
      <div className="max-w-3xl space-y-6">
        <form onSubmit={handleSave} className="sw-card p-6 space-y-5">
          <h2 className="font-display text-base font-semibold">Preferences</h2>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="sw-label">Display Currency</label>
              <select className="sw-input" value={currency} onChange={(e) => setCurrency(e.target.value as User['currency'])}>
                <option value="INR">INR (₹) — Indian Rupee</option>
                <option value="USD">USD ($) — US Dollar</option>
                <option value="EUR">EUR (€) — Euro</option>
                <option value="GBP">GBP (£) — British Pound</option>
              </select>
            </div>
            <div>
              <label className="sw-label">Theme</label>
              <select
                className="sw-input"
                value={themePref}
                onChange={(e) => {
                  const next = e.target.value as 'light' | 'dark';
                  setThemePref(next);
                  setTheme(next);
                }}
              >
                <option value="light">Light (Crisp Forest & White)</option>
                <option value="dark">Dark (Midnight Forest)</option>
              </select>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="sw-label">Default Budget Alert Threshold ({threshold}%)</label>
              <input
                type="range"
                min={10}
                max={100}
                step={5}
                className="w-full accent-[#143d2b]"
                value={threshold}
                onChange={(e) => setThreshold(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="sw-label">Timezone</label>
              <input type="text" className="sw-input" value={timezone} onChange={(e) => setTimezone(e.target.value)} />
            </div>
          </div>

          <div className="space-y-3 pt-1">
            <label className="flex items-start gap-3 cursor-pointer">
              <input type="checkbox" className="mt-1" checked={aiEnabled} onChange={(e) => setAiEnabled(e.target.checked)} />
              <div>
                <div className="text-sm font-medium">Enable AI Financial Assistant</div>
                <div className="text-xs text-[var(--sw-text-muted)]">Turn off to keep the assistant fully disabled. The rest of SpendWise AI continues working normally.</div>
              </div>
            </label>
            <label className="flex items-start gap-3 cursor-pointer">
              <input type="checkbox" className="mt-1" checked={emailNotif} onChange={(e) => setEmailNotif(e.target.checked)} />
              <div>
                <div className="text-sm font-medium">Budget & Subscription Alert Preferences</div>
                <div className="text-xs text-[var(--sw-text-muted)]">Store notification preference for future outbound alerts.</div>
              </div>
            </label>
          </div>

          <div className="pt-2 flex justify-end">
            <button type="submit" disabled={saving} className="sw-btn-primary">
              <Save className="w-4 h-4" />
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>
        </form>

        {/* Demo Mode Controls */}
        <div className="sw-card p-6 space-y-3">
          <div className="flex items-center gap-2">
            <FlaskConical className="w-5 h-5 text-amber-600 dark:text-amber-400" />
            <h2 className="font-display text-base font-semibold">Demo Mode (Sample Data)</h2>
          </div>
          <p className="text-xs text-[var(--sw-text-secondary)] leading-relaxed">
            Load 6 months of realistic Indian personal finance sample data (tagged clearly as Demo) to explore charts, subscription detection, ML forecasts, and PDF reports. Clearing demo data never touches your real imported transactions.
          </p>
          <div className="flex flex-wrap gap-2 pt-1">
            {!user?.is_demo_data_loaded ? (
              <button onClick={handleLoadDemo} disabled={busy} className="sw-btn-secondary">
                <FlaskConical className="w-4 h-4" /> Load Demo Data
              </button>
            ) : (
              <button onClick={handleClearDemo} disabled={busy} className="sw-btn-secondary">
                <Trash2 className="w-4 h-4" /> Remove Demo Data
              </button>
            )}
          </div>
        </div>

        {/* Danger Zone */}
        <div className="sw-card p-6 border-red-500/30 space-y-4">
          <div className="flex items-center gap-2 text-red-700 dark:text-red-400">
            <ShieldAlert className="w-5 h-5" />
            <h2 className="font-display text-base font-semibold">Data Deletion & Danger Zone</h2>
          </div>
          <div className="flex flex-wrap gap-3">
            <button onClick={handleResetData} disabled={busy} className="sw-btn-secondary border-red-500/40 text-red-700 dark:text-red-300">
              Delete All Financial Records
            </button>
            <button onClick={handleDeleteAccount} disabled={busy} className="sw-btn-danger">
              <Trash2 className="w-4 h-4" /> Delete Account Permanently
            </button>
          </div>
        </div>
      </div>
    </Layout>
  );
}
