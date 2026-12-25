import { Leaf } from 'lucide-react';

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div className="w-9 h-9 rounded-xl bg-[#143d2b] dark:bg-[#1e6b47] text-white flex items-center justify-center shadow-sm shrink-0">
        <Leaf className="w-5 h-5" strokeWidth={2.2} />
      </div>
      {!compact && (
        <div className="leading-none">
          <span className="font-display font-bold text-[17px] tracking-tight text-[var(--sw-text)]">
            SpendWise
          </span>
          <span className="ml-1.5 text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-[var(--sw-forest-soft)] text-[var(--sw-accent)]">
            AI
          </span>
        </div>
      )}
    </div>
  );
}
