import { Loader2 } from 'lucide-react';

export function LoadingState({ label = 'Loading financial data...' }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center py-14 text-[var(--sw-text-muted)]">
      <Loader2 className="w-7 h-7 animate-spin text-[var(--sw-accent)] mb-3" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}
