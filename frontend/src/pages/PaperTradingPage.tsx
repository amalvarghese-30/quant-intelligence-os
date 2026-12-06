import React, { useEffect, useState } from 'react';
import { Wallet, ShieldAlert, PlusCircle, Download, RotateCcw } from 'lucide-react';
import { apiFetch } from '../lib/api';

interface PaperTradingPageProps {
  user: any;
  onRequireAuth: () => void;
}

export const PaperTradingPage: React.FC<PaperTradingPageProps> = ({ user, onRequireAuth }) => {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [subTab, setSubTab] = useState<'trade' | 'positions' | 'orders' | 'risk' | 'journal'>('trade');

  // New account form
  const [newAccName, setNewAccName] = useState('');
  const [newAccCap, setNewAccCap] = useState('100000');
  const [newAccCurr, setNewAccCurr] = useState<'INR' | 'USD'>('INR');

  // Order form
  const [symbol, setSymbol] = useState('RELIANCE.NS');
  const [side, setSide] = useState<'BUY' | 'SELL'>('BUY');
  const [orderType, setOrderType] = useState<'MARKET' | 'LIMIT'>('MARKET');
  const [qty, setQty] = useState('10');
  const [limitPx, setLimitPx] = useState('');
  const [stopLoss, setStopLoss] = useState('');
  const [thesis, setThesis] = useState('');
  const [orderMsg, setOrderMsg] = useState('');

  // Account details
  const [positions, setPositions] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [journal, setJournal] = useState<any[]>([]);
  const [risk, setRisk] = useState<any>(null);
  const [perf, setPerf] = useState<any>(null);

  const loadAccounts = async () => {
    if (!user) return;
    const res = await apiFetch('/paper/accounts');
    const list = res.accounts || [];
    setAccounts(list);
    if (list.length > 0 && (!selectedId || !list.some((a: any) => a.id === selectedId))) {
      setSelectedId(list[0].id);
    }
  };

  const loadAccountDetails = async (accId: number) => {
    const [p, o, j, r, pf] = await Promise.all([
      apiFetch(`/paper/accounts/${accId}/positions`),
      apiFetch(`/paper/accounts/${accId}/orders`),
      apiFetch(`/paper/accounts/${accId}/journal`),
      apiFetch(`/paper/accounts/${accId}/risk`),
      apiFetch(`/paper/accounts/${accId}/performance`),
    ]);
    setPositions(p.positions || []);
    setOrders(o.orders || []);
    setJournal(j.entries || []);
    setRisk(r);
    setPerf(pf);
  };

  useEffect(() => {
    loadAccounts();
  }, [user]);

  useEffect(() => {
    if (selectedId && user) {
      loadAccountDetails(selectedId);
    }
  }, [selectedId, user]);

  if (!user) {
    return (
      <div className="p-10 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-center space-y-4">
        <div className="inline-block px-3 py-1 rounded-full bg-amber-500/15 text-amber-400 text-xs font-bold">
          PAPER TRADING — VIRTUAL MONEY
        </div>
        <h2 className="text-xl font-bold">Sign in or Create a Virtual Account</h2>
        <p className="text-sm text-slate-500 max-w-md mx-auto">
          Create a free account to receive ₹1,00,000 (or $100,000) in virtual capital and start practicing with stocks, futures, crude oil & options.
        </p>
        <button onClick={onRequireAuth} className="px-5 py-2.5 rounded-lg bg-sky-600 text-white text-sm font-semibold">
          Create Virtual Account
        </button>
      </div>
    );
  }

  const activeAcc = accounts.find((a) => a.id === selectedId);
  const currSym = activeAcc?.currency === 'USD' ? '$' : '₹';

  const createAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAccName) return;
    await apiFetch('/paper/accounts', {
      method: 'POST',
      body: JSON.stringify({ name: newAccName, currency: newAccCurr, initial_capital: parseFloat(newAccCap) }),
    });
    setNewAccName('');
    loadAccounts();
  };

  const placeOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    setOrderMsg('');
    try {
      const res = await apiFetch('/paper/orders', {
        method: 'POST',
        body: JSON.stringify({
          account_id: selectedId,
          symbol,
          side,
          order_type: orderType,
          quantity: parseFloat(qty),
          limit_price: limitPx ? parseFloat(limitPx) : null,
          stop_loss: stopLoss ? parseFloat(stopLoss) : null,
          thesis,
        }),
      });
      setOrderMsg(
        res.status === 'REJECTED'
          ? `REJECTED: ${res.rejection_reason}`
          : `${res.status}: ${res.side} ${res.quantity} ${res.symbol} @ ${res.avg_fill_price || 'Pending'} (Fees: ${res.fees})`
      );
      await loadAccounts();
      await loadAccountDetails(selectedId);
    } catch (err: any) {
      setOrderMsg(`Error: ${err.message}`);
    }
  };

  const closePos = async (posId: number) => {
    await apiFetch(`/paper/positions/${posId}/close`, { method: 'POST' });
    if (selectedId) {
      await loadAccounts();
      await loadAccountDetails(selectedId);
    }
  };

  const toggleKillSwitch = async () => {
    if (!selectedId || !activeAcc) return;
    await apiFetch(`/paper/accounts/${selectedId}/kill-switch?activate=${!activeAcc.is_kill_switch_active}`, { method: 'POST' });
    await loadAccounts();
    await loadAccountDetails(selectedId);
  };

  const deposit = async () => {
    if (!selectedId) return;
    await apiFetch(`/paper/accounts/${selectedId}/deposit`, {
      method: 'POST',
      body: JSON.stringify({ amount: 50000, note: 'Virtual top-up' }),
    });
    await loadAccounts();
  };

  const resetAcc = async () => {
    if (!selectedId) return;
    if (!confirm('Reset this virtual account? Current history will be archived.')) return;
    const res = await apiFetch(`/paper/accounts/${selectedId}/reset`, { method: 'POST' });
    setSelectedId(res.new_account_id);
    await loadAccounts();
  };

  return (
    <div className="space-y-6">
      {/* Prominent Virtual Money Banner */}
      <div className="p-3.5 rounded-xl bg-amber-500/15 border border-amber-500/40 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Wallet className="w-5 h-5 text-amber-400" />
          <div>
            <span className="text-xs font-extrabold uppercase tracking-wider text-amber-400">
              PAPER TRADING — VIRTUAL MONEY
            </span>
            <p className="text-xs text-slate-300">
              No real money or live broker orders. Simulated fills include fees & slippage.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedId || ''}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-semibold"
          >
            {accounts.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name} ({a.currency} {a.total_equity.toLocaleString()})
              </option>
            ))}
          </select>
          <button onClick={deposit} className="px-2.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">
            +50k Virtual
          </button>
          <button onClick={resetAcc} className="p-1.5 rounded-lg bg-slate-800 text-slate-300 hover:text-white" title="Reset Account">
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Account Wallet Summary */}
      {activeAcc && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="text-[11px] text-slate-500">Total Equity</div>
            <div className="text-lg font-bold font-mono">{currSym}{activeAcc.total_equity.toLocaleString()}</div>
          </div>
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="text-[11px] text-slate-500">Available Cash</div>
            <div className="text-lg font-bold font-mono">{currSym}{activeAcc.available_balance.toLocaleString()}</div>
          </div>
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="text-[11px] text-slate-500">Used Margin</div>
            <div className="text-lg font-bold font-mono">{currSym}{activeAcc.used_margin.toLocaleString()}</div>
          </div>
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="text-[11px] text-slate-500">Realised P&L</div>
            <div className={`text-lg font-bold font-mono ${activeAcc.realised_pnl >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
              {activeAcc.realised_pnl >= 0 ? '+' : ''}{currSym}{activeAcc.realised_pnl.toLocaleString()}
            </div>
          </div>
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
            <div className="text-[11px] text-slate-500">Win Rate / PF</div>
            <div className="text-base font-bold font-mono">{perf?.win_rate_pct ?? 0}% / {perf?.profit_factor ?? 0}</div>
          </div>
          <div className="p-3.5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex flex-col justify-between">
            <div className="text-[11px] text-slate-500">Kill Switch</div>
            <button
              onClick={toggleKillSwitch}
              className={`mt-1 px-2.5 py-1 rounded text-xs font-bold ${
                activeAcc.is_kill_switch_active ? 'bg-rose-600 text-white' : 'bg-emerald-600/20 text-emerald-400'
              }`}
            >
              {activeAcc.is_kill_switch_active ? 'ACTIVE (HALTED)' : 'ARMED (OK)'}
            </button>
          </div>
        </div>
      )}

      {/* Sub-Navigation */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
        {[
          ['trade', 'Place Paper Trade & Accounts'],
          ['positions', `Open Positions (${positions.filter((p) => p.is_open).length})`],
          ['orders', `Orders (${orders.length})`],
          ['risk', 'Risk Monitor'],
          ['journal', `Trade Journal (${journal.length})`],
        ].map(([k, label]) => (
          <button
            key={k}
            onClick={() => setSubTab(k as any)}
            className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold ${
              subTab === k ? 'bg-sky-600 text-white' : 'text-slate-500 hover:bg-slate-200 dark:hover:bg-slate-800'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {subTab === 'trade' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form onSubmit={placeOrder} className="lg:col-span-2 p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-4">
            <h2 className="text-base font-bold">Place Simulated Paper Order</h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs mb-1">Instrument</label>
                <select value={symbol} onChange={(e) => setSymbol(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
                  <option value="RELIANCE.NS">RELIANCE.NS</option>
                  <option value="TCS.NS">TCS.NS</option>
                  <option value="NIFTY50">NIFTY50</option>
                  <option value="MCX_CRUDEOIL">MCX_CRUDEOIL</option>
                  <option value="MCX_CRUDEOILM">MCX_CRUDEOILM</option>
                  <option value="WTI">WTI</option>
                  <option value="GOLD">GOLD</option>
                  <option value="AAPL">AAPL</option>
                </select>
              </div>
              <div>
                <label className="block text-xs mb-1">Side</label>
                <select value={side} onChange={(e) => setSide(e.target.value as any)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
                  <option value="BUY">BUY</option>
                  <option value="SELL">SELL</option>
                </select>
              </div>
              <div>
                <label className="block text-xs mb-1">Order Type</label>
                <select value={orderType} onChange={(e) => setOrderType(e.target.value as any)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
                  <option value="MARKET">MARKET</option>
                  <option value="LIMIT">LIMIT</option>
                </select>
              </div>
              <div>
                <label className="block text-xs mb-1">Quantity / Lots</label>
                <input type="number" step="1" min="1" value={qty} onChange={(e) => setQty(e.target.value)} className="w-full px-2.5 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {orderType === 'LIMIT' && (
                <input type="number" step="0.05" placeholder="Limit Price" value={limitPx} onChange={(e) => setLimitPx(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
              )}
              <input type="number" step="0.05" placeholder="Stop-Loss (optional)" value={stopLoss} onChange={(e) => setStopLoss(e.target.value)} className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
              <input type="text" placeholder="Trade thesis / note" value={thesis} onChange={(e) => setThesis(e.target.value)} className="sm:col-span-2 px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
            </div>
            <button type="submit" className={`px-5 py-2.5 rounded-lg text-white text-xs font-bold ${side === 'BUY' ? 'bg-emerald-600 hover:bg-emerald-500' : 'bg-rose-600 hover:bg-rose-500'}`}>
              Submit Simulated {side} Order
            </button>
            {orderMsg && <p className="text-xs p-2.5 rounded-lg bg-slate-100 dark:bg-slate-800">{orderMsg}</p>}
          </form>

          <form onSubmit={createAccount} className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
            <h2 className="text-base font-bold flex items-center gap-2">
              <PlusCircle className="w-4 h-4 text-sky-500" /> New Virtual Portfolio
            </h2>
            <input type="text" required placeholder="e.g. MCX Crude Practice" value={newAccName} onChange={(e) => setNewAccName(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
            <div className="flex gap-2">
              <input type="number" required value={newAccCap} onChange={(e) => setNewAccCap(e.target.value)} className="flex-1 px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs" />
              <select value={newAccCurr} onChange={(e) => setNewAccCurr(e.target.value as any)} className="px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-300 dark:border-slate-700 text-xs">
                <option value="INR">INR (₹)</option>
                <option value="USD">USD ($)</option>
              </select>
            </div>
            <button type="submit" className="w-full py-2 rounded-lg bg-sky-600 text-white text-xs font-semibold">
              Create Portfolio
            </button>
          </form>
        </div>
      )}

      {subTab === 'positions' && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-500 text-left">
                <th className="py-2">Symbol</th>
                <th className="py-2">Side</th>
                <th className="py-2">Qty</th>
                <th className="py-2">Entry</th>
                <th className="py-2">Margin</th>
                <th className="py-2">Status</th>
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((p) => (
                <tr key={p.id} className="border-b border-slate-800/40">
                  <td className="py-2 font-bold">{p.symbol}</td>
                  <td className={`py-2 font-semibold ${p.side === 'LONG' ? 'text-emerald-500' : 'text-rose-500'}`}>{p.side}</td>
                  <td className="py-2 font-mono">{p.quantity}</td>
                  <td className="py-2 font-mono">{p.avg_entry_price}</td>
                  <td className="py-2 font-mono">{p.margin_used}</td>
                  <td className="py-2">{p.is_open ? 'OPEN' : `CLOSED (P&L ${p.realised_pnl})`}</td>
                  <td className="py-2">
                    {p.is_open && (
                      <button onClick={() => closePos(p.id)} className="px-2.5 py-1 rounded bg-rose-600 text-white text-[11px] font-semibold">
                        Close
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'orders' && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-500 text-left">
                <th className="py-2">ID</th>
                <th className="py-2">Symbol</th>
                <th className="py-2">Side</th>
                <th className="py-2">Type</th>
                <th className="py-2">Qty</th>
                <th className="py-2">Fill Px</th>
                <th className="py-2">Fees</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} className="border-b border-slate-800/40">
                  <td className="py-2 font-mono">#{o.id}</td>
                  <td className="py-2 font-bold">{o.symbol}</td>
                  <td className={o.side === 'BUY' ? 'text-emerald-500' : 'text-rose-500'}>{o.side}</td>
                  <td className="py-2">{o.order_type}</td>
                  <td className="py-2 font-mono">{o.quantity}</td>
                  <td className="py-2 font-mono">{o.avg_fill_price || '—'}</td>
                  <td className="py-2 font-mono">{o.fees}</td>
                  <td className="py-2 font-semibold">{o.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'risk' && risk && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3 text-xs">
          <h2 className="text-base font-bold flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 text-amber-500" /> Active Risk Rules
          </h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">Max Drawdown: <strong>{risk.config.max_drawdown_pct}%</strong></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">Max Position Size: <strong>{risk.config.max_position_size_pct}%</strong></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">Max Margin Util: <strong>{risk.config.max_margin_utilization_pct}%</strong></div>
            <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60">Max Concurrent Pos: <strong>{risk.config.max_concurrent_positions}</strong></div>
          </div>
        </div>
      )}

      {subTab === 'journal' && (
        <div className="p-5 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 space-y-3">
          <div className="flex justify-between items-center">
            <h2 className="text-base font-bold">Simulated Trade Journal</h2>
            {selectedId && (
              <a
                href={`/api/paper/accounts/${selectedId}/journal/export`}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 text-white text-xs font-semibold"
              >
                <Download className="w-3.5 h-3.5" /> Export CSV
              </a>
            )}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-500 text-left">
                  <th className="py-2">Symbol</th>
                  <th className="py-2">Side</th>
                  <th className="py-2">Entry</th>
                  <th className="py-2">Exit</th>
                  <th className="py-2">Realised P&L</th>
                  <th className="py-2">Thesis</th>
                </tr>
              </thead>
              <tbody>
                {journal.map((j) => (
                  <tr key={j.id} className="border-b border-slate-800/40">
                    <td className="py-2 font-bold">{j.symbol}</td>
                    <td className="py-2">{j.side}</td>
                    <td className="py-2 font-mono">{j.entry_price}</td>
                    <td className="py-2 font-mono">{j.exit_price ?? 'Open'}</td>
                    <td className={`py-2 font-mono font-bold ${j.realised_pnl >= 0 ? 'text-emerald-500' : 'text-rose-500'}`}>
                      {j.realised_pnl}
                    </td>
                    <td className="py-2 text-slate-400">{j.thesis || '—'}</td>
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
