import React, { createContext, useCallback, useContext, useState } from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

type ToastVariant = 'success' | 'error' | 'info';

interface ToastItem {
  id: number;
  message: string;
  variant: ToastVariant;
}

interface ToastContextValue {
  showToast: (message: string, variant?: ToastVariant) => void;
}

const ToastContext = createContext<ToastContextValue | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, variant: ToastVariant = 'info') => {
      const id = Date.now() + Math.floor(Math.random() * 1000);
      setToasts((prev) => [...prev.slice(-3), { id, message, variant }]);
      window.setTimeout(() => dismiss(id), 4200);
    },
    [dismiss]
  );

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-2.5 px-4 py-3 rounded-xl border shadow-lg text-sm font-medium sw-fade-in ${
              toast.variant === 'success'
                ? 'bg-emerald-950 text-emerald-50 border-emerald-800 dark:bg-emerald-900/95'
                : toast.variant === 'error'
                ? 'bg-red-950 text-red-50 border-red-800'
                : 'bg-[var(--sw-surface)] text-[var(--sw-text)] border-[var(--sw-border)]'
            }`}
          >
            {toast.variant === 'success' && <CheckCircle2 className="w-4 h-4 mt-0.5 text-emerald-400 shrink-0" />}
            {toast.variant === 'error' && <AlertCircle className="w-4 h-4 mt-0.5 text-red-400 shrink-0" />}
            {toast.variant === 'info' && <Info className="w-4 h-4 mt-0.5 text-[var(--sw-accent)] shrink-0" />}
            <span className="flex-1 leading-snug">{toast.message}</span>
            <button onClick={() => dismiss(toast.id)} className="opacity-70 hover:opacity-100 cursor-pointer" aria-label="Dismiss">
              <X className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
