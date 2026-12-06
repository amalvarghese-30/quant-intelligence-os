import React, { useEffect, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { FlaskConical } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { InfoTooltip } from '../components/InfoTooltip';

export const StrategyBacktestPage: React.FC = () => {
  const [symbol, setSymbol] = useState('WTI');
  const [strategyType, setStrategyType] = useState('sma_crossover');
  const [period, setPeriod] = useState('2y');
  const [initialCapital, setInitialCapital] = useState('100000');
  const [commission, setCommission] = useState('0.05');
  const [slippage, setSlippage] = useState('5');
  const [stopLoss, setStopLoss] = useState('3');
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    apiFetch('/backtest/history').then((r) => setHistory(r.runs || [])).catch(() => {});
  }, []);

  const run = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await apiFetch('/backtest/run', {
        method: 'POST',
        body: JSON.stringify({
          name: `${symbol} ${strategyType}`,
          symbol,
          period,
          interval: '1d',
          strategy_type: strategyType,
          initial_capital: parseFloat(initialCapital),
          commission_pct: parseFloat(commission),
          slippage_bps: parseFloat(slippage),
          stop_loss_pct: parseFloat(stopLoss),
          run_monte_carlo: true,
        }),
      });
      setResult(res);
      apiFetch('/backtest/history').then((r) => setHistory(r.runs || [])).catch(() => {});
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <FlaskConical className="w-6 h-6 text-indigo-500" /> Strategy Lab & Backtesting Engine
        </h1>
        <p className="text-sm text-slate-500">
          Next-bar open execution (prevents look-ahead bias), brokerage + slippage modeling, walk-forward split & Monte Carlo bootstrap.
        </p>
      </div>

      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          <div>
            <label className="block text-xs mb-1">Symbol</label>
            <select value={symbol} onChange={(e) => setSymbol(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
              <option value="WTI">WTI (Crude)</option>
              <option value="BRENT">BRENT</option>
              <option value="NIFTY50">NIFTY 50</option>
              <option value="RELIANCE.NS">RELIANCE.NS</option>
              <option value="GOLD">GOLD</option>
              <option value="AAPL">AAPL</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Strategy Template</label>
            <select value={strategyType} onChange={(e) => setStrategyType(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
              <option value="sma_crossover">SMA Crossover (10/30)</option>
              <option value="rsi_mean_reversion">RSI Mean Reversion</option>
              <option value="breakout_atr">20-Day Breakout</option>
              <option value="macd_trend">MACD Trend</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Period</label>
            <select value={period} onChange={(e) => setPeriod(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
              <option value="1y">1 Year</option>
              <option value="2y">2 Years</option>
              <option value="5y">5 Years</option>
            </select>
          </div>
          <div>
            <label className="block text-xs mb-1">Capital</label>
            <input type="number" value={initialCapital} onChange={(e) => setInitialCapital(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div>
            <label className="block text-xs mb-1">Fee (%) / Slip (bps)</label>
            <div className="flex gap-1">
              <input type="number" step="0.01" value={commission} onChange={(e) => setCommission(e.target.value)} className="w-1/2 px-2 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
              <input type="number" value={slippage} onChange={(e) => setSlippage(e.target.value)} className="w-1/2 px-2 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
            </div>
          </div>
          <div>
            <label className="block text-xs mb-1">Stop-Loss (%)</label>
            <input type="number" step="0.5" value={stopLoss} onChange={(e) => setStopLoss(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
          </div>
          <div className="flex items-end">
            <button onClick={run} disabled={loading} className="w-full py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold disabled:opacity-50">
              {loading ? 'Running...' : 'Run Backtest'}
            </button>
          </div>
        </div>
        {error && <p className="text-xs text-rose-500">{error}</p>}
      </div>

      {result && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500">Net Return</div>
              <div className={`text-lg font-bold font-mono ${result.metrics.total_return_pct >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                {result.metrics.total_return_pct >= 0 ? '+' : ''}{result.metrics.total_return_pct}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500 flex items-center">Sharpe Ratio <InfoTooltip term="Sharpe Ratio" /></div>
              <div className="text-lg font-bold font-mono">{result.metrics.sharpe_ratio}</div>
            </div>
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500 flex items-center">Max Drawdown <InfoTooltip term="Drawdown" /></div>
              <div className="text-lg font-bold font-mono text-rose-500">-{result.metrics.max_drawdown_pct}%</div>
            </div>
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500">Win Rate / PF</div>
              <div className="text-lg font-bold font-mono">{result.metrics.win_rate_pct}% / {result.metrics.profit_factor}</div>
            </div>
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500">In-Sample / OOS</div>
              <div className="text-sm font-bold font-mono">{result.metrics.in_sample_return_pct}% / {result.metrics.out_of_sample_return_pct}%</div>
            </div>
            <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <div className="text-[11px] text-slate-500">Trades</div>
              <div className="text-lg font-bold font-mono">{result.metrics.total_trades}</div>
            </div>
          </div>

          <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
            <h2 className="text-sm font-bold">Equity Curve ({result.execution_assumptions.fill_model})</h2>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={result.equity_curve}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="timestamp" tickFormatter={(v) => String(v).slice(0, 10)} tick={{ fontSize: 10 }} minTickGap={30} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} width={70} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Area type="monotone" dataKey="equity" stroke="#6366f1" fill="#6366f1" fillOpacity={0.18} strokeWidth={2} name="Equity" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            {result.monte_carlo && (
              <div className="p-3 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs flex flex-wrap gap-4">
                <span className="font-semibold text-indigo-400">Monte Carlo ({result.monte_carlo.simulations} runs):</span>
                <span>P5 Equity: <strong className="font-mono">{result.monte_carlo.p5_final_equity}</strong></span>
                <span>Median Equity: <strong className="font-mono">{result.monte_carlo.p50_final_equity}</strong></span>
                <span>P95 Equity: <strong className="font-mono">{result.monte_carlo.p95_final_equity}</strong></span>
                <span>P95 Max DD: <strong className="font-mono text-rose-400">-{result.monte_carlo.p95_max_drawdown_pct}%</strong></span>
              </div>
            )}
          </div>
        </div>
      )}

      {history.length > 0 && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-bold mb-3">Saved Backtest Runs</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-500 text-left">
                  <th className="py-2">Name</th>
                  <th className="py-2">Return</th>
                  <th className="py-2">Sharpe</th>
                  <th className="py-2">Max DD</th>
                  <th className="py-2">Trades</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id} className="border-b border-slate-800/40">
                    <td className="py-2 font-medium">{h.name}</td>
                    <td className="py-2 font-mono">{h.metrics.total_return_pct}%</td>
                    <td className="py-2 font-mono">{h.metrics.sharpe_ratio}</td>
                    <td className="py-2 font-mono text-rose-400">-{h.metrics.max_drawdown_pct}%</td>
                    <td className="py-2 font-mono">{h.metrics.total_trades}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
