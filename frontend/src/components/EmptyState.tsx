import React from 'react';
import { LucideIcon } from 'lucide-react';

interface EmptyStateProps {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({ icon: Icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="sw-card flex flex-col items-center justify-center text-center py-14 px-6">
      <div className="w-12 h-12 rounded-2xl bg-[var(--sw-forest-soft)] text-[var(--sw-accent)] flex items-center justify-center mb-4">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="font-display text-base font-semibold text-[var(--sw-text)]">{title}</h3>
      <p className="text-sm text-[var(--sw-text-muted)] max-w-md mt-1.5 leading-relaxed">{description}</p>
      {action && <div className="mt-5 flex flex-wrap gap-2.5 justify-center">{action}</div>}
    </div>
  );
}
