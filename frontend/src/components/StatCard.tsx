import { LucideIcon, TrendingDown, TrendingUp } from 'lucide-react';

interface StatCardProps {
  label: string;
  value: string;
  sublabel?: string;
  icon: LucideIcon;
  trendPct?: number | null;
  invertTrendColor?: boolean;
  highlight?: boolean;
}

export function StatCard({
  label,
  value,
  sublabel,
  icon: Icon,
  trendPct,
  invertTrendColor = false,
  highlight = false,
}: StatCardProps) {
  const hasTrend = trendPct !== null && trendPct !== undefined && Number.isFinite(trendPct);
  const isUp = hasTrend && trendPct! > 0;
  const isGood = hasTrend ? (invertTrendColor ? !isUp : isUp) : true;

  return (
    <div
      className={`sw-card sw-card-hover p-5 flex flex-col justify-between ${
        highlight ? 'bg-[#143d2b] dark:bg-[#163a2a] text-white border-[#143d2b] dark:border-[#245940]' : ''
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-3">
        <span
          className={`text-xs font-semibold uppercase tracking-wide ${
            highlight ? 'text-emerald-200' : 'text-[var(--sw-text-muted)]'
          }`}
        >
          {label}
        </span>
        <div
          className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${
            highlight
              ? 'bg-white/15 text-emerald-100'
              : 'bg-[var(--sw-forest-soft)] text-[var(--sw-accent)]'
          }`}
        >
          <Icon className="w-[18px] h-[18px]" />
        </div>
      </div>

      <div className="font-display text-2xl font-bold tabular-nums tracking-tight">
        {value}
      </div>

      {(sublabel || hasTrend) && (
        <div className="mt-2.5 flex items-center gap-2 flex-wrap text-xs">
          {hasTrend && (
            <span
              className={`inline-flex items-center gap-1 font-semibold px-2 py-0.5 rounded-full tabular-nums ${
                highlight
                  ? 'bg-white/15 text-emerald-100'
                  : isGood
                  ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300'
                  : 'bg-red-500/12 text-red-700 dark:text-red-300'
              }`}
            >
              {isUp ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
              {isUp ? '+' : ''}
              {trendPct!.toFixed(1)}%
            </span>
          )}
          {sublabel && (
            <span className={highlight ? 'text-emerald-100/80' : 'text-[var(--sw-text-muted)]'}>
              {sublabel}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
