import React, { useEffect, useState } from 'react';
import { ShieldCheck, GitBranch, Cpu, Layers, Lock } from 'lucide-react';
import { apiFetch } from '../lib/api';

export const QuantOSPlanPage: React.FC = () => {
  const [gates, setGates] = useState<any>(null);
  const [routerState, setRouterState] = useState<any>(null);
  const [contracts, setContracts] = useState<any[]>([]);
  const [broker, setBroker] = useState<any>(null);
  const [forecast, setForecast] = useState<any>(null);
  const [evalRes, setEvalRes] = useState<any>(null);
  const [loadingFc, setLoadingFc] = useState(false);
  const [optType, setOptType] = useState<'CE' | 'PE'>('CE');
  const [strikeInput, setStrikeInput] = useState('');
  const [dteInput, setDteInput] = useState('14');
  const [marketLtpInput, setMarketLtpInput] = useState('');
  const [actualFutInput, setActualFutInput] = useState('');
  const [mcxChain, setMcxChain] = useState<any>(null);
  const [chainFile, setChainFile] = useState<File | null>(null);
  const [chainMsg, setChainMsg] = useState('');

  const loadAll = async () => {
    const [g, r, c, b, ch] = await Promise.all([
      apiFetch('/quantos/release-gates'),
      apiFetch('/quantos/router/status'),
      apiFetch('/quantos/mcx/contracts'),
      apiFetch('/quantos/broker/status'),
      apiFetch('/quantos/mcx/option-chain'),
    ]);
    setGates(g);
    setRouterState(r);
    setContracts(c.contracts || []);
    setBroker(b);
    setMcxChain(ch);
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const testGates = async () => {
    const res = await apiFetch('/quantos/release-gates/run', { method: 'POST' });
    setGates(res);
  };

  const testRouter = async () => {
    const res = await apiFetch('/quantos/router/evaluate?symbol=CRUDEOIL&exchange=MCX&interval=5m', { method: 'POST' });
    setEvalRes(res);
    loadAll();
  };

  const runShadowForecast = async () => {
    setLoadingFc(true);
    try {
      const res = await apiFetch('/quantos/forecast/shadow', {
        method: 'POST',
        body: JSON.stringify({
          symbol: 'MCX_CRUDE_OPTION',
          horizon: 6,
          bar_interval: '5m',
          option_type: optType,
          strike: strikeInput ? parseFloat(strikeInput) : null,
          days_to_expiry: parseFloat(dteInput) || 14,
          market_option_price: marketLtpInput ? parseFloat(marketLtpInput) : null,
          actual_futures_price: actualFutInput ? parseFloat(actualFutInput) : null,
        }),
      });
      setForecast(res);
    } finally {
      setLoadingFc(false);
    }
  };

  const uploadMcxChain = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chainFile) return;
    const fd = new FormData();
    fd.append('file', chainFile);
    try {
      const res = await apiFetch(
        `/quantos/mcx/option-chain-import?underlying_price=${actualFutInput || 7730}&days_to_expiry=${dteInput || 14}`,
        { method: 'POST', body: fd }
      );
      setChainMsg(`Imported ${res.rows_imported} strikes from ${res.source}`);
      loadAll();
    } catch (err: any) {
      setChainMsg(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Layers className="w-6 h-6 text-sky-500" /> QuantOS — MCX Crude, Source Router &amp; Chronos Shadow Plan
        </h1>
        <p className="text-sm text-slate-500">
          MCX Contract Master, TradingView Prototype &rarr; Moneycontrol Reserved &rarr; HOLD Router, Amazon Chronos-T5-Tiny Shadow Benchmark, and Zerodha Release Gates.
        </p>
      </div>

      {/* Release Gates */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-500" /> Release Gates ({gates?.passed_count ?? 0}/{gates?.total_gates ?? 6} Passed)
          </h2>
          <div className="flex items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-500/15 text-amber-400">
              LIVE_TRADING_ENABLED={String(gates?.live_trading_enabled ?? false)}
            </span>
            <button onClick={testGates} className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold">
              Test All Gates
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {(gates?.gates || []).map((g: any) => (
            <div key={g.gate} className="p-3.5 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs space-y-1.5">
              <div className="flex justify-between font-bold">
                <span>Gate {g.gate}: {g.name}</span>
                <span className={g.passed ? 'text-emerald-400' : 'text-amber-400'}>{g.status}</span>
              </div>
              <p className="text-slate-400">{g.detail}</p>
              {g.checks && (
                <ul className="space-y-0.5 pt-1 border-t border-slate-700/50 text-[11px]">
                  {g.checks.map((c: any, idx: number) => (
                    <li key={idx} className={c.ok ? 'text-emerald-400' : 'text-slate-400'}>
                      {c.ok ? '✓' : '○'} {c.check}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Source Router & Zerodha Status */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold flex items-center gap-2">
              <GitBranch className="w-4 h-4 text-indigo-400" /> MCX Source Router (Failover &rarr; HOLD)
            </h2>
            <button onClick={testRouter} className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-semibold">
              Evaluate Route
            </button>
          </div>
          <div className="text-xs space-y-1.5 text-slate-300">
            <div>Current State: <strong className="font-mono text-amber-400">{routerState?.last_state}</strong></div>
            <div>Primary: <span className="font-mono">{routerState?.primary?.provider_id}</span> (enabled={String(routerState?.primary?.enabled)}, live_trading={String(routerState?.primary?.data_rights?.live_trading)})</div>
            <div>Fallback: <span className="font-mono">{routerState?.fallback?.provider_id}</span> (enabled={String(routerState?.fallback?.enabled)})</div>
          </div>
          {evalRes && (
            <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs space-y-1">
              <div>Result State: <strong>{evalRes.state}</strong> | Allow New Decisions: <strong>{String(evalRes.allow_new_strategy_decisions)}</strong></div>
              <div className="text-slate-400">{evalRes.reason}</div>
            </div>
          )}
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold flex items-center gap-2">
            <Lock className="w-4 h-4 text-rose-400" /> Zerodha Kite Connect Adapter
          </h2>
          {broker && (
            <div className="text-xs space-y-1.5 text-slate-300">
              <div>Role: <strong>{broker.role}</strong></div>
              <div>Trading Mode: <strong className="font-mono text-emerald-400">{broker.trading_mode}</strong></div>
              <div>Live Orders Enabled: <strong className="font-mono text-rose-400">{String(broker.live_trading_enabled)}</strong></div>
              <div>Credentials Configured: <strong className="font-mono">{String(broker.credentials_configured)}</strong></div>
            </div>
          )}
        </div>
      </div>

      {/* Amazon Chronos Shadow Forecasting */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold flex items-center gap-2">
              <Cpu className="w-4 h-4 text-purple-400" /> Amazon Chronos-T5-Tiny — MCX Crude Option Price Forecast
            </h2>
            <p className="text-xs text-slate-500">
              Computes MCX Futures quantiles (q10 / q50 / q90) with Chronos and maps them to Black-76 MCX Option premiums (CE/PE, INR).
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={optType}
              onChange={(e) => setOptType(e.target.value as 'CE' | 'PE')}
              className="px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-700 text-xs font-semibold"
            >
              <option value="CE">Call (CE)</option>
              <option value="PE">Put (PE)</option>
            </select>
            <input
              type="number"
              placeholder="Strike (Auto ATM)"
              value={strikeInput}
              onChange={(e) => setStrikeInput(e.target.value)}
              className="w-32 px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-700 text-xs"
            />
            <input
              type="number"
              placeholder="DTE"
              value={dteInput}
              onChange={(e) => setDteInput(e.target.value)}
              className="w-16 px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-700 text-xs"
            />
            <input
              type="number"
              placeholder="Mkt LTP (₹)"
              value={marketLtpInput}
              onChange={(e) => setMarketLtpInput(e.target.value)}
              className="w-28 px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-700 text-xs"
              title="Enter actual MCX Option LTP (e.g. 220) to auto-solve Market IV"
            />
            <input
              type="number"
              placeholder="MCX Fut (₹)"
              value={actualFutInput}
              onChange={(e) => setActualFutInput(e.target.value)}
              className="w-28 px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-700 text-xs"
              title="Optional actual MCX Futures price"
            />
            <button onClick={runShadowForecast} disabled={loadingFc} className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white text-xs font-semibold">
              {loadingFc ? 'Running...' : 'Run MCX Option Forecast'}
            </button>
          </div>
        </div>
        {forecast && (
          <div className="space-y-3">
            {forecast.option_forecast && (
              <div className="p-3 rounded-lg bg-purple-500/10 border border-purple-500/30 text-xs space-y-2">
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-bold text-purple-300">
                    {forecast.option_forecast.contract} (DTE: {forecast.option_forecast.days_to_expiry}d, Vol: {forecast.option_forecast.volatility_pct}%)
                  </span>
                  <span className="text-amber-400 font-semibold">{forecast.option_forecast.pricing_model}</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="p-2.5 rounded bg-slate-900/70">
                    <div className="text-slate-400">Current Est. Premium</div>
                    <div className="font-mono font-bold text-base">₹{forecast.option_forecast.current_option_price_inr} / bbl</div>
                  </div>
                  <div className="p-2.5 rounded bg-slate-900/70">
                    <div className="text-slate-400">Option Premium q10 / q50 / q90</div>
                    <div className="font-mono font-bold text-base text-emerald-400">
                      ₹{forecast.option_forecast.option_q10_inr} / ₹{forecast.option_forecast.option_q50_inr} / ₹{forecast.option_forecast.option_q90_inr}
                    </div>
                  </div>
                  <div className="p-2.5 rounded bg-slate-900/70">
                    <div className="text-slate-400">1 Lot (100 bbl) Value q10 / q50 / q90</div>
                    <div className="font-mono font-bold text-sm">
                      ₹{forecast.option_forecast.lot_value_q10_inr.toLocaleString()} / ₹{forecast.option_forecast.lot_value_q50_inr.toLocaleString()} / ₹{forecast.option_forecast.lot_value_q90_inr.toLocaleString()}
                    </div>
                  </div>
                </div>
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 min-w-0">
                <div className="text-slate-500">Backend</div>
                <div className="font-mono font-bold break-all">{forecast.forecast.backend}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 min-w-0">
                <div className="text-slate-500">MCX Futures q10 / q50 / q90 (₹/bbl)</div>
                <div className="font-mono font-bold">
                  ₹{forecast.features.q10_terminal} / ₹{forecast.features.q50_terminal} / ₹{forecast.features.q90_terminal}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 min-w-0">
                <div className="text-slate-500">Expected Return (Shadow)</div>
                <div className="font-mono font-bold">{forecast.features.expected_return_pct}%</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 min-w-0">
                <div className="text-slate-500">Uncertainty Width</div>
                <div className="font-mono font-bold">{forecast.features.uncertainty_width_pct}%</div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* MCX Option Chain CSV Importer & Viewer */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold">MCX Option Chain (CSV Import + Black-76 IV Solver)</h2>
            <p className="text-xs text-slate-500">
              MCX has no free unauthenticated live option-chain API. Export Option Chain CSV from mcxindia.com or your broker to solve live IV &amp; Greeks.
            </p>
          </div>
          <form onSubmit={uploadMcxChain} className="flex flex-wrap items-center gap-2">
            <input type="file" accept=".csv" onChange={(e) => setChainFile(e.target.files?.[0] || null)} className="text-xs" />
            <button type="submit" className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold">
              Import MCX Chain CSV
            </button>
          </form>
        </div>
        {chainMsg && <p className="text-xs text-emerald-400">{chainMsg}</p>}
        {mcxChain?.available ? (
          <div className="overflow-x-auto max-h-64">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-500 text-left">
                  <th className="py-1.5">CE OI</th>
                  <th className="py-1.5">CE IV</th>
                  <th className="py-1.5">CE LTP</th>
                  <th className="py-1.5">Strike</th>
                  <th className="py-1.5">PE LTP</th>
                  <th className="py-1.5">PE IV</th>
                  <th className="py-1.5">PE OI</th>
                </tr>
              </thead>
              <tbody>
                {mcxChain.rows.map((r: any) => (
                  <tr key={r.strike} className="border-b border-slate-800/40">
                    <td className="py-1.5 font-mono">{r.ce_oi}</td>
                    <td className="py-1.5 font-mono text-sky-400">{r.ce_iv_pct ? `${r.ce_iv_pct}%` : '—'}</td>
                    <td className="py-1.5 font-mono font-semibold">{r.ce_ltp ?? '—'}</td>
                    <td className="py-1.5 font-mono font-bold text-amber-400">{r.strike}</td>
                    <td className="py-1.5 font-mono font-semibold">{r.pe_ltp ?? '—'}</td>
                    <td className="py-1.5 font-mono text-sky-400">{r.pe_iv_pct ? `${r.pe_iv_pct}%` : '—'}</td>
                    <td className="py-1.5 font-mono">{r.pe_oi}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="text-xs text-slate-500">
            Tip: To calibrate Chronos right now without a CSV, just type <strong>220</strong> into <strong>Mkt LTP (₹)</strong> above and click <strong>Run MCX Option Forecast</strong>.
          </div>
        )}
      </div>

      {/* MCX Contract Master */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <h2 className="text-base font-bold">MCX Crude Oil Contract Master</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-500 text-left">
                <th className="py-2">Token</th>
                <th className="py-2">Symbol</th>
                <th className="py-2">Type</th>
                <th className="py-2">Lot / Mult</th>
                <th className="py-2">Tick (INR)</th>
                <th className="py-2">Execution Pricing Rule</th>
              </tr>
            </thead>
            <tbody>
              {contracts.map((c) => (
                <tr key={c.instrument_token} className="border-b border-slate-800/40">
                  <td className="py-2 font-mono">{c.instrument_token}</td>
                  <td className="py-2 font-bold">{c.tradingsymbol}</td>
                  <td className="py-2">{c.instrument_type} {c.option_type}</td>
                  <td className="py-2 font-mono">{c.lot_size} / {c.multiplier}</td>
                  <td className="py-2 font-mono">₹{c.tick_value_inr}</td>
                  <td className="py-2 text-amber-400 font-medium">
                    {c.allow_proxy_pricing_for_execution ? 'Proxy Allowed' : 'Authoritative Feed Only (Proxy Disabled)'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
