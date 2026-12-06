"""Options & Derivatives Workstation API."""
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.options_engine import (
    analyze_strategy,
    bachelier_price_greeks,
    black76_price_greeks,
    black_scholes_price_greeks,
    fetch_option_chain,
    implied_volatility,
)

router = APIRouter(prefix="/api/options", tags=["options"])


class OptionCalcRequest(BaseModel):
    model: Literal["black76", "black_scholes", "bachelier"] = "black76"
    underlying: float
    strike: float
    days_to_expiry: float
    rate_pct: float = 5.0
    volatility_pct: float = 30.0  # for bachelier, absolute price units
    option_type: Literal["call", "put"] = "call"
    dividend_yield_pct: float = 0.0


class ImpliedVolRequest(BaseModel):
    model: Literal["black76", "black_scholes"] = "black76"
    market_price: float
    underlying: float
    strike: float
    days_to_expiry: float
    rate_pct: float = 5.0
    option_type: Literal["call", "put"] = "call"


class StrategyLeg(BaseModel):
    option_type: Literal["call", "put"]
    side: Literal["BUY", "SELL"]
    strike: float
    days_to_expiry: float = 30.0
    iv_pct: float = 30.0
    quantity: float = 1.0
    premium: Optional[float] = None


class StrategyAnalyzeRequest(BaseModel):
    model: Literal["black76", "black_scholes"] = "black76"
    underlying: float
    rate_pct: float = 5.0
    lot_multiplier: float = 1.0
    legs: List[StrategyLeg]


@router.post("/price-greeks")
async def price_and_greeks(req: OptionCalcRequest):
    T = max(req.days_to_expiry, 0.0) / 365.0
    r = req.rate_pct / 100.0
    try:
        if req.model == "black76":
            res = black76_price_greeks(req.underlying, req.strike, T, r, req.volatility_pct / 100.0, req.option_type)
        elif req.model == "black_scholes":
            res = black_scholes_price_greeks(req.underlying, req.strike, T, r, req.volatility_pct / 100.0, req.option_type, req.dividend_yield_pct / 100.0)
        else:
            res = bachelier_price_greeks(req.underlying, req.strike, T, r, req.volatility_pct, req.option_type)
        return {"model": req.model, "result": res}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/implied-vol")
async def solve_implied_vol(req: ImpliedVolRequest):
    T = max(req.days_to_expiry, 0.0) / 365.0
    r = req.rate_pct / 100.0
    iv = implied_volatility(req.market_price, req.underlying, req.strike, T, r, req.option_type, req.model)
    if iv is None:
        raise HTTPException(status_code=400, detail="Could not solve implied volatility (check intrinsic value / inputs).")
    return {"implied_volatility": iv, "implied_volatility_pct": round(iv * 100, 2)}


@router.post("/strategy-analyze")
async def strategy_analyze(req: StrategyAnalyzeRequest):
    r = req.rate_pct / 100.0
    legs_payload: List[Dict[str, Any]] = [
        {
            "option_type": l.option_type,
            "side": l.side,
            "strike": l.strike,
            "T": max(l.days_to_expiry, 1.0) / 365.0,
            "iv": l.iv_pct / 100.0,
            "quantity": l.quantity,
            "premium": l.premium,
        }
        for l in req.legs
    ]
    return analyze_strategy(req.underlying, r, legs_payload, req.lot_multiplier, req.model)


@router.get("/chain/{yahoo_symbol}")
async def option_chain(yahoo_symbol: str, expiry: Optional[str] = None):
    return fetch_option_chain(yahoo_symbol, expiry)
