/**
 * Tiny primitive components shared across Social Manager pages.
 *  - PageHeader, PageContainer
 *  - KpiCard
 *  - PlatformBadge (matches PLATFORMS catalog)
 *  - StatusPill, EmptyState, LoadingState
 *
 * Built on top of Tailwind + Shadcn primitives — kept in one file
 * for easier reuse.
 */
import React from 'react';
import { PLATFORMS, STATUS_TONES } from '../constants/platforms';
import { Skeleton } from '../../components/ui/skeleton';
import { ArrowUp, ArrowDown, Inbox as InboxIcon } from 'lucide-react';

export const PageContainer = ({ children, className = '' }) => (
  <div className={`max-w-7xl mx-auto px-6 lg:px-8 py-6 ${className}`}>{children}</div>
);

export const PageHeader = ({ eyebrow, title, description, actions, children }) => (
  <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4 mb-6">
    <div className="min-w-0">
      {eyebrow && (
        <div className="text-[11px] font-semibold tracking-[0.18em] uppercase text-violet-600 mb-1.5">{eyebrow}</div>
      )}
      <h1 className="text-2xl md:text-3xl font-bold text-slate-900 tracking-tight">{title}</h1>
      {description && <p className="text-sm text-slate-500 mt-1.5 max-w-2xl">{description}</p>}
      {children}
    </div>
    {actions && <div className="flex items-center gap-2 shrink-0">{actions}</div>}
  </div>
);

export const KpiCard = ({ label, value, sub, deltaPct, icon: Icon, tone = 'violet', testId }) => {
  const trendUp = typeof deltaPct === 'number' && deltaPct >= 0;
  const trendIsZero = deltaPct === 0;
  const toneRing = {
    violet:   'from-violet-500/10 to-fuchsia-500/5 ring-violet-100',
    indigo:   'from-indigo-500/10 to-violet-500/5 ring-indigo-100',
    emerald:  'from-emerald-500/10 to-teal-500/5 ring-emerald-100',
    amber:    'from-amber-500/10 to-rose-500/5 ring-amber-100',
    rose:     'from-rose-500/10 to-pink-500/5 ring-rose-100',
    blue:     'from-blue-500/10 to-cyan-500/5 ring-blue-100',
  }[tone];

  return (
    <div
      data-testid={testId}
      className={`relative overflow-hidden rounded-2xl bg-white border border-slate-200 p-4 hover:shadow-md transition group`}
    >
      <div className={`absolute inset-0 bg-gradient-to-br ${toneRing} opacity-60 pointer-events-none`} />
      <div className="relative">
        <div className="flex items-center justify-between">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">{label}</div>
          {Icon && (
            <div className={`w-8 h-8 rounded-lg bg-white ring-1 ring-slate-200 flex items-center justify-center text-${tone}-600 shadow-sm`}>
              <Icon className="w-4 h-4" />
            </div>
          )}
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-2xl font-bold text-slate-900 tabular-nums tracking-tight">{value}</span>
          {sub && <span className="text-xs text-slate-500">{sub}</span>}
        </div>
        {typeof deltaPct === 'number' && (
          <div className="mt-1 flex items-center gap-1 text-xs">
            <span
              className={`inline-flex items-center gap-0.5 font-semibold ${
                trendIsZero ? 'text-slate-500' : trendUp ? 'text-emerald-600' : 'text-rose-600'
              }`}
            >
              {!trendIsZero && (trendUp ? <ArrowUp className="w-3 h-3" /> : <ArrowDown className="w-3 h-3" />)}
              {trendIsZero ? '—' : `${Math.abs(deltaPct).toFixed(1)}%`}
            </span>
            <span className="text-slate-400">vs last period</span>
          </div>
        )}
      </div>
    </div>
  );
};

export const PlatformBadge = ({ platform, size = 'sm', label }) => {
  const def = PLATFORMS[platform];
  if (!def) return null;
  const { color, Icon, name } = def;
  const dims = size === 'lg' ? 'w-8 h-8' : size === 'md' ? 'w-7 h-7' : 'w-5 h-5';
  const iconDims = size === 'lg' ? 'w-4 h-4' : size === 'md' ? 'w-3.5 h-3.5' : 'w-3 h-3';
  if (label) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-slate-600">
        <span
          className={`${dims} inline-flex items-center justify-center rounded-md text-white shadow-sm`}
          style={{ backgroundColor: color }}
          title={name}
        >
          <Icon className={iconDims} />
        </span>
        {name}
      </span>
    );
  }
  return (
    <span
      className={`${dims} inline-flex items-center justify-center rounded-md text-white shadow-sm`}
      style={{ backgroundColor: color }}
      title={name}
    >
      <Icon className={iconDims} />
    </span>
  );
};

export const PlatformBadgeStack = ({ platforms = [], max = 3 }) => {
  const shown = platforms.slice(0, max);
  const extra = platforms.length - shown.length;
  return (
    <div className="flex items-center -space-x-1.5">
      {shown.map((p) => (
        <div key={p} className="ring-2 ring-white rounded-md">
          <PlatformBadge platform={p} />
        </div>
      ))}
      {extra > 0 && (
        <span className="ring-2 ring-white w-5 h-5 inline-flex items-center justify-center rounded-md bg-slate-100 text-[10px] font-bold text-slate-600">
          +{extra}
        </span>
      )}
    </div>
  );
};

export const StatusPill = ({ status, label }) => {
  const tone = STATUS_TONES[status] || 'bg-slate-100 text-slate-600 border-slate-200';
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ${tone} capitalize`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-60" />
      {label || (status || '').replace(/_/g, ' ')}
    </span>
  );
};

export const EmptyState = ({ icon: Icon = InboxIcon, title, description, action }) => (
  <div className="border border-dashed border-slate-200 rounded-2xl py-16 px-6 text-center bg-white">
    <div className="w-12 h-12 mx-auto rounded-2xl bg-slate-100 flex items-center justify-center text-slate-400 mb-4">
      <Icon className="w-6 h-6" />
    </div>
    <h3 className="text-base font-semibold text-slate-900">{title}</h3>
    {description && <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const LoadingGrid = ({ rows = 3 }) => (
  <div className="space-y-3">
    {Array.from({ length: rows }).map((_, i) => (
      <Skeleton key={i} className="h-16 rounded-xl" />
    ))}
  </div>
);

export const LoadingKpis = ({ count = 4 }) => (
  <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
    {Array.from({ length: count }).map((_, i) => (
      <Skeleton key={i} className="h-24 rounded-2xl" />
    ))}
  </div>
);

export const SectionCard = ({ title, action, children, className = '' }) => (
  <div className={`bg-white rounded-2xl border border-slate-200 ${className}`}>
    {(title || action) && (
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
        {title && <h3 className="text-sm font-semibold text-slate-900">{title}</h3>}
        {action}
      </div>
    )}
    <div className="p-5">{children}</div>
  </div>
);

export const formatNumber = (n) => {
  if (typeof n !== 'number') return n;
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return n.toLocaleString();
};

export const formatCurrency = (n, currency = '₹') => {
  if (typeof n !== 'number') return n;
  return `${currency}${formatNumber(n)}`;
};
