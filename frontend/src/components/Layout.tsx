import React, { useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  ArrowLeftRight,
  Upload,
  Repeat,
  LineChart,
  Wallet,
  PiggyBank,
  Sparkles,
  FileBarChart2,
  Settings,
  UserCircle2,
  LogOut,
  Moon,
  Sun,
  Menu,
  X,
  FlaskConical,
} from 'lucide-react';
import { BrandLogo } from './BrandLogo';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

const NAV_GROUPS = [
  {
    label: 'Overview',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/transactions', label: 'Transactions', icon: ArrowLeftRight },
      { to: '/import', label: 'CSV Import', icon: Upload },
      { to: '/subscriptions', label: 'Subscriptions', icon: Repeat },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      { to: '/analytics', label: 'Analytics & ML', icon: LineChart },
      { to: '/budgets', label: 'Budget Planner', icon: Wallet },
      { to: '/savings', label: 'Savings Tracker', icon: PiggyBank },
      { to: '/assistant', label: 'AI Assistant', icon: Sparkles },
      { to: '/reports', label: 'Reports', icon: FileBarChart2 },
    ],
  },
  {
    label: 'Account',
    items: [
      { to: '/profile', label: 'Profile', icon: UserCircle2 },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export function Layout({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const renderNavContent = () => (
    <div className="flex flex-col h-full">
      <div className="px-5 py-5 flex items-center justify-between border-b border-[var(--sw-border)]">
        <NavLink to="/dashboard" onClick={() => setMobileOpen(false)}>
          <BrandLogo />
        </NavLink>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1.5 rounded-lg hover:bg-[var(--sw-surface-muted)] cursor-pointer"
          aria-label="Close menu"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-3 mb-2 text-[10px] font-bold uppercase tracking-wider text-[var(--sw-text-muted)]">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-[#143d2b] text-white dark:bg-[#1e6b47] shadow-sm'
                        : 'text-[var(--sw-text-secondary)] hover:bg-[var(--sw-surface-muted)] hover:text-[var(--sw-text)]'
                    }`
                  }
                >
                  <Icon className="w-[18px] h-[18px] shrink-0" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="p-3 border-t border-[var(--sw-border)] space-y-2">
        {user?.is_demo_data_loaded && (
          <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-amber-500/12 border border-amber-500/25 text-amber-800 dark:text-amber-300 text-xs font-medium">
            <FlaskConical className="w-3.5 h-3.5 shrink-0" />
            <span>Demo data active</span>
          </div>
        )}
        <div className="flex items-center gap-2.5 px-3 py-2">
          <div className="w-8 h-8 rounded-full bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] font-bold text-xs flex items-center justify-center shrink-0">
            {(user?.full_name || 'U').charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="text-xs font-semibold truncate text-[var(--sw-text)]">{user?.full_name}</div>
            <div className="text-[11px] truncate text-[var(--sw-text-muted)]">{user?.email}</div>
          </div>
          <button
            onClick={handleLogout}
            title="Log out"
            className="p-1.5 rounded-lg text-[var(--sw-text-muted)] hover:text-red-600 hover:bg-red-500/10 cursor-pointer"
            aria-label="Log out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[var(--sw-bg)] text-[var(--sw-text)]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-[var(--sw-border)] bg-[var(--sw-surface)] sticky top-0 h-screen">
        {renderNavContent()}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-72 max-w-[82vw] bg-[var(--sw-surface)] h-full shadow-2xl z-10">
            {renderNavContent()}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 bg-[var(--sw-bg)]/85 backdrop-blur-md border-b border-[var(--sw-border)] px-4 sm:px-6 lg:px-8 py-4">
          <div className="max-w-7xl mx-auto flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <button
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded-xl border border-[var(--sw-border)] bg-[var(--sw-surface)] cursor-pointer"
                aria-label="Open menu"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div className="min-w-0">
                <h1 className="font-display text-xl sm:text-2xl font-bold truncate">{title}</h1>
                {subtitle && (
                  <p className="text-xs sm:text-sm text-[var(--sw-text-muted)] truncate mt-0.5">{subtitle}</p>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              {actions}
              <button
                onClick={toggleTheme}
                className="p-2.5 rounded-xl border border-[var(--sw-border)] bg-[var(--sw-surface)] hover:bg-[var(--sw-surface-muted)] cursor-pointer"
                aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
                title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
              >
                {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-[var(--sw-text-secondary)]" />}
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6">
          <div className="max-w-7xl mx-auto sw-fade-in">{children}</div>
        </main>
      </div>
    </div>
  );
}
