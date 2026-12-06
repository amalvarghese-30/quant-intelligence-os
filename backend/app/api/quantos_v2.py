"""QuantOS Updated Implementation Plan API:
- Release Gates (1-6)
- MCX Contract Master
- Source Router (TradingView Prototype -> Moneycontrol Reserved -> HOLD)
- Amazon Chronos-T5-Tiny Shadow Forecast & Feature Builder
- Zerodha Kite Connect Adapter Status (LIVE_TRADING_ENABLED=false)
"""
from typing import Literal, Optional
import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.broker.zerodha_client import zerodha_client
from app.services.forecasting.chronos_service import chronos_service
from app.services.forecasting.feature_builder import build_forecast_features
from app.services.market_data import fetch_ohlcv
from app.services.market_data.source_router import source_router
from app.services.mcx.contract_master import mcx_contract_master
from app.services.options_engine import black76_price_greeks
from app.services.release_gates import get_release_gates_status, run_all_release_gate_tests

router = APIRouter(prefix="/api/quantos", tags=["quantos_v2"])


class ShadowForecastRequest(BaseModel):
    symbol: str = "MCX_CRUDE_OPTION"
    horizon: int = 6
    bar_interval: str = "5m"
    option_type: Literal["CE", "PE"] = "CE"
    strike: Optional[float] = None
    days_to_expiry: float = 14.0
    iv_pct: Optional[float] = None
    rate_pct: float = 6.5


@router.get("/release-gates")
async def release_gates():
    return get_release_gates_status()


@router.post("/release-gates/run")
async def run_release_gates():
    return run_all_release_gate_tests()


@router.get("/mcx/contracts")
async def mcx_contracts():
    return {
        "note": "Authoritative MCX Contract Master. WTI x USDINR proxy is never used for executable MCX pricing.",
        "contracts": mcx_contract_master.list_contracts(),
    }


@router.get("/router/status")
async def router_status():
    return {
        "last_state": source_router.last_state,
        "primary": source_router.primary.health(),
        "fallback": source_router.fallback.health(),
        "audit_log": source_router.audit_log[-25:],
    }


@router.post("/router/evaluate")
async def router_evaluate(symbol: str = "CRUDEOIL", exchange: str = "MCX", interval: str = "5m"):
    decision = source_router.route(symbol=symbol, exchange=exchange, interval=interval)
    return {
        "state": decision.state,
        "allow_new_strategy_decisions": decision.allow_new_strategy_decisions,
        "active_provider": decision.active_provider,
        "bars_count": len(decision.bars),
        "reason": decision.reason,
        "audit_events": decision.audit_events,
    }


@router.get("/forecast/status")
async def forecast_status():
    return chronos_service.status()


@router.post("/forecast/shadow")
async def forecast_shadow(req: ShadowForecastRequest):
    is_mcx_option = req.symbol in ("MCX_CRUDE_OPTION", "MCX_CRUDEOIL_OPT")
    is_mcx = is_mcx_option or req.symbol.startswith("MCX_CRUDE")
    yahoo_sym = "CL=F" if is_mcx or req.symbol == "WTI" else req.symbol
    fetch_sym = "MCX_CRUDEOIL" if is_mcx_option else req.symbol

    mkt = fetch_ohlcv(fetch_sym, yahoo_sym, period="3mo", interval="1d", is_mcx_crude=is_mcx)
    closes = [float(c["close"]) for c in mkt.get("candles", [])]
    if len(closes) < 20:
        raise HTTPException(status_code=400, detail="Insufficient completed bars for shadow forecast.")

    fc = chronos_service.forecast_quantiles(closes, horizon=req.horizon, bar_interval=req.bar_interval)
    features = build_forecast_features(fc)

    option_forecast = None
    if is_mcx_option:
        last_fut = float(fc["last_price"])
        atm_strike = round(last_fut / 50.0) * 50.0
        strike = float(req.strike) if req.strike is not None else atm_strike

        # Compute annualized historical volatility from MCX futures closes if IV not provided
        rets = np.diff(np.log(np.maximum(np.asarray(closes[-30:], dtype=float), 1e-6)))
        hv_pct = max(10.0, float(np.std(rets) * np.sqrt(252) * 100.0)) if len(rets) >= 5 else 35.0
        sigma = (float(req.iv_pct) if req.iv_pct is not None else hv_pct) / 100.0
        T = max(req.days_to_expiry, 1.0) / 365.0
        r = req.rate_pct / 100.0
        opt_side = "call" if req.option_type == "CE" else "put"

        cur_opt = black76_price_greeks(last_fut, strike, T, r, sigma, opt_side)
        # Remaining time at forecast horizon (assuming 1 trading day per step for 1d bars, or 5m steps)
        T_end = max(T - (req.horizon / 252.0 if req.bar_interval == "1d" else (req.horizon * 5) / (365.0 * 24 * 60)), 1.0 / 365.0)
        q10_fut = float(features["q10_terminal"])
        q50_fut = float(features["q50_terminal"])
        q90_fut = float(features["q90_terminal"])

        p_q10 = black76_price_greeks(q10_fut, strike, T_end, r, sigma, opt_side)["price"]
        p_q50 = black76_price_greeks(q50_fut, strike, T_end, r, sigma, opt_side)["price"]
        p_q90 = black76_price_greeks(q90_fut, strike, T_end, r, sigma, opt_side)["price"]
        # For PE, lower futures price (q10) produces higher put price, so sort low->high for option quantiles
        opt_low, opt_mid, opt_high = sorted([p_q10, p_q50, p_q90])

        lot_size = 100.0  # MCX Standard Crude Oil 100 bbl
        option_forecast = {
            "contract": f"MCX CRUDEOIL {int(strike)} {req.option_type}",
            "pricing_model": "Black-76 on Chronos MCX Futures Quantiles (Indicative Proxy — Non-Executable)",
            "option_type": req.option_type,
            "strike_inr": strike,
            "days_to_expiry": req.days_to_expiry,
            "volatility_pct": round(sigma * 100, 2),
            "current_option_price_inr": round(cur_opt["price"], 2),
            "current_greeks": cur_opt,
            "option_q10_inr": round(opt_low, 2),
            "option_q50_inr": round(opt_mid, 2),
            "option_q90_inr": round(opt_high, 2),
            "lot_size_bbl": lot_size,
            "lot_value_q10_inr": round(opt_low * lot_size, 2),
            "lot_value_q50_inr": round(opt_mid * lot_size, 2),
            "lot_value_q90_inr": round(opt_high * lot_size, 2),
        }

    return {
        "symbol": req.symbol,
        "underlying_source": mkt.get("source"),
        "underlying_note": mkt.get("note"),
        "forecast": fc,
        "features": features,
        "option_forecast": option_forecast,
    }


@router.get("/broker/status")
async def broker_status():
    return zerodha_client.status()
