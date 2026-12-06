import React, { useEffect, useState } from 'react';
import { RefreshCw, TrendingUp, TrendingDown, ArrowUpRight, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { FreshnessBadge } from '../components/FreshnessBadge';

interface OverviewPageProps {
  onSelectInstrument: (symbol: string) => void;
  onNavigate: (tab: string) => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ onSelectInstrument, onNavigate }) => {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await apiFetch('/markets/overview');
      setData(res);
    } catch (e: any) {
      setError(e.message || 'Failed to load market overview');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Market Overview</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Global indices, Indian benchmarks, crude oil, metals & FX — with honest source & freshness labels.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => onNavigate('paper')}
            className="px-3.5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
          >
            Open Paper Trading
          </button>
          <button
            onClick={load}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-200 dark:bg-slate-800 hover:bg-slate-300 dark:hover:bg-slate-700 text-xs font-medium"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-400 text-sm flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          {error}
        </div>
      )}

      {loading && !data ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-32 rounded-xl bg-slate-200 dark:bg-slate-900 animate-pulse" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {(data?.cards || []).map((c: any) => {
              const up = (c.pct_change || 0) >= 0;
              return (
                <button
                  key={c.symbol}
                  onClick={() => onSelectInstrument(c.symbol)}
                  className="text-left p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-sky-500/60 transition shadow-sm group"
                >
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span className="font-bold text-sm">{c.symbol}</span>
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500">
                          {c.exchange}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500 truncate max-w-[180px]">{c.name}</p>
                    </div>
                    <FreshnessBadge freshness={c.freshness} />
                  </div>

                  <div className="flex items-baseline justify-between mt-3">
                    <span className="text-xl font-bold font-mono">
                      {c.price !== null && c.price !== undefined
                        ? `${c.currency === 'INR' ? '₹' : '$'}${Number(c.price).toLocaleString()}`
                        : 'Unavailable'}
                    </span>
                    {c.pct_change !== null && c.pct_change !== undefined && (
                      <span className={`inline-flex items-center text-xs font-semibold ${up ? 'text-emerald-500' : 'text-rose-500'}`}>
                        {up ? <TrendingUp className="w-3.5 h-3.5 mr-1" /> : <TrendingDown className="w-3.5 h-3.5 mr-1" />}
                        {up ? '+' : ''}{c.pct_change}%
                      </span>
                    )}
                  </div>
                  <div className="mt-2 pt-2 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-[11px] text-slate-500">
                    <span>Source: {c.source}</span>
                    <span className="inline-flex items-center text-sky-500 opacity-0 group-hover:opacity-100 transition">
                      Analyze <ArrowUpRight className="w-3 h-3 ml-0.5" />
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h2 className="text-sm font-semibold mb-3 flex items-center gap-2 text-emerald-500">
                <TrendingUp className="w-4 h-4" /> Top Movers (Gainers)
              </h2>
              <div className="space-y-2">
                {(data?.gainers || []).map((g: any) => (
                  <div
                    key={g.symbol}
                    onClick={() => onSelectInstrument(g.symbol)}
                    className="flex items-center justify-between p-2.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                  >
                    <div>
                      <span className="font-semibold text-sm">{g.symbol}</span>
                      <span className="text-xs text-slate-500 ml-2">{g.name}</span>
                    </div>
                    <span className="text-sm font-mono font-semibold text-emerald-500">+{g.pct_change}%</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <h2 className="text-sm font-semibold mb-3 flex items-center gap-2 text-rose-500">
                <TrendingDown className="w-4 h-4" /> Top Movers (Losers)
              </h2>
              <div className="space-y-2">
                {(data?.losers || []).map((l: any) => (
                  <div
                    key={l.symbol}
                    onClick={() => onSelectInstrument(l.symbol)}
                    className="flex items-center justify-between p-2.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
                  >
                    <div>
                      <span className="font-semibold text-sm">{l.symbol}</span>
                      <span className="text-xs text-slate-500 ml-2">{l.name}</span>
                    </div>
                    <span className="text-sm font-mono font-semibold text-rose-500">{l.pct_change}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
