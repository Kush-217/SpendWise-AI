import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Lock, Mail, User } from 'lucide-react';
import { BrandLogo } from '../components/BrandLogo';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export function RegisterPage() {
  const { register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [currency, setCurrency] = useState('INR');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (!/[a-zA-Z]/.test(password) || !/\d/.test(password)) {
      setError('Password must contain at least one letter and one number.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      await register(fullName.trim(), email.trim(), password, currency);
      showToast('Account created! Welcome to SpendWise AI.', 'success');
      navigate('/dashboard', { replace: true });
    } catch (err: any) {
      setError(err.message || 'Registration failed. Please try again.');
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
          <h1 className="font-display text-2xl font-bold pt-2">Create your SpendWise account</h1>
          <p className="text-sm text-[var(--sw-text-muted)]">Your financial records stay isolated and private to your account.</p>
        </div>

        <form onSubmit={handleSubmit} className="sw-card p-6 sm:p-7 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/25 text-red-700 dark:text-red-300 text-xs font-medium">
              {error}
            </div>
          )}

          <div>
            <label className="sw-label" htmlFor="reg-name">Full name</label>
            <div className="relative">
              <User className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
              <input
                id="reg-name"
                type="text"
                required
                minLength={2}
                className="sw-input pl-9"
                placeholder="Aarav Sharma"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
          </div>

          <div>
            <label className="sw-label" htmlFor="reg-email">Email address</label>
            <div className="relative">
              <Mail className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
              <input
                id="reg-email"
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
            <label className="sw-label" htmlFor="reg-currency">Primary currency</label>
            <select
              id="reg-currency"
              className="sw-input"
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
            >
              <option value="INR">INR (₹) — Indian Rupee</option>
              <option value="USD">USD ($) — US Dollar</option>
              <option value="EUR">EUR (€) — Euro</option>
              <option value="GBP">GBP (£) — British Pound</option>
            </select>
          </div>

          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <label className="sw-label" htmlFor="reg-password">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-[var(--sw-text-muted)]" />
                <input
                  id="reg-password"
                  type="password"
                  required
                  minLength={8}
                  className="sw-input pl-9"
                  placeholder="Min 8 chars"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
            </div>
            <div>
              <label className="sw-label" htmlFor="reg-confirm">Confirm password</label>
              <input
                id="reg-confirm"
                type="password"
                required
                className="sw-input"
                placeholder="Repeat password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
              />
            </div>
          </div>

          <p className="text-[11px] text-[var(--sw-text-muted)]">
            Must be at least 8 characters and include a letter and a number. We never ask for bank passwords or OTPs.
          </p>

          <button type="submit" disabled={submitting} className="sw-btn-primary w-full py-2.5">
            {submitting ? 'Creating account...' : 'Create account'}
            {!submitting && <ArrowRight className="w-4 h-4" />}
          </button>

          <p className="text-center text-xs text-[var(--sw-text-muted)] pt-2">
            Already have an account?{' '}
            <Link to="/login" className="font-semibold text-[var(--sw-accent)] hover:underline">
              Sign in
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}
