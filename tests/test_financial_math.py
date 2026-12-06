"""Unit & Financial Calculation Validation Tests."""
import math
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.options_engine import (
    analyze_strategy,
    bachelier_price_greeks,
    black76_price_greeks,
    black_scholes_price_greeks,
    implied_volatility,
)
from app.services.technicals import compute_indicators
from app.services.backtest_engine import run_backtest
from app.services.crude_oil_service import calculate_inventory_surprise, run_crude_scenario
from app.services.autopilot_engine import detect_candlestick_patterns


def test_black76_put_call_parity():
    F, K, T, r, sigma = 75.0, 75.0, 30 / 365.0, 0.05, 0.35
    c = black76_price_greeks(F, K, T, r, sigma, "call")
    p = black76_price_greeks(F, K, T, r, sigma, "put")
    df = math.exp(-r * T)
    assert abs((c["price"] - p["price"]) - df * (F - K)) < 1e-4
    assert 0.45 < c["delta"] < 0.60
    assert -0.60 < p["delta"] < -0.40
    assert c["gamma"] > 0 and c["vega"] > 0


def test_black_scholes_put_call_parity():
    S, K, T, r, sigma = 100.0, 105.0, 0.5, 0.04, 0.25
    c = black_scholes_price_greeks(S, K, T, r, sigma, "call")
    p = black_scholes_price_greeks(S, K, T, r, sigma, "put")
    assert abs((c["price"] - p["price"]) - (S - K * math.exp(-r * T))) < 1e-4


def test_bachelier_negative_futures_price():
    # WTI 2020-style negative futures price must not crash Bachelier
    res = bachelier_price_greeks(F=-10.0, K=0.0, T=30 / 365.0, r=0.01, normal_vol=25.0, option_type="put")
    assert res["price"] > 10.0
    assert -1.0 <= res["delta"] <= 0.0


def test_implied_volatility_roundtrip():
    F, K, T, r, true_sigma = 80.0, 82.0, 45 / 365.0, 0.05, 0.38
    calc = black76_price_greeks(F, K, T, r, true_sigma, "call")
    solved_iv = implied_volatility(calc["price"], F, K, T, r, "call", "black76")
    assert solved_iv is not None
    assert abs(solved_iv - true_sigma) < 1e-4


def test_strategy_analyzer_defined_vs_undefined_risk():
    # Bull call spread (defined risk)
    bull_spread = analyze_strategy(
        underlying=100.0,
        r=0.05,
        legs=[
            {"option_type": "call", "side": "BUY", "strike": 95.0, "T": 30 / 365.0, "iv": 0.25, "quantity": 1},
            {"option_type": "call", "side": "SELL", "strike": 105.0, "T": 30 / 365.0, "iv": 0.25, "quantity": 1},
        ],
    )
    assert bull_spread["has_undefined_risk"] is False
    assert isinstance(bull_spread["max_loss"], float)

    # Naked short call (undefined risk)
    naked = analyze_strategy(
        underlying=100.0,
        r=0.05,
        legs=[{"option_type": "call", "side": "SELL", "strike": 105.0, "T": 30 / 365.0, "iv": 0.25, "quantity": 1}],
    )
    assert naked["has_undefined_risk"] is True
    assert "Undefined" in str(naked["max_loss"])


def test_technicals_and_backtest():
    candles = []
    px = 100.0
    for i in range(80):
        px = px * (1.0 + (0.005 if i % 3 != 0 else -0.003))
        candles.append({
            "timestamp": f"2026-01-{(i % 28) + 1:02d}T00:00:00Z",
            "open": round(px * 0.995, 2),
            "high": round(px * 1.01, 2),
            "low": round(px * 0.99, 2),
            "close": round(px, 2),
            "volume": 10000 + i * 100,
        })
    tech = compute_indicators(candles)
    assert tech["available"] is True
    assert 0.0 <= tech["latest"]["rsi14"] <= 100.0
    assert tech["latest"]["atr14"] > 0

    bt = run_backtest(candles, strategy_type="sma_crossover", params={"fast_period": 5, "slow_period": 15}, initial_capital=100000.0)
    assert bt["metrics"]["initial_capital"] == 100000.0
    assert len(bt["equity_curve"]) == len(candles) - 1


def test_crude_inventory_surprise_and_scenario():
    missing = calculate_inventory_surprise(actual_change_mbbl=2.5, consensus_change_mbbl=None)
    assert missing["calculable"] is False

    valid = calculate_inventory_surprise(actual_change_mbbl=-3.0, consensus_change_mbbl=1.0)
    assert valid["calculable"] is True
    assert valid["surprise_mbbl"] == -4.0

    scen = run_crude_scenario(current_wti=70.0, current_usdinr=85.0, wti_shock_pct=10.0, usdinr_shock_pct=0.0, position_lots=1.0, contract_type="MCX_CRUDEOIL")
    # 70 * 85 = 5950 -> +10% = 6545 -> diff = 595 * 100 bbl = 59500 INR
    assert scen["estimated_pnl"] == 59500.0


def test_candlestick_pattern_detection():
    candles = [
        {"open": 100.0, "high": 101.0, "low": 99.0, "close": 100.5}
        for _ in range(22)
    ]
    # Prev bearish candle, current bullish engulfing + 20-bar breakout
    candles[-2] = {"open": 101.0, "high": 101.2, "low": 99.5, "close": 99.8}
    candles[-1] = {"open": 99.5, "high": 103.0, "low": 99.4, "close": 102.5}
    patterns = detect_candlestick_patterns(candles)
    names = [p["pattern"] for p in patterns]
    assert "Bullish Engulfing" in names
    assert "20-Bar Resistance Breakout" in names
