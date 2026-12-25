import React from 'react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { App } from '../App';
import { ThemeProvider } from '../context/ThemeContext';
import { ToastProvider } from '../context/ToastContext';
import { AuthProvider } from '../context/AuthContext';
import { formatCurrency, formatDate, formatPercent } from '../lib/format';

function renderAt(initialRoute = '/') {
  return render(
    <MemoryRouter initialEntries={[initialRoute]}>
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <App />
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </MemoryRouter>
  );
}

describe('SpendWise AI frontend critical workflows', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.className = '';
    vi.restoreAllMocks();
  });

  it('formats currency, percentages, and dates accurately', () => {
    expect(formatCurrency(125000, 'INR')).toContain('1,25,000');
    expect(formatPercent(14.25, true)).toBe('+14.3%');
    expect(formatPercent(null)).toBe('—');
    expect(formatDate('2026-11-05')).toContain('2026');
  });

  it('renders Landing Page with navigation and working theme toggle', () => {
    renderAt('/');
    expect(screen.getByText(/Know where every rupee goes/i)).toBeInTheDocument();
    const toggle = screen.getByRole('button', { name: /Toggle theme/i });
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains('dark')).toBe(true);
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains('dark')).toBe(false);
  });

  it('redirects unauthenticated access on /dashboard to /login', async () => {
    renderAt('/dashboard');
    await waitFor(() => {
      expect(screen.getByText(/Sign in to your account/i)).toBeInTheDocument();
    });
  });

  it('validates registration password strength and mismatch client-side', async () => {
    renderAt('/register');
    fireEvent.change(screen.getByLabelText(/Full name/i), { target: { value: 'Aarav Sharma' } });
    fireEvent.change(screen.getByLabelText(/Email address/i), { target: { value: 'aarav@example.com' } });
    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: 'onlyletters' } });
    fireEvent.change(screen.getByLabelText(/Confirm password/i), { target: { value: 'onlyletters' } });
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }));

    await waitFor(() => {
      expect(screen.getByText(/must contain at least one letter and one number/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/^Password$/i), { target: { value: 'StrongPass1' } });
    fireEvent.change(screen.getByLabelText(/Confirm password/i), { target: { value: 'Mismatch2' } });
    fireEvent.click(screen.getByRole('button', { name: /Create account/i }));
    await waitFor(() => {
      expect(screen.getByText(/Passwords do not match/i)).toBeInTheDocument();
    });
  });

  it('displays server error message when login returns HTTP 401', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Invalid email or password.' }), {
        status: 401,
        headers: { 'Content-Type': 'application/json' },
      })
    );
    renderAt('/login');
    fireEvent.change(screen.getByLabelText(/Email address/i), { target: { value: 'bad@example.com' } });
    fireEvent.change(screen.getByLabelText(/Password/i), { target: { value: 'wrongpass' } });
    fireEvent.click(screen.getByRole('button', { name: /Sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/Invalid email or password/i)).toBeInTheDocument();
    });
  });

  it('lazy-loads authenticated routes cleanly under Suspense', async () => {
    localStorage.setItem('spendwise_access_token', 'valid-mock-token');
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: 'u1',
          email: 'aarav@example.com',
          full_name: 'Aarav Sharma',
          currency: 'INR',
          monthly_income_target: null,
          theme_preference: 'light',
          ai_insights_enabled: true,
          budget_alert_threshold: 80,
          email_notifications: true,
          timezone: 'Asia/Kolkata',
          phone: null,
          occupation: null,
          bio: null,
          is_demo_data_loaded: false,
          created_at: '2026-11-01T00:00:00Z',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } }
      )
    );
    renderAt('/settings');
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /User Settings/i })).toBeInTheDocument();
    });
  });
});
