import React, { useEffect, useState } from 'react';
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, BarChart, Bar } from 'recharts';
import { Search, Upload, SlidersHorizontal, Download } from 'lucide-react';
import { apiFetch } from '../lib/api';
import { FreshnessBadge } from '../components/FreshnessBadge';

interface MarketsPageProps {
  selectedSymbol: string;
  onSelectSymbol: (s: string) => void;
}

export const MarketsPage: React.FC<MarketsPageProps> = ({ selectedSymbol, onSelectSymbol }) => {
  const [instruments, setInstruments] = useState<any[]>([]);
  const [analysis, setAnalysis] = useState<any>(null);
  const [period, setPeriod] = useState('6mo');
  const [interval, setIntervalVal] = useState('1d');
  const [showSma, setShowSma] = useState(true);
  const [loading, setLoading] = useState(false);

  // Screener
  const [screenerRows, setScreenerRows] = useState<any[]>([]);
  const [screenerLoading, setScreenerLoading] = useState(false);
  const [rsiBelow, setRsiBelow] = useState('');
  const [regimeFilter, setRegimeFilter] = useState('');

  // CSV Import
  const [csvSymbol, setCsvSymbol] = useState('CUSTOM_ASSET');
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvMsg, setCsvMsg] = useState('');

  useEffect(() => {
    apiFetch('/markets/instruments').then((r) => setInstruments(r.instruments || [])).catch(() => {});
  }, []);

  const loadAnalysis = async () => {
    setLoading(true);
    try {
      const res = await apiFetch(`/markets/instruments/${encodeURIComponent(selectedSymbol)}/analysis?period=${period}&interval=${interval}`);
      setAnalysis(res);
    } catch {
      setAnalysis(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalysis();
  }, [selectedSymbol, period, interval]);

  const runScreener = async () => {
    setScreenerLoading(true);
    try {
      const params = new URLSearchParams();
      if (rsiBelow) params.append('rsi_below', rsiBelow);
      if (regimeFilter) params.append('regime', regimeFilter);
      const res = await apiFetch(`/markets/screener?${params.toString()}`);
      setScreenerRows(res.results || []);
    } finally {
      setScreenerLoading(false);
    }
  };

  const handleCsvUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    const fd = new FormData();
    fd.append('symbol', csvSymbol);
    fd.append('interval', '1d');
    fd.append('file', csvFile);
    try {
      const res = await apiFetch('/markets/csv-import', { method: 'POST', body: fd });
      setCsvMsg(`Imported ${res.rows_imported} rows for ${res.symbol}.`);
      onSelectSymbol(res.symbol);
    } catch (err: any) {
      setCsvMsg(err.message);
    }
  };

  const chartData = (analysis?.market_data?.candles || []).map((c: any, idx: number) => ({
    date: c.timestamp.slice(0, 10),
    close: c.close,
    volume: c.volume,
    sma20: analysis?.technicals?.series?.sma20?.[idx],
    sma50: analysis?.technicals?.series?.sma50?.[idx],
  }));

  const exportCsv = () => {
    if (!chartData.length) return;
    const header = 'date,close,volume,sma20,sma50\n';
    const body = chartData.map((r: any) => `${r.date},${r.close},${r.volume},${r.sma20 ?? ''},${r.sma50 ?? ''}`).join('\n');
    const blob = new Blob([header + body], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${selectedSymbol}_history.csv`;
    a.click();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Markets & Technical Workstation</h1>
          <p className="text-sm text-slate-500">Multi-timeframe analysis, transparent regime rules, market screener & CSV import.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <select
              value={selectedSymbol}
              onChange={(e) => onSelectSymbol(e.target.value)}
              className="pl-9 pr-4 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-sm font-medium"
            >
              {instruments.map((i) => (
                <option key={i.symbol} value={i.symbol}>
                  {i.symbol} — {i.name} ({i.exchange})
                </option>
              ))}
            </select>
          </div>
          <select value={period} onChange={(e) => setPeriod(e.target.value)} className="px-3 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-sm">
            <option value="1mo">1M</option>
            <option value="3mo">3M</option>
            <option value="6mo">6M</option>
            <option value="1y">1Y</option>
            <option value="2y">2Y</option>
          </select>
          <select value={interval} onChange={(e) => setIntervalVal(e.target.value)} className="px-3 py-2 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-sm">
            <option value="1d">1D</option>
            <option value="1h">1H</option>
          </select>
          <button onClick={() => setShowSma((s) => !s)} className={`px-3 py-2 rounded-lg text-xs font-semibold border ${showSma ? 'bg-sky-600 text-white border-sky-600' : 'border-slate-700'}`}>
            SMA 20/50
          </button>
          <button onClick={exportCsv} className="inline-flex items-center gap-1 px-3 py-2 rounded-lg bg-slate-200 dark:bg-slate-800 text-xs font-medium">
            <Download className="w-3.5 h-3.5" /> CSV
          </button>
        </div>
      </div>

      {/* Price & Technicals Card */}
      <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold">{analysis?.instrument?.name || selectedSymbol}</h2>
              <FreshnessBadge freshness={analysis?.market_data?.freshness} />
              {analysis?.technicals?.regime && (
                <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-500/15 text-indigo-400 border border-indigo-500/30">
                  Regime: {analysis.technicals.regime}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Source: {analysis?.market_data?.source || 'loading'} • {analysis?.market_data?.note}
            </p>
          </div>
          <div className="text-right">
            <div className="text-2xl font-bold font-mono">
              {analysis?.market_data?.last_price != null ? analysis.market_data.last_price.toLocaleString() : 'Unavailable'}
            </div>
            <div className="text-xs text-slate-500">
              Lot: {analysis?.instrument?.lot_size} • Multiplier: {analysis?.instrument?.contract_multiplier} • {analysis?.instrument?.unit_label}
            </div>
          </div>
        </div>

        {loading ? (
          <div className="h-72 rounded-lg bg-slate-100 dark:bg-slate-800 animate-pulse" />
        ) : chartData.length > 0 ? (
          <div className="space-y-4">
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.3} />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} minTickGap={25} />
                  <YAxis domain={['auto', 'auto']} tick={{ fontSize: 11 }} width={65} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Line type="monotone" dataKey="close" stroke="#38bdf8" strokeWidth={2} dot={false} name="Close" />
                  {showSma && <Line type="monotone" dataKey="sma20" stroke="#f59e0b" strokeWidth={1.5} dot={false} name="SMA 20" />}
                  {showSma && <Line type="monotone" dataKey="sma50" stroke="#a855f7" strokeWidth={1.5} dot={false} name="SMA 50" />}
                </LineChart>
              </ResponsiveContainer>
            </div>
            <div className="h-24 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="date" hide />
                  <YAxis hide />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="volume" fill="#475569" name="Volume" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : (
          <div className="p-8 text-center text-sm text-slate-500 border border-dashed border-slate-700 rounded-xl">
            Price history unavailable for {selectedSymbol}. Use the CSV Import tool below to load historical data.
          </div>
        )}

        {analysis?.technicals?.available && (
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 pt-2">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">RSI (14)</div>
              <div className="text-base font-bold font-mono">{analysis.technicals.latest.rsi14}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">ADX (14)</div>
              <div className="text-base font-bold font-mono">{analysis.technicals.latest.adx14}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">ATR (14)</div>
              <div className="text-base font-bold font-mono">{analysis.technicals.latest.atr14 ?? 'N/A'}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">HV (20d Ann.)</div>
              <div className="text-base font-bold font-mono">{analysis.technicals.latest.hv20_pct ?? 'N/A'}%</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">Support (20d)</div>
              <div className="text-base font-bold font-mono text-emerald-500">{analysis.technicals.latest.support_20}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">
              <div className="text-[11px] text-slate-500">Resistance (20d)</div>
              <div className="text-base font-bold font-mono text-rose-500">{analysis.technicals.latest.resistance_20}</div>
            </div>
          </div>
        )}

        {analysis?.technicals?.summary && (
          <div className="p-3 rounded-lg bg-sky-500/10 border border-sky-500/20 text-xs text-slate-300">
            <span className="font-semibold text-sky-400">Computed Observation: </span>
            {analysis.technicals.summary}
          </div>
        )}
      </div>

      {/* Market Screener & CSV Import */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold flex items-center gap-2">
              <SlidersHorizontal className="w-4 h-4 text-sky-500" /> Research Screener
            </h2>
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="number"
                placeholder="RSI below (e.g. 35)"
                value={rsiBelow}
                onChange={(e) => setRsiBelow(e.target.value)}
                className="w-36 px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
              />
              <select
                value={regimeFilter}
                onChange={(e) => setRegimeFilter(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
              >
                <option value="">All Regimes</option>
                <option value="Trending">Trending</option>
                <option value="Range-bound">Range-bound</option>
                <option value="High volatility">High volatility</option>
              </select>
              <button onClick={runScreener} disabled={screenerLoading} className="px-3 py-1.5 rounded-lg bg-sky-600 text-white text-xs font-semibold">
                {screenerLoading ? 'Scanning...' : 'Run Scan'}
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 text-left">
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Price</th>
                  <th className="py-2">Change</th>
                  <th className="py-2">RSI(14)</th>
                  <th className="py-2">ADX(14)</th>
                  <th className="py-2">Regime</th>
                </tr>
              </thead>
              <tbody>
                {screenerRows.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="py-6 text-center text-slate-500">
                      Click "Run Scan" to filter instruments by technical conditions.
                    </td>
                  </tr>
                ) : (
                  screenerRows.map((r) => (
                    <tr
                      key={r.symbol}
                      onClick={() => onSelectSymbol(r.symbol)}
                      className="border-b border-slate-100 dark:border-slate-800/60 hover:bg-slate-50 dark:hover:bg-slate-800/40 cursor-pointer"
                    >
                      <td className="py-2 font-semibold">{r.symbol}</td>
                      <td className="py-2 font-mono">{r.price}</td>
                      <td className={`py-2 font-mono ${r.pct_change >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                        {r.pct_change >= 0 ? '+' : ''}{r.pct_change}%
                      </td>
                      <td className="py-2 font-mono">{r.rsi14}</td>
                      <td className="py-2 font-mono">{r.adx14}</td>
                      <td className="py-2">{r.regime}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <h2 className="text-base font-bold flex items-center gap-2">
            <Upload className="w-4 h-4 text-sky-500" /> CSV Data Import
          </h2>
          <p className="text-xs text-slate-500">
            Upload OHLCV CSV (columns: timestamp/date, open, high, low, close, volume) into local Parquet storage.
          </p>
          <form onSubmit={handleCsvUpload} className="space-y-3">
            <input
              type="text"
              value={csvSymbol}
              onChange={(e) => setCsvSymbol(e.target.value)}
              placeholder="Symbol (e.g. MCX_CRUDEOIL)"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs"
            />
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="w-full text-xs"
            />
            <button type="submit" className="w-full py-2 rounded-lg bg-slate-800 dark:bg-sky-600 text-white text-xs font-semibold">
              Import into Parquet
            </button>
            {csvMsg && <p className="text-xs text-emerald-500">{csvMsg}</p>}
          </form>
        </div>
      </div>
    </div>
  );
};
