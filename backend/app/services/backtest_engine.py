"""Strategy Lab & Backtesting Engine.
Prevents look-ahead bias (executes signals on next bar open).
Includes brokerage, slippage, contract multipliers, walk-forward split, and Monte Carlo bootstrap.
"""
import math
from typing import Any, Dict, List
import numpy as np
import pandas as pd


def run_backtest(
    candles: List[Dict[str, Any]],
    strategy_type: str = "sma_crossover",
    params: Dict[str, Any] | None = None,
    initial_capital: float = 100000.0,
    position_size_pct: float = 20.0,
    commission_pct: float = 0.05,
    slippage_bps: float = 5.0,
    stop_loss_pct: float = 0.0,
    take_profit_pct: float = 0.0,
    contract_multiplier: float = 1.0,
    run_monte_carlo: bool = True,
) -> Dict[str, Any]:
    if not candles or len(candles) < 30:
        raise ValueError("At least 30 bars of historical data are required for backtesting.")

    params = params or {}
    df = pd.DataFrame(candles).copy()
    for col in ("open", "high", "low", "close"):
        df[col] = df[col].astype(float)
    close = df["close"]

    # Generate signal series (1 = long entry, -1 = exit/short, 0 = hold)
    signal = pd.Series(0, index=df.index)
    if strategy_type == "sma_crossover":
        fast = int(params.get("fast_period", 10))
        slow = int(params.get("slow_period", 30))
        sma_f = close.rolling(fast).mean()
        sma_s = close.rolling(slow).mean()
        signal = np.where(sma_f > sma_s, 1, -1)
    elif strategy_type == "rsi_mean_reversion":
        period = int(params.get("rsi_period", 14))
        oversold = float(params.get("oversold", 30))
        overbought = float(params.get("overbought", 70))
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(period).mean()
        loss = (-delta.clip(upper=0)).rolling(period).mean().replace(0, np.nan)
        rsi = (100 - (100 / (1 + gain / loss))).fillna(50.0)
        sig = np.zeros(len(df))
        pos_state = 0
        for i in range(len(df)):
            if rsi.iloc[i] <= oversold:
                pos_state = 1
            elif rsi.iloc[i] >= overbought:
                pos_state = -1
            sig[i] = pos_state
        signal = sig
    elif strategy_type == "breakout_atr":
        lookback = int(params.get("lookback", 20))
        roll_high = df["high"].rolling(lookback).max().shift(1)
        roll_low = df["low"].rolling(lookback).min().shift(1)
        sig = np.zeros(len(df))
        pos_state = 0
        for i in range(len(df)):
            if pd.notna(roll_high.iloc[i]) and close.iloc[i] > roll_high.iloc[i]:
                pos_state = 1
            elif pd.notna(roll_low.iloc[i]) and close.iloc[i] < roll_low.iloc[i]:
                pos_state = -1
            sig[i] = pos_state
        signal = sig
    elif strategy_type == "macd_trend":
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        macd = ema12 - ema26
        sig_line = macd.ewm(span=9, adjust=False).mean()
        signal = np.where(macd > sig_line, 1, -1)
    else:
        raise ValueError(f"Unsupported strategy_type: {strategy_type}")

    df["signal"] = signal

    # Event-driven bar-by-bar simulation (signal at bar i-1 executes at bar i open!)
    cash = initial_capital
    position_qty = 0.0
    entry_price = 0.0
    entry_time = ""
    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []
    slip_frac = slippage_bps / 10000.0
    comm_frac = commission_pct / 100.0

    for i in range(1, len(df)):
        bar = df.iloc[i]
        prev_sig = int(df["signal"].iloc[i - 1])
        open_px = float(bar["open"])
        high_px = float(bar["high"])
        low_px = float(bar["low"])
        close_px = float(bar["close"])
        ts = str(bar["timestamp"])

        # Check intrabar stop-loss / take-profit if in position
        if position_qty > 0:
            exited = False
            exit_px = close_px
            exit_reason = ""
            if stop_loss_pct > 0 and low_px <= entry_price * (1.0 - stop_loss_pct / 100.0):
                exit_px = entry_price * (1.0 - stop_loss_pct / 100.0) * (1.0 - slip_frac)
                exit_reason = "Stop-Loss"
                exited = True
            elif take_profit_pct > 0 and high_px >= entry_price * (1.0 + take_profit_pct / 100.0):
                exit_px = entry_price * (1.0 + take_profit_pct / 100.0) * (1.0 - slip_frac)
                exit_reason = "Take-Profit"
                exited = True
            elif prev_sig <= 0:
                exit_px = open_px * (1.0 - slip_frac)
                exit_reason = "Signal Exit"
                exited = True

            if exited:
                gross = (exit_px - entry_price) * position_qty * contract_multiplier
                exit_fee = exit_px * position_qty * contract_multiplier * comm_frac
                cash += exit_px * position_qty * contract_multiplier - exit_fee
                net_pnl = gross - exit_fee - entry_fee_paid
                trades.append({
                    "entry_time": entry_time,
                    "exit_time": ts,
                    "side": "LONG",
                    "quantity": round(position_qty, 4),
                    "entry_price": round(entry_price, 4),
                    "exit_price": round(exit_px, 4),
                    "fees": round(entry_fee_paid + exit_fee, 2),
                    "net_pnl": round(net_pnl, 2),
                    "return_pct": round((net_pnl / (entry_price * position_qty * contract_multiplier)) * 100, 2) if entry_price else 0.0,
                    "exit_reason": exit_reason,
                })
                position_qty = 0.0
                entry_price = 0.0

        # Enter long if flat and prev_sig == 1
        if position_qty == 0.0 and prev_sig == 1:
            exec_px = open_px * (1.0 + slip_frac)
            alloc = cash * (position_size_pct / 100.0)
            denom = exec_px * contract_multiplier * (1.0 + comm_frac)
            if denom > 0 and alloc > 0:
                qty = alloc / denom
                entry_fee_paid = exec_px * qty * contract_multiplier * comm_frac
                cash -= exec_px * qty * contract_multiplier + entry_fee_paid
                position_qty = qty
                entry_price = exec_px
                entry_time = ts

        mtm_equity = cash + position_qty * close_px * contract_multiplier
        equity_curve.append({"timestamp": ts, "equity": round(mtm_equity, 2)})

    # Close any open position at last bar close for reporting
    if position_qty > 0:
        last_close = float(df["close"].iloc[-1]) * (1.0 - slip_frac)
        exit_fee = last_close * position_qty * contract_multiplier * comm_frac
        gross = (last_close - entry_price) * position_qty * contract_multiplier
        net_pnl = gross - exit_fee - entry_fee_paid
        trades.append({
            "entry_time": entry_time,
            "exit_time": str(df["timestamp"].iloc[-1]),
            "side": "LONG",
            "quantity": round(position_qty, 4),
            "entry_price": round(entry_price, 4),
            "exit_price": round(last_close, 4),
            "fees": round(entry_fee_paid + exit_fee, 2),
            "net_pnl": round(net_pnl, 2),
            "return_pct": round((net_pnl / (entry_price * position_qty * contract_multiplier)) * 100, 2) if entry_price else 0.0,
            "exit_reason": "End of Test",
        })

    eq_series = pd.Series([e["equity"] for e in equity_curve])
    running_max = eq_series.cummax()
    dd_series = ((eq_series - running_max) / running_max.replace(0, np.nan)) * 100.0
    max_dd_pct = round(abs(float(dd_series.min())), 2) if not dd_series.empty else 0.0

    for idx, pt in enumerate(equity_curve):
        pt["drawdown_pct"] = round(float(dd_series.iloc[idx]), 2) if idx < len(dd_series) else 0.0

    final_equity = float(eq_series.iloc[-1]) if not eq_series.empty else initial_capital
    net_profit = round(final_equity - initial_capital, 2)
    total_return_pct = round(((final_equity - initial_capital) / initial_capital) * 100.0, 2)

    # Daily/bar returns for Sharpe & Sortino
    bar_rets = eq_series.pct_change().dropna()
    sharpe = 0.0
    sortino = 0.0
    if len(bar_rets) > 2 and bar_rets.std() > 0:
        sharpe = round(float((bar_rets.mean() / bar_rets.std()) * math.sqrt(252)), 2)
        downside = bar_rets[bar_rets < 0]
        if len(downside) > 0 and downside.std() > 0:
            sortino = round(float((bar_rets.mean() / downside.std()) * math.sqrt(252)), 2)

    years = max(len(df) / 252.0, 1 / 252.0)
    cagr_pct = round((((final_equity / initial_capital) ** (1.0 / years)) - 1.0) * 100.0, 2) if final_equity > 0 else -100.0
    calmar = round(cagr_pct / max_dd_pct, 2) if max_dd_pct > 0 else 0.0

    wins = [t["net_pnl"] for t in trades if t["net_pnl"] > 0]
    losses = [t["net_pnl"] for t in trades if t["net_pnl"] <= 0]
    gross_profit = round(sum(wins), 2)
    gross_loss = round(abs(sum(losses)), 2)
    win_rate = round((len(wins) / len(trades)) * 100.0, 2) if trades else 0.0
    profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.9 if gross_profit > 0 else 0.0)
    avg_win = round(sum(wins) / len(wins), 2) if wins else 0.0
    avg_loss = round(sum(losses) / len(losses), 2) if losses else 0.0
    expectancy = round(sum(t["net_pnl"] for t in trades) / len(trades), 2) if trades else 0.0

    # Walk-forward 70/30 In-Sample vs Out-of-Sample split
    split_idx = int(len(eq_series) * 0.7)
    in_sample_ret = round(((eq_series.iloc[split_idx] - initial_capital) / initial_capital) * 100, 2) if split_idx > 0 else 0.0
    oos_ret = round(((final_equity - eq_series.iloc[split_idx]) / eq_series.iloc[split_idx]) * 100, 2) if split_idx < len(eq_series) and eq_series.iloc[split_idx] > 0 else 0.0

    # Monte Carlo Bootstrap
    mc_summary = None
    if run_monte_carlo and len(trades) >= 3:
        pnls = np.array([t["net_pnl"] for t in trades])
        rng = np.random.default_rng(42)
        finals = []
        max_dds = []
        for _ in range(300):
            sampled = rng.choice(pnls, size=len(pnls), replace=True)
            path = initial_capital + np.cumsum(sampled)
            peaks = np.maximum.accumulate(np.insert(path, 0, initial_capital))[1:]
            dds = ((path - peaks) / peaks) * 100.0
            finals.append(float(path[-1]))
            max_dds.append(abs(float(np.min(dds))))
        mc_summary = {
            "simulations": 300,
            "p5_final_equity": round(float(np.percentile(finals, 5)), 2),
            "p50_final_equity": round(float(np.percentile(finals, 50)), 2),
            "p95_final_equity": round(float(np.percentile(finals, 95)), 2),
            "p95_max_drawdown_pct": round(float(np.percentile(max_dds, 95)), 2),
        }

    return {
        "metrics": {
            "initial_capital": round(initial_capital, 2),
            "final_capital": round(final_equity, 2),
            "net_pnl": net_profit,
            "total_return_pct": total_return_pct,
            "cagr_pct": cagr_pct,
            "gross_profit": gross_profit,
            "gross_loss": gross_loss,
            "sharpe_ratio": sharpe,
            "sortino_ratio": sortino,
            "max_drawdown_pct": max_dd_pct,
            "calmar_ratio": calmar,
            "win_rate_pct": win_rate,
            "profit_factor": profit_factor,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "expectancy": expectancy,
            "total_trades": len(trades),
            "in_sample_return_pct": in_sample_ret,
            "out_of_sample_return_pct": oos_ret,
        },
        "monte_carlo": mc_summary,
        "equity_curve": equity_curve,
        "trades": trades,
        "execution_assumptions": {
            "fill_model": "Next-bar Open + Slippage (prevents look-ahead bias)",
            "commission_pct": commission_pct,
            "slippage_bps": slippage_bps,
            "contract_multiplier": contract_multiplier,
        },
    }
