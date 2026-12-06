"""Options & Derivatives Pricing Engine.
Implements:
- Black-76 (options on futures, e.g. WTI/Brent/MCX Crude Oil)
- Black-Scholes-Merton (spot equities & indices)
- Bachelier / Normal model (handles negative or near-zero futures prices)
- Implied Volatility solver (Brent's method)
- Multi-leg Strategy Payoff, Breakevens, Max Profit/Loss & Scenario Matrix
"""
import math
from typing import Any, Dict, List, Literal, Optional
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm
import yfinance as yf


def black76_price_greeks(
    F: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    option_type: Literal["call", "put"] = "call",
) -> Dict[str, float]:
    """Black-76 pricing and Greeks for options on futures."""
    if F <= 0 or K <= 0:
        raise ValueError("Forward F and Strike K must be positive for Black-76. Use Bachelier for non-positive prices.")
    if T <= 0:
        intrinsic = max(F - K, 0.0) if option_type == "call" else max(K - F, 0.0)
        delta = (1.0 if F > K else 0.0) if option_type == "call" else (-1.0 if F < K else 0.0)
        return {"price": intrinsic, "delta": delta, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    if sigma <= 0:
        raise ValueError("Volatility sigma must be positive.")

    sqrt_T = math.sqrt(T)
    df = math.exp(-r * T)
    d1 = (math.log(F / K) + 0.5 * sigma * sigma * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    n_d1 = norm.pdf(d1)

    if option_type == "call":
        price = df * (F * norm.cdf(d1) - K * norm.cdf(d2))
        delta = df * norm.cdf(d1)
        theta_annual = -df * (F * n_d1 * sigma) / (2.0 * sqrt_T) + r * df * (F * norm.cdf(d1) - K * norm.cdf(d2))
    else:
        price = df * (K * norm.cdf(-d2) - F * norm.cdf(-d1))
        delta = df * (norm.cdf(d1) - 1.0)
        theta_annual = -df * (F * n_d1 * sigma) / (2.0 * sqrt_T) + r * df * (K * norm.cdf(-d2) - F * norm.cdf(-d1))

    gamma = df * n_d1 / (F * sigma * sqrt_T)
    vega_1pct = (F * df * n_d1 * sqrt_T) / 100.0  # per 1% vol move
    theta_daily = theta_annual / 365.0
    rho_1pct = (-T * price) / 100.0  # sensitivity to 1% rate change on discounted futures option

    return {
        "price": round(price, 6),
        "delta": round(delta, 6),
        "gamma": round(gamma, 6),
        "theta": round(theta_daily, 6),
        "vega": round(vega_1pct, 6),
        "rho": round(rho_1pct, 6),
    }


def black_scholes_price_greeks(
    S: float,
    K: float,
    T: float,
    r: float,
    sigma: float,
    option_type: Literal["call", "put"] = "call",
    q: float = 0.0,
) -> Dict[str, float]:
    """Black-Scholes-Merton pricing and Greeks for spot equities/indices."""
    if S <= 0 or K <= 0:
        raise ValueError("Spot S and Strike K must be positive for Black-Scholes.")
    if T <= 0:
        intrinsic = max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
        delta = (1.0 if S > K else 0.0) if option_type == "call" else (-1.0 if S < K else 0.0)
        return {"price": intrinsic, "delta": delta, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    if sigma <= 0:
        raise ValueError("Volatility sigma must be positive.")

    sqrt_T = math.sqrt(T)
    df_r = math.exp(-r * T)
    df_q = math.exp(-q * T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sigma * sigma) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    n_d1 = norm.pdf(d1)

    if option_type == "call":
        price = S * df_q * norm.cdf(d1) - K * df_r * norm.cdf(d2)
        delta = df_q * norm.cdf(d1)
        theta_annual = (
            -(S * df_q * n_d1 * sigma) / (2.0 * sqrt_T)
            - r * K * df_r * norm.cdf(d2)
            + q * S * df_q * norm.cdf(d1)
        )
        rho_1pct = (K * T * df_r * norm.cdf(d2)) / 100.0
    else:
        price = K * df_r * norm.cdf(-d2) - S * df_q * norm.cdf(-d1)
        delta = df_q * (norm.cdf(d1) - 1.0)
        theta_annual = (
            -(S * df_q * n_d1 * sigma) / (2.0 * sqrt_T)
            + r * K * df_r * norm.cdf(-d2)
            - q * S * df_q * norm.cdf(-d1)
        )
        rho_1pct = (-K * T * df_r * norm.cdf(-d2)) / 100.0

    gamma = (df_q * n_d1) / (S * sigma * sqrt_T)
    vega_1pct = (S * df_q * n_d1 * sqrt_T) / 100.0

    return {
        "price": round(price, 6),
        "delta": round(delta, 6),
        "gamma": round(gamma, 6),
        "theta": round(theta_annual / 365.0, 6),
        "vega": round(vega_1pct, 6),
        "rho": round(rho_1pct, 6),
    }


def bachelier_price_greeks(
    F: float,
    K: float,
    T: float,
    r: float,
    normal_vol: float,
    option_type: Literal["call", "put"] = "call",
) -> Dict[str, float]:
    """Bachelier (Normal) model for options on futures — supports negative or near-zero prices.
    normal_vol is absolute annual standard deviation in price units (e.g. $25/bbl).
    """
    if T <= 0:
        intrinsic = max(F - K, 0.0) if option_type == "call" else max(K - F, 0.0)
        delta = (1.0 if F > K else 0.0) if option_type == "call" else (-1.0 if F < K else 0.0)
        return {"price": intrinsic, "delta": delta, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    if normal_vol <= 0:
        raise ValueError("Normal volatility must be positive.")

    sqrt_T = math.sqrt(T)
    df = math.exp(-r * T)
    std = normal_vol * sqrt_T
    d = (F - K) / std
    n_d = norm.pdf(d)

    if option_type == "call":
        price = df * ((F - K) * norm.cdf(d) + std * n_d)
        delta = df * norm.cdf(d)
    else:
        price = df * ((K - F) * norm.cdf(-d) + std * n_d)
        delta = df * (norm.cdf(d) - 1.0)

    gamma = df * n_d / std
    vega_1unit = df * sqrt_T * n_d
    theta_annual = -df * normal_vol * n_d / (2.0 * sqrt_T) + r * price

    return {
        "price": round(price, 6),
        "delta": round(delta, 6),
        "gamma": round(gamma, 6),
        "theta": round(theta_annual / 365.0, 6),
        "vega": round(vega_1unit, 6),
        "rho": round((-T * price) / 100.0, 6),
    }


def implied_volatility(
    market_price: float,
    underlying: float,
    K: float,
    T: float,
    r: float,
    option_type: Literal["call", "put"] = "call",
    model: Literal["black76", "black_scholes"] = "black76",
) -> Optional[float]:
    """Solve for implied volatility using Brent's method."""
    if market_price <= 0 or T <= 0 or underlying <= 0 or K <= 0:
        return None
    df = math.exp(-r * T)
    intrinsic = (
        df * max(underlying - K, 0.0)
        if option_type == "call"
        else df * max(K - underlying, 0.0)
    )
    if market_price < intrinsic - 1e-6:
        return None

    def obj(sigma: float) -> float:
        if model == "black76":
            return black76_price_greeks(underlying, K, T, r, sigma, option_type)["price"] - market_price
        return black_scholes_price_greeks(underlying, K, T, r, sigma, option_type)["price"] - market_price

    try:
        iv = brentq(obj, 1e-4, 5.0, xtol=1e-6, maxiter=100)
        return round(float(iv), 6)
    except Exception:
        return None


def analyze_strategy(
    underlying: float,
    r: float,
    legs: List[Dict[str, Any]],
    lot_multiplier: float = 1.0,
    model: Literal["black76", "black_scholes"] = "black76",
) -> Dict[str, Any]:
    """Analyze a multi-leg options strategy: net debit/credit, payoff curve, breakevens, max profit/loss, Greeks, scenario matrix."""
    if not legs:
        raise ValueError("At least one option leg is required.")

    net_initial_cashflow = 0.0  # positive = net credit, negative = net debit
    net_greeks = {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "rho": 0.0}
    leg_details = []
    net_call_qty = 0.0
    net_put_qty = 0.0

    for leg in legs:
        opt_type = leg["option_type"]
        side = leg["side"]  # "BUY" | "SELL"
        K = float(leg["strike"])
        T = float(leg.get("T", 30 / 365.0))
        sigma = float(leg.get("iv", 0.30))
        qty = float(leg.get("quantity", 1))
        sign = 1.0 if side.upper() == "BUY" else -1.0

        calc = (
            black76_price_greeks(underlying, K, T, r, sigma, opt_type)
            if model == "black76"
            else black_scholes_price_greeks(underlying, K, T, r, sigma, opt_type)
        )
        premium = float(leg.get("premium")) if leg.get("premium") is not None else calc["price"]
        net_initial_cashflow += (-sign * premium * qty * lot_multiplier)

        for g in net_greeks:
            net_greeks[g] += sign * calc[g] * qty * lot_multiplier

        if opt_type == "call":
            net_call_qty += sign * qty
        else:
            net_put_qty += sign * qty

        leg_details.append({
            **leg,
            "theoretical_price": calc["price"],
            "used_premium": round(premium, 4),
            "greeks": calc,
        })

    # Payoff grid from 0.65x to 1.35x underlying
    grid_prices = np.linspace(max(0.01, underlying * 0.65), underlying * 1.35, 141)
    expiry_payoffs = []
    model_payoffs = []

    for px in grid_prices:
        exp_pnl = net_initial_cashflow
        mod_pnl = net_initial_cashflow
        for leg, det in zip(legs, leg_details):
            opt_type = leg["option_type"]
            K = float(leg["strike"])
            T = float(leg.get("T", 30 / 365.0))
            sigma = float(leg.get("iv", 0.30))
            qty = float(leg.get("quantity", 1))
            sign = 1.0 if leg["side"].upper() == "BUY" else -1.0

            intrinsic = max(px - K, 0.0) if opt_type == "call" else max(K - px, 0.0)
            exp_pnl += sign * intrinsic * qty * lot_multiplier

            T_mid = max(T * 0.5, 1 / 365.0)
            mid_calc = (
                black76_price_greeks(float(px), K, T_mid, r, sigma, opt_type)
                if model == "black76"
                else black_scholes_price_greeks(float(px), K, T_mid, r, sigma, opt_type)
            )
            mod_pnl += sign * mid_calc["price"] * qty * lot_multiplier

        expiry_payoffs.append(round(float(exp_pnl), 2))
        model_payoffs.append(round(float(mod_pnl), 2))

    # Breakeven detection
    breakevens = []
    for i in range(len(grid_prices) - 1):
        y1, y2 = expiry_payoffs[i], expiry_payoffs[i + 1]
        if (y1 <= 0 <= y2) or (y1 >= 0 >= y2):
            if abs(y2 - y1) > 1e-9:
                be = grid_prices[i] - y1 * (grid_prices[i + 1] - grid_prices[i]) / (y2 - y1)
                breakevens.append(round(float(be), 2))

    has_naked_short_call = net_call_qty < 0
    has_naked_short_put = net_put_qty < 0
    max_profit: Any = "Unlimited" if net_call_qty > 0 else round(max(expiry_payoffs), 2)
    max_loss: Any = "Undefined (Naked Short Call)" if has_naked_short_call else round(min(expiry_payoffs), 2)

    # Scenario matrix (Spot -10%, -5%, 0%, +5%, +10% vs IV -5%, 0%, +5%)
    scenario_matrix = []
    for spot_pct in (-0.10, -0.05, 0.0, 0.05, 0.10):
        row = {"spot_change_pct": int(spot_pct * 100), "spot": round(underlying * (1 + spot_pct), 2), "iv_shocks": {}}
        for iv_shift in (-0.05, 0.0, 0.05):
            pnl = net_initial_cashflow
            s_px = max(0.01, underlying * (1 + spot_pct))
            for leg in legs:
                opt_type = leg["option_type"]
                K = float(leg["strike"])
                T = max(float(leg.get("T", 30 / 365.0)) - 7 / 365.0, 1 / 365.0)  # 7 days time decay
                sigma = max(0.02, float(leg.get("iv", 0.30)) + iv_shift)
                qty = float(leg.get("quantity", 1))
                sign = 1.0 if leg["side"].upper() == "BUY" else -1.0
                val = (
                    black76_price_greeks(s_px, K, T, r, sigma, opt_type)
                    if model == "black76"
                    else black_scholes_price_greeks(s_px, K, T, r, sigma, opt_type)
                )
                pnl += sign * val["price"] * qty * lot_multiplier
            row["iv_shocks"][f"{int(iv_shift * 100):+d}%"] = round(pnl, 2)
        scenario_matrix.append(row)

    return {
        "net_cashflow": round(net_initial_cashflow, 2),
        "cashflow_type": "Net Credit" if net_initial_cashflow >= 0 else "Net Debit",
        "breakevens": breakevens,
        "max_profit": max_profit,
        "max_loss": max_loss,
        "has_undefined_risk": has_naked_short_call,
        "naked_short_warning": (
            "WARNING: Strategy has net short call exposure with potentially unlimited loss."
            if has_naked_short_call
            else ("WARNING: Strategy has net short put exposure." if has_naked_short_put else None)
        ),
        "net_greeks": {k: round(v, 4) for k, v in net_greeks.items()},
        "legs": leg_details,
        "payoff_curve": [
            {"price": round(float(p), 2), "expiry_pnl": e, "pre_expiry_pnl": m}
            for p, e, m in zip(grid_prices, expiry_payoffs, model_payoffs)
        ],
        "scenario_matrix": scenario_matrix,
    }


def fetch_option_chain(yahoo_symbol: str, expiry: Optional[str] = None) -> Dict[str, Any]:
    """Fetch available option chain from Yahoo Finance. Never fabricates chains if unavailable."""
    try:
        ticker = yf.Ticker(yahoo_symbol)
        expiries = list(ticker.options or [])
        if not expiries:
            return {
                "available": False,
                "symbol": yahoo_symbol,
                "expiries": [],
                "calls": [],
                "puts": [],
                "message": "No free option chain available for this symbol from Yahoo Finance. Use Black-76 / Bachelier theoretical calculator or CSV import.",
            }
        chosen = expiry if expiry in expiries else expiries[0]
        chain = ticker.option_chain(chosen)

        def _clean(df):
            if df is None or df.empty:
                return []
            cols = ["contractSymbol", "strike", "lastPrice", "bid", "ask", "volume", "openInterest", "impliedVolatility", "inTheMoney"]
            avail_cols = [c for c in cols if c in df.columns]
            sub = df[avail_cols].fillna(0)
            return sub.to_dict(orient="records")

        return {
            "available": True,
            "symbol": yahoo_symbol,
            "selected_expiry": chosen,
            "expiries": expiries[:12],
            "calls": _clean(chain.calls),
            "puts": _clean(chain.puts),
            "source": "yfinance",
            "freshness": "delayed",
        }
    except Exception as exc:
        return {
            "available": False,
            "symbol": yahoo_symbol,
            "expiries": [],
            "calls": [],
            "puts": [],
            "message": f"Option chain unavailable: {exc}",
        }
