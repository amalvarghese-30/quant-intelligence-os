import React from 'react';

const STYLES: Record<string, string> = {
  live: 'bg-emerald-500/15 text-emerald-500 border-emerald-500/30',
  delayed: 'bg-amber-500/15 text-amber-500 border-amber-500/30',
  eod: 'bg-sky-500/15 text-sky-500 border-sky-500/30',
  historical: 'bg-indigo-500/15 text-indigo-400 border-indigo-500/30',
  stale: 'bg-orange-500/15 text-orange-500 border-orange-500/30',
  unavailable: 'bg-rose-500/15 text-rose-500 border-rose-500/30',
};

export const FreshnessBadge: React.FC<{ freshness?: string | null }> = ({ freshness }) => {
  const key = (freshness || 'unavailable').toLowerCase();
  const cls = STYLES[key] || STYLES.unavailable;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border uppercase tracking-wide ${cls}`}>
      {key}
    </span>
  );
};
