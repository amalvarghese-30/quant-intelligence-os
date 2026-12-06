import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, BarChart, Bar } from 'recharts';
import { Flame, AlertCircle } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { FreshnessBadge } from '../components/FreshnessBadge';
import { InfoTooltip } from '../components/InfoTooltip';

export const CrudeOilPage: React.FC = () => {
  const [dash, setDash] = useState<any>(null);
  const [curve, setCurve] = useState<any>(null);
  const [cot, setCot] = useState<any>(null);
  const [eia, setEia] = useState<any>(null);

  // Inventory Surprise Calculator
  const [actualMbbl, setActualMbbl] = useState('-2.5');
  const [consensusMbbl, setConsensusMbbl] = useState('1.0');
  const [surpriseRes, setSurpriseRes] = useState<any>(null);

  // Scenario Model
  const [wtiShock, setWtiShock] = useState('5');
  const [fxShock, setFxShock] = useState('1');
  const [contractType, setContractType] = useState('MCX_CRUDEOIL');
  const [scenarioRes, setScenarioRes] = useState<any>(null);

  useEffect(() => {
    apiFetch('/crude/dashboard').then(setDash).catch(() => {});
    apiFetch('/crude/curve').then(setCurve).catch(() => {});
    apiFetch('/crude/cot').then(setCot).catch(() => {});
    apiFetch('/crude/eia').then(setEia).catch(() => {});
  }, []);

  const calcSurprise = async () => {
    const res = await apiFetch('/crude/surprise', {
      method: 'POST',
      body: JSON.stringify({
        actual_change_mbbl: parseFloat(actualMbbl),
        consensus_change_mbbl: consensusMbbl ? parseFloat(consensusMbbl) : null,
      }),
    });
    setSurpriseRes(res);
  };

  const runScenario = async () => {
    const wti = dash?.benchmarks?.wti?.price || 70;
    const fx = dash?.benchmarks?.usdinr?.price || 85;
    const res = await apiFetch('/crude/scenario', {
      method: 'POST',
      body: JSON.stringify({
        current_wti: wti,
        current_usdinr: fx,
        wti_shock_pct: parseFloat(wtiShock),
        usdinr_shock_pct: parseFloat(fxShock),
        position_lots: 1,
        contract_type: contractType,
      }),
    });
    setScenarioRes(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Flame className="w-6 h-6 text-amber-500" /> Crude Oil Intelligence Workstation
        </h1>
        <p className="text-sm text-slate-500">
          WTI, Brent, MCX Crude Oil / Mini, Futures Term Structure, CFTC COT Positioning, EIA Inventories & Scenario Modeling.
        </p>
      </div>

      {/* Benchmarks */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs font-semibold text-slate-500">WTI Crude (NYMEX)</span>
            <FreshnessBadge freshness={dash?.benchmarks?.wti?.freshness} />
          </div>
          <div className="text-2xl font-bold font-mono">${dash?.benchmarks?.wti?.price ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">1,000 bbl/lot • Cushing, OK</div>
        </div>

        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs font-semibold text-slate-500">Brent Crude (ICE)</span>
            <FreshnessBadge freshness={dash?.benchmarks?.brent?.freshness} />
          </div>
          <div className="text-2xl font-bold font-mono">${dash?.benchmarks?.brent?.price ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">
            Brent-WTI Spread: <span className="font-mono font-semibold">${dash?.spreads?.brent_wti_spread_usd ?? '—'}</span>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs font-semibold text-slate-500">MCX Crude Proxy (INR/bbl)</span>
            <FreshnessBadge freshness={dash?.benchmarks?.mcx_crude_proxy?.freshness} />
          </div>
          <div className="text-2xl font-bold font-mono">₹{dash?.benchmarks?.mcx_crude_proxy?.price_inr_per_bbl ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">
            Std (100 bbl): ₹{dash?.benchmarks?.mcx_crude_proxy?.standard_lot_value_inr?.toLocaleString() ?? '—'}
          </div>
        </div>

        <div className="p-4 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <div className="flex justify-between items-center mb-1">
            <span className="text-xs font-semibold text-slate-500">USD / INR</span>
            <FreshnessBadge freshness={dash?.benchmarks?.usdinr?.freshness} />
          </div>
          <div className="text-2xl font-bold font-mono">₹{dash?.benchmarks?.usdinr?.price ?? '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Key driver for MCX Crude</div>
        </div>
      </div>

      {/* Futures Curve & CFTC COT */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold flex items-center">
              WTI Futures Term Structure
              <InfoTooltip term={curve?.structure === 'Backwardation' ? 'Backwardation' : 'Contango'} />
            </h2>
            <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
              curve?.structure === 'Backwardation' ? 'bg-emerald-500/15 text-emerald-500' : 'bg-amber-500/15 text-amber-500'
            }`}>
              {curve?.structure || 'Loading...'}
            </span>
          </div>
          <p className="text-xs text-slate-500">{curve?.explanation || curve?.note}</p>

          {curve?.available ? (
            <>
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={curve.points}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                    <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                    <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} width={50} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                    <Line type="monotone" dataKey="price" stroke="#f59e0b" strokeWidth={2.5} dot={{ r: 4 }} name="USD/bbl" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="flex justify-between text-xs text-slate-400 pt-1">
                <span>Front-Next Spread: <strong className="font-mono">${curve.front_next_spread}</strong></span>
                <span>Ann. Roll Yield: <strong className="font-mono">{curve.annualized_roll_yield_pct}%</strong></span>
              </div>
            </>
          ) : (
            <div className="p-6 text-xs text-slate-500 text-center border border-dashed border-slate-700 rounded-lg">
              {curve?.note || 'Forward contract quotes unavailable.'}
            </div>
          )}
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold">CFTC Commitments of Traders (WTI Net Speculative)</h2>
          <p className="text-xs text-slate-500">Non-commercial (managed money/speculators) net contracts from CFTC public API.</p>
          {cot?.available ? (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cot.records}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} width={60} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="noncomm_net" fill="#38bdf8" name="Speculative Net" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="p-6 text-xs text-slate-500 border border-dashed border-slate-700 rounded-lg">
              {cot?.message || 'Loading CFTC COT data...'}
            </div>
          )}
        </div>
      </div>

      {/* Inventory Surprise & Hypothetical Scenario */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold">EIA Inventory Surprise Calculator</h2>
          <p className="text-xs text-slate-500">
            Prices react to actual minus consensus. Never substitutes prior data when consensus is missing.
          </p>
          {!eia?.available && (
            <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-xs text-amber-400 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              {eia?.message}
            </div>
          )}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs mb-1">Actual Change (Million bbl)</label>
              <input type="number" step="0.1" value={actualMbbl} onChange={(e) => setActualMbbl(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm" />
            </div>
            <div>
              <label className="block text-xs mb-1">Consensus Estimate (Million bbl)</label>
              <input type="number" step="0.1" value={consensusMbbl} onChange={(e) => setConsensusMbbl(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm" />
            </div>
          </div>
          <button onClick={calcSurprise} className="px-4 py-2 rounded-lg bg-sky-600 text-white text-xs font-semibold">
            Calculate Surprise
          </button>
          {surpriseRes && (
            <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs space-y-1">
              {surpriseRes.calculable ? (
                <>
                  <div>Surprise: <strong className="font-mono">{surpriseRes.surprise_mbbl}M bbl</strong></div>
                  <div className="text-sky-400">{surpriseRes.interpretation}</div>
                </>
              ) : (
                <div className="text-amber-400">{surpriseRes.message}</div>
              )}
            </div>
          )}
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold">Hypothetical Crude Oil Scenario Model</h2>
          <p className="text-xs text-slate-500">Test WTI % shock and USD/INR % shock impact on contract P&L (Not a forecast).</p>
          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs mb-1">Contract</label>
              <select value={contractType} onChange={(e) => setContractType(e.target.value)} className="w-full px-2 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
                <option value="MCX_CRUDEOIL">MCX Crude (100 bbl)</option>
                <option value="MCX_CRUDEOILM">MCX Mini (10 bbl)</option>
                <option value="WTI">WTI (1,000 bbl)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs mb-1">WTI Shock (%)</label>
              <input type="number" step="0.5" value={wtiShock} onChange={(e) => setWtiShock(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm" />
            </div>
            <div>
              <label className="block text-xs mb-1">USD/INR Shock (%)</label>
              <input type="number" step="0.5" value={fxShock} onChange={(e) => setFxShock(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-sm" />
            </div>
          </div>
          <button onClick={runScenario} className="px-4 py-2 rounded-lg bg-amber-600 text-white text-xs font-semibold">
            Simulate Scenario P&L
          </button>
          {scenarioRes && (
            <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs space-y-1">
              <div className="text-[10px] uppercase tracking-wide text-amber-400 font-semibold">{scenarioRes.disclaimer}</div>
              <div>
                1 Lot P&L Impact:{' '}
                <strong className={`font-mono text-sm ${scenarioRes.estimated_pnl >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                  {scenarioRes.currency} {scenarioRes.estimated_pnl.toLocaleString()}
                </strong>
              </div>
              <div className="text-slate-400">
                Contract Price: {scenarioRes.base_contract_price} → {scenarioRes.scenario_contract_price}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
