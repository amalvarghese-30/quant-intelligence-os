import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, ReferenceLine } from 'recharts';
import { Calculator, AlertTriangle } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { InfoTooltip } from '../components/InfoTooltip';

const PRESETS: Record<string, any[]> = {
  'Bull Call Spread (Defined Risk)': [
    { option_type: 'call', side: 'BUY', strike: 70, days_to_expiry: 30, iv_pct: 32, quantity: 1 },
    { option_type: 'call', side: 'SELL', strike: 75, days_to_expiry: 30, iv_pct: 30, quantity: 1 },
  ],
  'Iron Condor (Defined Risk)': [
    { option_type: 'put', side: 'BUY', strike: 62, days_to_expiry: 30, iv_pct: 34, quantity: 1 },
    { option_type: 'put', side: 'SELL', strike: 66, days_to_expiry: 30, iv_pct: 32, quantity: 1 },
    { option_type: 'call', side: 'SELL', strike: 74, days_to_expiry: 30, iv_pct: 31, quantity: 1 },
    { option_type: 'call', side: 'BUY', strike: 78, days_to_expiry: 30, iv_pct: 33, quantity: 1 },
  ],
  'Long Straddle (Volatility)': [
    { option_type: 'call', side: 'BUY', strike: 70, days_to_expiry: 30, iv_pct: 32, quantity: 1 },
    { option_type: 'put', side: 'BUY', strike: 70, days_to_expiry: 30, iv_pct: 32, quantity: 1 },
  ],
};

export const OptionsPage: React.FC = () => {
  const [model, setModel] = useState<'black76' | 'black_scholes' | 'bachelier'>('black76');
  const [underlying, setUnderlying] = useState('70');
  const [strike, setStrike] = useState('72');
  const [days, setDays] = useState('30');
  const [rate, setRate] = useState('5');
  const [vol, setVol] = useState('32');
  const [optType, setOptType] = useState<'call' | 'put'>('call');
  const [calcRes, setCalcRes] = useState<any>(null);

  // Strategy builder
  const [presetName, setPresetName] = useState('Bull Call Spread (Defined Risk)');
  const [legs, setLegs] = useState<any[]>(PRESETS['Bull Call Spread (Defined Risk)']);
  const [stratRes, setStratRes] = useState<any>(null);

  // Option chain
  const [chainSymbol, setChainSymbol] = useState('AAPL');
  const [chainRes, setChainRes] = useState<any>(null);

  const runCalc = async () => {
    const res = await apiFetch('/options/price-greeks', {
      method: 'POST',
      body: JSON.stringify({
        model,
        underlying: parseFloat(underlying),
        strike: parseFloat(strike),
        days_to_expiry: parseFloat(days),
        rate_pct: parseFloat(rate),
        volatility_pct: parseFloat(vol),
        option_type: optType,
      }),
    });
    setCalcRes(res.result);
  };

  const runStrategy = async () => {
    const res = await apiFetch('/options/strategy-analyze', {
      method: 'POST',
      body: JSON.stringify({
        model: model === 'bachelier' ? 'black76' : model,
        underlying: parseFloat(underlying),
        rate_pct: parseFloat(rate),
        lot_multiplier: 100,
        legs,
      }),
    });
    setStratRes(res);
  };

  const loadChain = async () => {
    const res = await apiFetch(`/options/chain/${encodeURIComponent(chainSymbol)}`);
    setChainRes(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Calculator className="w-6 h-6 text-sky-500" /> Options & Derivatives Workstation
        </h1>
        <p className="text-sm text-slate-500">
          Black-76 (Futures Options), Black-Scholes, Bachelier (Negative-Price Safe), Strategy Payoff & Option Chains.
        </p>
      </div>

      {/* Single Option Pricer & Greeks */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <h2 className="text-base font-bold">Theoretical Option Pricer & Greeks</h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          <div>
            <label className="block text-xs mb-1">Model</label>
            <select value={model} onChange={(e) => setModel(e.target.value as any)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
              <option value="black76">Black-76 (Futures)</option>
              <option value="black_scholes">Black-Scholes (Spot)</option>
              <option value="bachelier">Bachelier (Normal)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Type</label>
            <select value={optType} onChange={(e) => setOptType(e.target.value as any)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
              <option value="call">Call</option>
              <option value="put">Put</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Underlying (F/S)</label>
            <input type="number" step="0.5" value={underlying} onChange={(e) => setUnderlying(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div>
            <label className="block text-xs mb-1">Strike (K)</label>
            <input type="number" step="0.5" value={strike} onChange={(e) => setStrike(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div>
            <label className="block text-xs mb-1">Days to Expiry</label>
            <input type="number" value={days} onChange={(e) => setDays(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div>
            <label className="block text-xs mb-1">{model === 'bachelier' ? 'Normal Vol' : 'IV (%)'}</label>
            <input type="number" step="0.5" value={vol} onChange={(e) => setVol(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div className="flex items-end">
            <button onClick={runCalc} className="w-full py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold">
              Calculate
            </button>
          </div>
        </div>

        {calcRes && (
          <div className="grid grid-cols-2 sm:grid-cols-6 gap-3 pt-2">
            <div className="p-3 rounded-lg bg-sky-500/10 border border-sky-500/20">
              <div className="text-[11px] text-sky-400">Option Price</div>
              <div className="text-lg font-bold font-mono">{calcRes.price}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500 flex items-center">Delta <InfoTooltip term="Delta" /></div>
              <div className="text-base font-bold font-mono">{calcRes.delta}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500 flex items-center">Gamma <InfoTooltip term="Gamma" /></div>
              <div className="text-base font-bold font-mono">{calcRes.gamma}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500 flex items-center">Theta /day <InfoTooltip term="Theta" /></div>
              <div className="text-base font-bold font-mono text-rose-400">{calcRes.theta}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500 flex items-center">Vega (1%) <InfoTooltip term="Vega" /></div>
              <div className="text-base font-bold font-mono">{calcRes.vega}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">Rho (1%)</div>
              <div className="text-base font-bold font-mono">{calcRes.rho}</div>
            </div>
          </div>
        )}
      </div>

      {/* Multi-Leg Strategy Builder */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold">Multi-Leg Options Strategy Builder (Defined-Risk Default)</h2>
            <p className="text-xs text-slate-500">Payoff at expiry vs pre-expiry model curve (100x multiplier).</p>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={presetName}
              onChange={(e) => {
                setPresetName(e.target.value);
                setLegs(PRESETS[e.target.value]);
              }}
              className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
            >
              {Object.keys(PRESETS).map((k) => (
                <option key={k} value={k}>{k}</option>
              ))}
            </select>
            <button onClick={runStrategy} className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold">
              Analyze Payoff
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-2">
          {legs.map((l, idx) => (
            <div key={idx} className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-xs space-y-1.5">
              <div className="font-semibold flex justify-between">
                <span>Leg #{idx + 1}</span>
                <span className={l.side === 'BUY' ? 'text-emerald-500' : 'text-rose-500'}>{l.side} {l.option_type.toUpperCase()}</span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Strike:</span>
                <input
                  type="number"
                  value={l.strike}
                  onChange={(e) => {
                    const copy = [...legs];
                    copy[idx] = { ...copy[idx], strike: parseFloat(e.target.value) || 0 };
                    setLegs(copy);
                  }}
                  className="w-20 px-2 py-1 rounded bg-white dark:bg-slate-900 border border-slate-700 text-right font-mono"
                />
              </div>
            </div>
          ))}
        </div>

        {stratRes && (
          <div className="space-y-4">
            {stratRes.naked_short_warning && (
              <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-400 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                {stratRes.naked_short_warning}
              </div>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">{stratRes.cashflow_type}</div>
                <div className="text-base font-bold font-mono">{stratRes.net_cashflow}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Max Profit</div>
                <div className="text-base font-bold font-mono text-emerald-500">{stratRes.max_profit}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Max Loss</div>
                <div className="text-base font-bold font-mono text-rose-500">{stratRes.max_loss}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-slate-500">Breakeven(s)</div>
                <div className="text-base font-bold font-mono">{stratRes.breakevens.join(', ') || 'None'}</div>
              </div>
            </div>

            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={stratRes.payoff_curve}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="price" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <ReferenceLine y={0} stroke="#64748b" strokeDasharray="3 3" />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Line type="monotone" dataKey="expiry_pnl" stroke="#10b981" strokeWidth={2} dot={false} name="Expiry P&L" />
                  <Line type="monotone" dataKey="pre_expiry_pnl" stroke="#38bdf8" strokeWidth={1.5} strokeDasharray="4 4" dot={false} name="Pre-Expiry P&L" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
      </div>

      {/* Live/Delayed Option Chain */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold">Option Chain Viewer (Yahoo Finance Delayed)</h2>
          <div className="flex gap-2">
            <input
              type="text"
              value={chainSymbol}
              onChange={(e) => setChainSymbol(e.target.value)}
              placeholder="e.g. AAPL, XOM, SPY"
              className="px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
            />
            <button onClick={loadChain} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold">
              Fetch Chain
            </button>
          </div>
        </div>
        {chainRes && !chainRes.available && (
          <p className="text-xs text-amber-400">{chainRes.message}</p>
        )}
        {chainRes?.available && (
          <div className="overflow-x-auto max-h-72">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-700 text-slate-400 text-left">
                  <th className="py-1.5">Strike</th>
                  <th className="py-1.5">Call Last</th>
                  <th className="py-1.5">Bid / Ask</th>
                  <th className="py-1.5">OI</th>
                  <th className="py-1.5">IV</th>
                </tr>
              </thead>
              <tbody>
                {chainRes.calls.slice(0, 20).map((c: any) => (
                  <tr key={c.contractSymbol} className="border-b border-slate-800/50">
                    <td className="py-1.5 font-mono font-bold">{c.strike}</td>
                    <td className="py-1.5 font-mono">{c.lastPrice}</td>
                    <td className="py-1.5 font-mono">{c.bid} / {c.ask}</td>
                    <td className="py-1.5 font-mono">{c.openInterest}</td>
                    <td className="py-1.5 font-mono">{((c.impliedVolatility || 0) * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
