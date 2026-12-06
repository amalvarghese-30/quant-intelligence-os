import React, { useEffect, useState } from 'react';
import { Bot, Play, Power, ShieldCheck, Activity } from 'lucide-react';
import { apiFetch } from '../lib/api';

interface AutopilotPageProps {
  user: any;
  onRequireAuth: () => void;
}

export const AutopilotPage: React.FC<AutopilotPageProps> = ({ user, onRequireAuth }) => {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [config, setConfig] = useState<any>(null);
  const [decisions, setDecisions] = useState<any[]>([]);
  const [running, setRunning] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');

  const loadAccounts = async () => {
    if (!user) return;
    const res = await apiFetch('/paper/accounts');
    const list = res.accounts || [];
    setAccounts(list);
    if (list.length > 0 && !selectedId) {
      setSelectedId(list[0].id);
    }
  };

  const loadAutopilot = async (accId: number) => {
    const [cfg, dec] = await Promise.all([
      apiFetch(`/autopilot/config/${accId}`),
      apiFetch(`/autopilot/decisions/${accId}?limit=40`),
    ]);
    setConfig(cfg);
    setDecisions(dec.decisions || []);
  };

  useEffect(() => {
    loadAccounts();
  }, [user]);

  useEffect(() => {
    if (user && selectedId) {
      loadAutopilot(selectedId);
    }
  }, [user, selectedId]);

  if (!user) {
    return (
      <div className="p-10 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center space-y-4">
        <Bot className="w-10 h-10 text-sky-500 mx-auto" />
        <h2 className="text-xl font-bold">Autonomous AI Trading Autopilot</h2>
        <p className="text-sm text-slate-500 max-w-md mx-auto">
          Sign in or create a free ₹1,00,000 virtual account to enable automated multi-factor AI trading using technicals, candlestick patterns, news sentiment & God&apos;s Eye OSINT.
        </p>
        <button onClick={onRequireAuth} className="px-5 py-2.5 rounded-lg bg-sky-600 text-white text-sm font-semibold">
          Create Virtual Account & Enable Autopilot
        </button>
      </div>
    );
  }

  const saveConfig = async (nextCfg: any) => {
    if (!selectedId) return;
    setSaving(true);
    setMsg('');
    try {
      await apiFetch(`/autopilot/config/${selectedId}`, {
        method: 'PUT',
        body: JSON.stringify({
          enabled: nextCfg.enabled,
          interval_seconds: Number(nextCfg.interval_seconds),
          watchlist_csv: nextCfg.watchlist_csv,
          min_confidence: Number(nextCfg.min_confidence),
          risk_per_trade_pct: Number(nextCfg.risk_per_trade_pct),
          use_ollama: nextCfg.use_ollama,
          use_gods_eye: nextCfg.use_gods_eye,
          use_patterns: nextCfg.use_patterns,
          use_chronos: nextCfg.use_chronos ?? true,
          auto_manage_exits: nextCfg.auto_manage_exits,
        }),
      });
      setConfig(nextCfg);
      setMsg(nextCfg.enabled ? 'Autopilot ENABLED — background scheduler active.' : 'Autopilot paused.');
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setSaving(false);
    }
  };

  const runNow = async () => {
    if (!selectedId) return;
    setRunning(true);
    setMsg('');
    try {
      const res = await apiFetch(`/autopilot/run/${selectedId}`, { method: 'POST' });
      const execCount = (res.results || []).filter((r: any) => r.executed).length;
      setMsg(`Cycle complete: ${res.decisions_count} symbols evaluated, ${execCount} simulated paper trade(s) executed.`);
      await loadAutopilot(selectedId);
      await loadAccounts();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setRunning(false);
    }
  };

  const activeAcc = accounts.find((a) => a.id === selectedId);

  return (
    <div className="space-y-6">
      {/* Header & Master Switch */}
      <div className="p-4 rounded-xl bg-gradient-to-r from-sky-500/15 via-indigo-500/10 to-purple-500/15 border border-sky-500/30 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Bot className="w-7 h-7 text-sky-400" />
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold">AI Trading Autopilot</h1>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-400 border border-amber-500/30">
                PAPER TRADING — VIRTUAL MONEY
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Autonomous multi-factor engine: Candlestick Patterns + Technicals + News Sentiment + God&apos;s Eye OSINT + Risk Engine.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId || ''}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-xs font-semibold"
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} ({a.currency} {a.total_equity.toLocaleString()})
              </option>
            ))}
          </select>

          {config && (
            <button
              onClick={() => saveConfig({ ...config, enabled: !config.enabled })}
              disabled={saving}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-bold transition ${
                config.enabled
                  ? 'bg-emerald-600 hover:bg-emerald-500 text-white'
                  : 'bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-600'
              }`}
            >
              <Power className="w-3.5 h-3.5" />
              {config.enabled ? 'AUTOPILOT: ON' : 'AUTOPILOT: OFF'}
            </button>
          )}

          <button
            onClick={runNow}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-bold disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running ? 'Scanning & Trading...' : 'Run Cycle Now'}
          </button>
        </div>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-sky-500/10 border border-sky-500/30 text-xs text-sky-300">
          {msg}
        </div>
      )}

      {/* Configuration Panel */}
      {config && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-500" /> Autopilot Strategy & Risk Parameters
            </h2>
            {activeAcc && (
              <span className="text-xs text-slate-400">
                Last Run: {config.last_run_at ? new Date(config.last_run_at).toLocaleString() : 'Never'}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="sm:col-span-2">
              <label className="block mb-1 text-slate-400">Watchlist Symbols (comma-separated)</label>
              <input
                type="text"
                value={config.watchlist_csv}
                onChange={(e) => setConfig({ ...config, watchlist_csv: e.target.value })}
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 font-mono"
              />
            </div>
            <div>
              <label className="block mb-1 text-slate-400">Scan Interval</label>
              <select
                value={config.interval_seconds}
                onChange={(e) => setConfig({ ...config, interval_seconds: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700"
              >
                <option value={60}>Every 1 min</option>
                <option value={300}>Every 5 min</option>
                <option value={900}>Every 15 min</option>
                <option value={3600}>Every 1 hour</option>
              </select>
            </div>
            <div>
              <label className="block mb-1 text-slate-400">Min Confidence (0.20 - 0.95)</label>
              <input
                type="number"
                step="0.05"
                min="0.2"
                max="0.95"
                value={config.min_confidence}
                onChange={(e) => setConfig({ ...config, min_confidence: parseFloat(e.target.value) })}
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 font-mono"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 pt-2 border-t border-slate-200 dark:border-slate-800 text-xs">
            <div className="flex flex-wrap gap-4">
              {[
                ['use_chronos', 'Amazon Chronos Quantiles'],
                ['use_patterns', 'Candlestick Patterns'],
                ['use_gods_eye', "God's Eye OSINT"],
                ['use_ollama', 'Local Ollama Validation'],
                ['auto_manage_exits', 'Auto SL/TP Exits'],
              ].map(([k, label]) => (
                <label key={k} className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(config[k])}
                    onChange={(e) => setConfig({ ...config, [k]: e.target.checked })}
                    className="rounded"
                  />
                  <span>{label}</span>
                </label>
              ))}
            </div>

            <button
              onClick={() => saveConfig(config)}
              disabled={saving}
              className="px-4 py-1.5 rounded-lg bg-slate-800 dark:bg-sky-600 text-white font-semibold"
            >
              {saving ? 'Saving...' : 'Save Settings'}
            </button>
          </div>
        </div>
      )}

      {/* Decision Feed */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <h2 className="text-base font-bold flex items-center gap-2">
          <Activity className="w-4 h-4 text-sky-500" /> Autonomous AI Decision & Execution Log
        </h2>

        {decisions.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-500 border border-dashed border-slate-700 rounded-xl">
            No autopilot cycles run yet. Click &quot;Run Cycle Now&quot; or toggle AUTOPILOT ON.
          </div>
        ) : (
          <div className="space-y-3">
            {decisions.map((d) => (
              <div key={d.id} className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/70 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-sm">{d.symbol}</span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                      d.action === 'BUY' ? 'bg-emerald-500/20 text-emerald-400' :
                      d.action === 'SELL' || d.action === 'CLOSE' ? 'bg-rose-500/20 text-rose-400' :
                      'bg-slate-500/20 text-slate-400'
                    }`}>
                      {d.action}
                    </span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                      d.status === 'EXECUTED' ? 'bg-sky-500/20 text-sky-400' :
                      d.status === 'RISK_BLOCKED' ? 'bg-rose-500/20 text-rose-400' :
                      'bg-slate-700 text-slate-300'
                    }`}>
                      {d.status}
                    </span>
                  </div>
                  <div className="text-xs font-mono text-slate-400">
                    Px: {d.price ?? '—'} • Conf: {Math.round(d.confidence * 100)}% • Score: {d.composite_score >= 0 ? '+' : ''}{d.composite_score}
                    {d.executed && ` • Qty: ${d.quantity} (Order #${d.order_id})`}
                  </div>
                </div>

                {d.signals?.chronos?.q50_terminal && (
                  <div className="flex flex-wrap gap-1.5">
                    <span className="px-2 py-0.5 rounded-full text-[10px] bg-purple-500/15 text-purple-300 border border-purple-500/30">
                      Chronos q10/q50/q90: {d.signals.chronos.q10_terminal} / {d.signals.chronos.q50_terminal} / {d.signals.chronos.q90_terminal} (score {d.signals.chronos_score >= 0 ? '+' : ''}{d.signals.chronos_score})
                    </span>
                  </div>
                )}

                {d.patterns?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {d.patterns.map((p: any, idx: number) => (
                      <span key={idx} className="px-2 py-0.5 rounded-full text-[10px] bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                        Pattern: {p.pattern}
                      </span>
                    ))}
                  </div>
                )}

                {d.gods_eye_alerts?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {d.gods_eye_alerts.map((g: any, idx: number) => (
                      <span key={idx} className="px-2 py-0.5 rounded-full text-[10px] bg-amber-500/15 text-amber-300 border border-amber-500/30">
                        God&apos;s Eye: {g.node} ({g.risk_level})
                      </span>
                    ))}
                  </div>
                )}

                <p className="text-xs text-slate-300 leading-relaxed">{d.reasoning}</p>
                <div className="text-[10px] text-slate-500 flex justify-between">
                  <span>{d.stop_loss ? `SL: ${d.stop_loss} | TP: ${d.take_profit}` : 'No position opened'}</span>
                  <span>{new Date(d.created_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
