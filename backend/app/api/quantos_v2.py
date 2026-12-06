"""QuantOS Updated Implementation Plan API:
- Release Gates (1-6)
- MCX Contract Master
- Source Router (TradingView Prototype -> Moneycontrol Reserved -> HOLD)
- Amazon Chronos-T5-Tiny Shadow Forecast & Feature Builder
- Zerodha Kite Connect Adapter Status (LIVE_TRADING_ENABLED=false)
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.broker.zerodha_client import zerodha_client
from app.services.forecasting.chronos_service import chronos_service
from app.services.forecasting.feature_builder import build_forecast_features
from app.services.market_data import fetch_ohlcv
from app.services.market_data.source_router import source_router
from app.services.mcx.contract_master import mcx_contract_master
from app.services.release_gates import get_release_gates_status, run_all_release_gate_tests

router = APIRouter(prefix="/api/quantos", tags=["quantos_v2"])


class ShadowForecastRequest(BaseModel):
    symbol: str = "WTI"
    horizon: int = 6
    bar_interval: str = "5m"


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
    is_mcx = req.symbol.startswith("MCX_CRUDE")
    yahoo_sym = "CL=F" if req.symbol in ("WTI", "MCX_CRUDEOIL") else req.symbol
    mkt = fetch_ohlcv(req.symbol, yahoo_sym, period="3mo", interval="1d", is_mcx_crude=is_mcx)
    closes = [float(c["close"]) for c in mkt.get("candles", [])]
    if len(closes) < 20:
        raise HTTPException(status_code=400, detail="Insufficient completed bars for shadow forecast.")

    fc = chronos_service.forecast_quantiles(closes, horizon=req.horizon, bar_interval=req.bar_interval)
    features = build_forecast_features(fc)
    return {
        "symbol": req.symbol,
        "forecast": fc,
        "features": features,
    }


@router.get("/broker/status")
async def broker_status():
    return zerodha_client.status()
