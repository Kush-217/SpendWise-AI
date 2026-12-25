import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Lock, Mail } from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const from = (location.state as { from?: string } | null)?.from || '/dashboard';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      showToast('Welcome back to SpendWise AI.', 'success');
      navigate(from, { replace: true });
    } catch (err: any) {
      setError(err.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[var(--sw-bg)] p-5">
      <div className="w-full max-w-md space-y-6 sw-fade-in">
        <div className="text-center space-y-2">
          <Link to="/" className="inline-flex justify-center">
            <BrandLogo />
          </Link>
          <h1 className="font-display text-2xl font-bold pt-2">Sign in to your account</h1>
          <p className="text-sm text-[var(--sw-text-muted)]">Access your private expense tracker and AI insights.</p>
        </div>

        <form onSubmit={handleSubmit} className="sw-card p-6 sm:p-7 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/25 text-red-700 dark:text-red-300 text-xs font-medium">
              {error}
            </div>
          )}

          <div>
            <label className="sw-label" htmlFor="login-email">Email address</label>
            <div className="relative">
              <Mail className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
              <input
                id="login-email"
                type="email"
                required
                autoComplete="email"
                className="sw-input pl-9"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="sw-label" htmlFor="login-password">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
              <input
                id="login-password"
                type="password"
                required
                autoComplete="current-password"
                className="sw-input pl-9"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="sw-btn-primary w-full py-2.5">
            {submitting ? 'Signing in...' : 'Sign in'}
            {!submitting && <ArrowRight className="w-4 h-4" />}
          </button>

          <p className="text-center text-xs text-[var(--sw-text-muted)] pt-2">
            New to SpendWise AI?{' '}
            <Link to="/register" className="font-semibold text-[var(--sw-accent)] hover:underline">
              Create an account
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
