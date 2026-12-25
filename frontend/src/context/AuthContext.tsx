import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest, getToken, setToken } from '../lib/api';
import { AuthResponse, User } from '../lib/types';
import { useTheme } from './ThemeContext';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (full_name: string, email: string, password: string, currency: string) => Promise<User>;
  logout: () => void;
  refreshUser: (syncTheme?: boolean) => Promise<User | null>;
  setUser: React.Dispatch<React.SetStateAction<User | null>>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const { setTheme } = useTheme();

  const refreshUser = useCallback(async (syncTheme = false) => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return null;
    }
    try {
      const me = await apiRequest<User>('/auth/me');
      setUser(me);
      if (syncTheme && (me.theme_preference === 'dark' || me.theme_preference === 'light')) {
        setTheme(me.theme_preference);
      }
      return me;
    } catch {
      setToken(null);
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, [setTheme]);

  useEffect(() => {
    refreshUser(true);
  }, [refreshUser]);

  useEffect(() => {
    const handleUnauth = () => {
      setUser(null);
    };
    window.addEventListener('spendwise:unauthorized', handleUnauth);
    return () => window.removeEventListener('spendwise:unauthorized', handleUnauth);
  }, []);

  const login = async (email: string, password: string) => {
    const res = await apiRequest<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    });
    setToken(res.access_token);
    setUser(res.user);
    if (res.user.theme_preference) setTheme(res.user.theme_preference);
    return res.user;
  };

  const register = async (full_name: string, email: string, password: string, currency: string) => {
    const res = await apiRequest<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ full_name, email, password, currency }),
    });
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
