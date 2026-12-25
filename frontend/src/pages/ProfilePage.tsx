import React, { useState } from 'react';
import { Save, KeyRound } from 'lucide-react';
import { Layout } from '../components/Layout';
import { apiRequest } from '../lib/api';
import { User } from '../lib/types';
import { formatDate } from '../lib/format';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [occupation, setOccupation] = useState(user?.occupation || '');
  const [incomeTarget, setIncomeTarget] = useState(
    user?.monthly_income_target !== null && user?.monthly_income_target !== undefined
      ? String(user.monthly_income_target)
      : ''
  );
  const [bio, setBio] = useState(user?.bio || '');
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [savingPassword, setSavingPassword] = useState(false);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const updated = await apiRequest<User>('/auth/profile', {
        method: 'PUT',
        body: JSON.stringify({
          full_name: fullName.trim(),
          phone: phone.trim() || null,
          occupation: occupation.trim() || null,
          monthly_income_target: incomeTarget ? Number(incomeTarget) : null,
          bio: bio.trim() || null,
        }),
      });
      setUser(updated);
      showToast('Profile updated.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Could not update profile.', 'error');
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      showToast('New passwords do not match.', 'error');
      return;
    }
    setSavingPassword(true);
    try {
      await apiRequest('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      showToast('Password updated successfully.', 'success');
    } catch (err: any) {
      showToast(err.message || 'Password update failed.', 'error');
    } finally {
      setSavingPassword(false);
    }
  };

  return (
    <Layout title="Profile Management" subtitle="Manage your personal information and account security">
      <div className="max-w-3xl space-y-6">
        <div className="sw-card p-6 flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-[#143d2b] dark:bg-[#1e6b47] text-white font-display text-2xl font-bold flex items-center justify-center shrink-0">
            {(user?.full_name || 'U').charAt(0).toUpperCase()}
          </div>
          <div>
            <h2 className="font-display text-lg font-bold">{user?.full_name}</h2>
            <p className="text-sm text-[var(--sw-text-muted)]">{user?.email}</p>
            <p className="text-xs text-[var(--sw-text-muted)] mt-1">
              Member since {formatDate(user?.created_at)}
            </p>
          </div>
        </div>

        <form onSubmit={handleSaveProfile} className="sw-card p-6 space-y-4">
          <h3 className="font-display text-base font-semibold">Personal Details</h3>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="sw-label">Full name</label>
              <input type="text" required minLength={2} className="sw-input" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="sw-label">Phone (optional)</label>
              <input type="text" className="sw-input" placeholder="+91 ..." value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="sw-label">Occupation</label>
              <input type="text" className="sw-input" placeholder="Software Engineer" value={occupation} onChange={(e) => setOccupation(e.target.value)} />
            </div>
            <div>
              <label className="sw-label">Monthly Income Target ({user?.currency || 'INR'})</label>
              <input type="number" min="0" step="0.01" className="sw-input" value={incomeTarget} onChange={(e) => setIncomeTarget(e.target.value)} />
            </div>
          </div>
          <div>
            <label className="sw-label">Short Bio / Financial Goal Note</label>
            <textarea className="sw-input" rows={3} value={bio} onChange={(e) => setBio(e.target.value)} />
          </div>
          <div className="flex justify-end">
            <button type="submit" disabled={savingProfile} className="sw-btn-primary">
              <Save className="w-4 h-4" />
              {savingProfile ? 'Saving...' : 'Save Profile'}
            </button>
          </div>
        </form>

        <form onSubmit={handlePasswordChange} className="sw-card p-6 space-y-4">
          <div className="flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-[var(--sw-accent)]" />
            <h3 className="font-display text-base font-semibold">Change Password</h3>
          </div>
          <div>
            <label className="sw-label">Current Password</label>
            <input type="password" required className="sw-input" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} />
          </div>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="sw-label">New Password</label>
              <input type="password" required minLength={8} className="sw-input" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <div>
              <label className="sw-label">Confirm New Password</label>
              <input type="password" required className="sw-input" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
            </div>
          </div>
          <div className="flex justify-end">
            <button type="submit" disabled={savingPassword} className="sw-btn-secondary">
              {savingPassword ? 'Updating...' : 'Update Password'}
            </button>
          </div>
        </form>
      </div>
    </Layout>
  );
}
