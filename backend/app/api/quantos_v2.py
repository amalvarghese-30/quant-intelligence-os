"""QuantOS Updated Implementation Plan API:
- Release Gates (1-6)
- MCX Contract Master
- Source Router (TradingView Prototype -> Moneycontrol Reserved -> HOLD)
- Amazon Chronos-T5-Tiny Shadow Forecast & Feature Builder
- Zerodha Kite Connect Adapter Status (LIVE_TRADING_ENABLED=false)
"""
import io
from typing import Any, Dict, List, Literal, Optional
import numpy as np
import pandas as pd
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.broker.zerodha_client import zerodha_client
from app.services.forecasting.chronos_service import chronos_service
from app.services.forecasting.feature_builder import build_forecast_features
from app.services.market_data import fetch_ohlcv
from app.services.market_data.source_router import source_router
from app.services.mcx.contract_master import mcx_contract_master
from app.services.options_engine import black76_price_greeks, implied_volatility
from app.services.release_gates import get_release_gates_status, run_all_release_gate_tests

router = APIRouter(prefix="/api/quantos", tags=["quantos_v2"])

# In-memory store for imported MCX Option Chain CSV (honest source & timestamp)
_IMPORTED_MCX_CHAIN: Dict[str, Any] = {
    "available": False,
    "source": "none",
    "underlying_price": None,
    "expiry": "",
    "rows": [],
    "note": "No live free MCX option chain API exists. Download Option Chain CSV from mcxindia.com or your broker and import it here.",
}


class ShadowForecastRequest(BaseModel):
    symbol: str = "MCX_CRUDE_OPTION"
    horizon: int = 6
    bar_interval: str = "5m"
    option_type: Literal["CE", "PE"] = "CE"
    strike: Optional[float] = None
    days_to_expiry: float = 14.0
    iv_pct: Optional[float] = None
    actual_futures_price: Optional[float] = None
    market_option_price: Optional[float] = None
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
        proxy_last_fut = float(fc["last_price"])
        last_fut = float(req.actual_futures_price) if req.actual_futures_price else proxy_last_fut
        fut_shift_ratio = (last_fut / proxy_last_fut) if (req.actual_futures_price and proxy_last_fut > 0) else 1.0

        atm_strike = round(last_fut / 50.0) * 50.0
        strike = float(req.strike) if req.strike is not None else atm_strike

        T = max(req.days_to_expiry, 1.0) / 365.0
        r = req.rate_pct / 100.0
        opt_side = "call" if req.option_type == "CE" else "put"

        # Solve exact market IV if user provides actual market option LTP (e.g. ₹220)
        solved_iv = None
        if req.market_option_price is not None and req.market_option_price > 0:
            solved_iv = implied_volatility(req.market_option_price, last_fut, strike, T, r, opt_side, "black76")

        rets = np.diff(np.log(np.maximum(np.asarray(closes[-30:], dtype=float), 1e-6)))
        hv_pct = max(10.0, float(np.std(rets) * np.sqrt(252) * 100.0)) if len(rets) >= 5 else 35.0
        if req.iv_pct is not None:
            sigma = float(req.iv_pct) / 100.0
            vol_source = "User IV Override"
        elif solved_iv is not None:
            sigma = solved_iv
            vol_source = f"Solved from Market LTP (₹{req.market_option_price})"
        else:
            sigma = hv_pct / 100.0
            vol_source = "30d Historical Vol (no live MCX chain)"

        cur_opt = black76_price_greeks(last_fut, strike, T, r, sigma, opt_side)
        T_end = max(T - (req.horizon / 252.0 if req.bar_interval == "1d" else (req.horizon * 5) / (365.0 * 24 * 60)), 1.0 / 365.0)
        q10_fut = float(features["q10_terminal"]) * fut_shift_ratio
        q50_fut = float(features["q50_terminal"]) * fut_shift_ratio
        q90_fut = float(features["q90_terminal"]) * fut_shift_ratio

        p_q10 = black76_price_greeks(q10_fut, strike, T_end, r, sigma, opt_side)["price"]
        p_q50 = black76_price_greeks(q50_fut, strike, T_end, r, sigma, opt_side)["price"]
        p_q90 = black76_price_greeks(q90_fut, strike, T_end, r, sigma, opt_side)["price"]
        opt_low, opt_mid, opt_high = sorted([p_q10, p_q50, p_q90])

        lot_size = 100.0
        option_forecast = {
            "contract": f"MCX CRUDEOIL {int(strike)} {req.option_type}",
            "pricing_model": "Black-76 on Chronos MCX Futures Quantiles",
            "vol_source": vol_source,
            "underlying_futures_used": round(last_fut, 2),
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


@router.get("/mcx/option-chain")
async def get_mcx_option_chain():
    return _IMPORTED_MCX_CHAIN


@router.post("/mcx/option-chain-import")
async def import_mcx_option_chain(
    underlying_price: float = 7730.0,
    days_to_expiry: float = 14.0,
    expiry: str = "",
    file: UploadFile = File(...),
):
    """Import MCX Option Chain CSV (exported from mcxindia.com or broker) and solve Black-76 IV & Greeks."""
    raw = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file: {exc}")

    cols = {c.strip().lower(): c for c in df.columns}
    strike_col = next((cols[k] for k in ("strike", "strike price", "strike_price") if k in cols), None)
    if not strike_col:
        raise HTTPException(status_code=400, detail="CSV must contain a 'strike' or 'Strike Price' column.")

    ce_ltp_col = next((cols[k] for k in ("ce_ltp", "call_ltp", "call ltp", "ce ltp") if k in cols), None)
    pe_ltp_col = next((cols[k] for k in ("pe_ltp", "put_ltp", "put ltp", "pe ltp") if k in cols), None)
    ce_oi_col = next((cols[k] for k in ("ce_oi", "call_oi", "call oi", "ce oi") if k in cols), None)
    pe_oi_col = next((cols[k] for k in ("pe_oi", "put_oi", "put oi", "pe oi") if k in cols), None)

    T = max(days_to_expiry, 1.0) / 365.0
    r = 0.065
    parsed_rows: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        k_val = pd.to_numeric(row[strike_col], errors="coerce")
        if pd.isna(k_val) or k_val <= 0:
            continue
        k = float(k_val)
        ce_ltp = float(pd.to_numeric(row[ce_ltp_col], errors="coerce")) if ce_ltp_col and pd.notna(row[ce_ltp_col]) else None
        pe_ltp = float(pd.to_numeric(row[pe_ltp_col], errors="coerce")) if pe_ltp_col and pd.notna(row[pe_ltp_col]) else None
        ce_iv = implied_volatility(ce_ltp, underlying_price, k, T, r, "call", "black76") if ce_ltp else None
        pe_iv = implied_volatility(pe_ltp, underlying_price, k, T, r, "put", "black76") if pe_ltp else None
        parsed_rows.append({
            "strike": k,
            "ce_ltp": ce_ltp,
            "ce_iv_pct": round(ce_iv * 100, 2) if ce_iv else None,
            "ce_oi": float(pd.to_numeric(row[ce_oi_col], errors="coerce") or 0) if ce_oi_col else 0.0,
            "pe_ltp": pe_ltp,
            "pe_iv_pct": round(pe_iv * 100, 2) if pe_iv else None,
            "pe_oi": float(pd.to_numeric(row[pe_oi_col], errors="coerce") or 0) if pe_oi_col else 0.0,
        })

    _IMPORTED_MCX_CHAIN.update({
        "available": True,
        "source": f"CSV Import ({file.filename})",
        "underlying_price": underlying_price,
        "days_to_expiry": days_to_expiry,
        "expiry": expiry,
        "rows": parsed_rows,
        "note": "Imported from user-supplied MCX Option Chain CSV with Black-76 solved IV.",
    })
    return {"rows_imported": len(parsed_rows), "source": _IMPORTED_MCX_CHAIN["source"]}
