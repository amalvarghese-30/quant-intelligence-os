import React, { useEffect, useState } from 'react';
import { Settings, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { FreshnessBadge } from '../components/FreshnessBadge';

interface SettingsPageProps {
  theme: 'dark' | 'light';
  onToggleTheme: () => void;
  uiMode: 'beginner' | 'advanced';
  onToggleUiMode: () => void;
}

export const SettingsPage: React.FC<SettingsPageProps> = ({ theme, onToggleTheme, uiMode, onToggleUiMode }) => {
  const [providers, setProviders] = useState<any[]>([]);
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    apiFetch('/markets/providers').then((r) => setProviders(r.providers || [])).catch(() => {});
    apiFetch('/health').then(setHealth).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Settings className="w-6 h-6 text-slate-400" /> Platform Settings & Data Provider Registry
        </h1>
        <p className="text-sm text-slate-500">
          Zero-cost licensing compliance, paper-trading isolation status, and UI preferences.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold">Interface Preferences</h2>
          <div className="flex items-center justify-between text-sm">
            <span>Color Theme</span>
            <button onClick={onToggleTheme} className="px-3 py-1.5 rounded-lg bg-slate-200 dark:bg-slate-800 text-xs font-semibold">
              {theme === 'dark' ? 'Switch to Light' : 'Switch to Dark'}
            </button>
          </div>
          <div className="flex items-center justify-between text-sm">
            <span>Experience Mode</span>
            <button onClick={onToggleUiMode} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold uppercase">
              {uiMode} Mode
            </button>
          </div>
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-2">
          <h2 className="text-base font-bold flex items-center gap-2 text-emerald-500">
            <ShieldCheck className="w-4 h-4" /> Strict Execution Isolation
          </h2>
          <div className="text-xs space-y-1 text-slate-400">
            <div>TRADING_MODE: <strong className="text-emerald-400 font-mono">{health?.trading_mode || 'paper'}</strong></div>
            <div>LIVE_TRADING_ENABLED: <strong className="text-emerald-400 font-mono">{String(health?.live_trading_enabled ?? false)}</strong></div>
            <div>Database Status: <strong className="font-mono">{health?.database_ok ? 'Connected' : 'Checking'}</strong></div>
            <p className="pt-1 text-slate-500">Live broker execution is permanently disabled in this release. All orders are virtual simulations.</p>
          </div>
        </div>
      </div>

      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <h2 className="text-base font-bold">Data Provider Registry & Licensing</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 text-left">
                <th className="py-2">Provider</th>
                <th className="py-2">Category</th>
                <th className="py-2">Access Tier</th>
                <th className="py-2">Free?</th>
                <th className="py-2">Freshness</th>
                <th className="py-2">License</th>
              </tr>
            </thead>
            <tbody>
              {providers.map((p) => (
                <tr key={p.id} className="border-b border-slate-100 dark:border-slate-800/50">
                  <td className="py-2 font-semibold">{p.name}</td>
                  <td className="py-2 text-slate-400">{p.category}</td>
                  <td className="py-2 font-mono">{p.access_tier}</td>
                  <td className="py-2">{p.is_free ? 'Yes (Free)' : 'Paid (Disabled)'}</td>
                  <td className="py-2"><FreshnessBadge freshness={p.freshness} /></td>
                  <td className="py-2 text-slate-400 max-w-xs truncate">{p.license}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
