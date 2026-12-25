import { Link } from 'react-router-dom';
import {
  ArrowRight,
  FileSpreadsheet,
  Repeat,
  LineChart,
  Sparkles,
  ShieldCheck,
  FileBarChart2,
  Moon,
  Sun,
  CheckCircle2,
  Lock,
} from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { useTheme } from '../context/ThemeContext';
import { useAuth } from '../context/AuthContext';

const FEATURES = [
  {
    icon: FileSpreadsheet,
    title: 'Smart Bank CSV Import',
    desc: 'Supports HDFC, ICICI, SBI, Axis, Kotak, and custom CSV formats with auto column mapping, duplicate detection, and explicit error previews.',
  },
  {
    icon: Repeat,
    title: 'Subscription Detection',
    desc: 'Automatically clusters recurring weekly, monthly, quarterly, and yearly charges with confidence scoring — never cancels anything on its own.',
  },
  {
    icon: LineChart,
    title: 'Forecasting & Anomalies',
    desc: 'Ridge regression spending forecasts with uncertainty bands plus Isolation Forest & robust Z-score alerts to spot unusual charges.',
  },
  {
    icon: Sparkles,
    title: 'Context-Aware AI Assistant',
    desc: 'Optional Google Gemini Q&A using summarized metrics, redacted recent chat snippets, and top merchants/subscriptions — with an offline local fallback.',
  },
  {
    icon: FileBarChart2,
    title: 'Branded PDF & CSV Reports',
    desc: 'Generate monthly, annual, category-wise, subscription, and cashflow reports ready to download in formula-safe CSV or PDF.',
  },
  {
    icon: ShieldCheck,
    title: 'Privacy-First Security',
    desc: 'Bcrypt hashing, JWT auth, strict per-user data isolation, rate limits, and zero bank passwords or OTPs ever requested.',
  },
];

export function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-[var(--sw-bg)] text-[var(--sw-text)]">
      {/* Top Header */}
      <header className="sticky top-0 z-30 border-b border-[var(--sw-border)] bg-[var(--sw-bg)]/90 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-5 h-16 flex items-center justify-between gap-4">
          <Link to="/">
            <BrandLogo />
          </Link>
          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-[var(--sw-border)] bg-[var(--sw-surface)] hover:bg-[var(--sw-surface-muted)] cursor-pointer"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
            {user ? (
              <Link to="/dashboard" className="sw-btn-primary">
                Open Dashboard <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="sw-btn-secondary hidden sm:inline-flex">
                  Log in
                </Link>
                <Link to="/register" className="sw-btn-primary">
                  Get started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-6xl mx-auto px-5 pt-14 pb-16 lg:pt-20 lg:pb-24 grid lg:grid-cols-12 gap-12 items-center">
        <div className="lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] text-xs font-semibold">
            <Lock className="w-3.5 h-3.5" />
            Private personal finance — zero bank credentials required
          </div>

          <h1 className="font-display text-4xl sm:text-5xl lg:text-[54px] font-extrabold leading-[1.08] tracking-tight">
            Know where every rupee goes,{' '}
            <span className="text-[#143d2b] dark:text-emerald-400">before the month ends.</span>
          </h1>

          <p className="text-base sm:text-lg text-[var(--sw-text-secondary)] max-w-xl leading-relaxed">
            SpendWise AI turns messy bank CSV statements into clean categories, recurring subscription alerts,
            statistical forecasts, anomaly detection, and grounded Gemini insights.
          </p>

          <div className="flex flex-wrap gap-3 pt-1">
            <Link to={user ? '/dashboard' : '/register'} className="sw-btn-primary px-6 py-3 text-[15px]">
              {user ? 'Go to Dashboard' : 'Create free account'}
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/login" className="sw-btn-secondary px-6 py-3 text-[15px]">
              Sign in
            </Link>
          </div>

          <div className="pt-3 flex flex-wrap gap-x-6 gap-y-2 text-xs font-medium text-[var(--sw-text-muted)]">
            <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-[var(--sw-accent)]" /> Indian bank CSV ready</span>
            <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-[var(--sw-accent)]" /> Real DB-backed calculations</span>
            <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4 text-[var(--sw-accent)]" /> Optional Gemini AI</span>
          </div>
        </div>

        {/* Clean Architectural Workflow Preview Card (No fake balance numbers) */}
        <div className="lg:col-span-5">
          <div className="sw-card p-6 sm:p-7 space-y-5 border-2 border-[#143d2b]/10 dark:border-emerald-500/20">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-[var(--sw-accent)]">
                How SpendWise AI works
              </span>
              <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-[var(--sw-surface-muted)] text-[var(--sw-text-muted)]">
                4-step pipeline
              </span>
            </div>

            <div className="space-y-3.5">
              {[
                { step: '01', title: 'Upload CSV Statement', detail: 'Auto-detects columns, skips preamble lines, parses INR/dates.' },
                { step: '02', title: 'Clean & Categorize', detail: 'Extracts merchants, deduplicates via SHA-256, applies rules + ML.' },
                { step: '03', title: 'Detect Subscriptions & Outliers', detail: 'Identifies recurring cycles and flags statistical spikes.' },
                { step: '04', title: 'Plan, Forecast & Export', detail: 'Track budgets, goals, AI Q&A, and download PDF/CSV reports.' },
              ].map((item) => (
                <div
                  key={item.step}
                  className="flex items-start gap-3.5 p-3.5 rounded-xl bg-[var(--sw-surface-muted)]/75 border border-[var(--sw-border)]"
                >
                  <div className="w-8 h-8 rounded-lg bg-[#143d2b] dark:bg-[#1e6b47] text-white text-xs font-bold flex items-center justify-center shrink-0">
                    {item.step}
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-[var(--sw-text)]">{item.title}</div>
                    <div className="text-xs text-[var(--sw-text-muted)] mt-0.5 leading-relaxed">{item.detail}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-[var(--sw-border)] flex items-center justify-between text-xs text-[var(--sw-text-muted)]">
              <span>No fake stats shown</span>
              <span className="font-semibold text-[var(--sw-accent)]">Optional Demo Mode inside app</span>
            </div>
          </div>
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="border-t border-[var(--sw-border)] bg-[var(--sw-surface)]/55 py-16">
        <div className="max-w-6xl mx-auto px-5">
          <div className="max-w-2xl mb-10">
            <h2 className="font-display text-2xl sm:text-3xl font-bold">
              Built like a real fintech platform
            </h2>
            <p className="text-sm sm:text-base text-[var(--sw-text-secondary)] mt-2">
              Every number is calculated live from your stored database records with SQLAlchemy, Pandas, NumPy, and Scikit-learn.
            </p>
          </div>
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {FEATURES.map(({ icon: Icon, title, desc }) => (
              <div key={title} className="sw-card sw-card-hover p-6">
                <div className="w-10 h-10 rounded-xl bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="font-display text-base font-semibold">{title}</h3>
                <p className="text-sm text-[var(--sw-text-secondary)] mt-1.5 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--sw-border)] py-8 px-5">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[var(--sw-text-muted)]">
          <BrandLogo compact />
          <span>SpendWise AI — Local-first personal finance & subscription intelligence.</span>
          <div className="flex gap-4">
            <Link to="/login" className="hover:text-[var(--sw-text)]">Login</Link>
            <Link to="/register" className="hover:text-[var(--sw-text)]">Register</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
