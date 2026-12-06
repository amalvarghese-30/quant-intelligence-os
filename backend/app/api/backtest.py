"""Strategy Lab & Backtesting API."""
import json
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user_optional
from app.models.instrument import Instrument
from app.models.paper_trading import StrategyRun
from app.models.user import User
from app.services.backtest_engine import run_backtest
from app.services.market_data import fetch_ohlcv

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


class BacktestRequest(BaseModel):
    name: str = "Strategy Backtest"
    symbol: str = "WTI"
    period: str = "2y"
    interval: str = "1d"
    strategy_type: str = "sma_crossover"
    params: Dict[str, Any] = {}
    initial_capital: float = 100000.0
    position_size_pct: float = 25.0
    commission_pct: float = 0.05
    slippage_bps: float = 5.0
    stop_loss_pct: float = 0.0
    take_profit_pct: float = 0.0
    run_monte_carlo: bool = True


@router.post("/run")
async def execute_backtest(
    req: BacktestRequest,
    user: User | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Instrument).where(Instrument.symbol == req.symbol))
    inst = res.scalar_one_or_none()
    yahoo_sym = inst.yahoo_symbol if inst else req.symbol
    mult = inst.contract_multiplier if inst else 1.0
    is_mcx = req.symbol.startswith("MCX_CRUDE")

    mkt = fetch_ohlcv(req.symbol, yahoo_sym, period=req.period, interval=req.interval, is_mcx_crude=is_mcx)
    candles = mkt.get("candles", [])
    if len(candles) < 30:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient historical bars ({len(candles)}) for {req.symbol}. Import CSV data or select a longer period.",
        )

    try:
        result = run_backtest(
            candles=candles,
            strategy_type=req.strategy_type,
            params=req.params,
            initial_capital=req.initial_capital,
            position_size_pct=req.position_size_pct,
            commission_pct=req.commission_pct,
            slippage_bps=req.slippage_bps,
            stop_loss_pct=req.stop_loss_pct,
            take_profit_pct=req.take_profit_pct,
            contract_multiplier=1.0 if req.initial_capital < 500000 else mult,
            run_monte_carlo=req.run_monte_carlo,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    run_rec = StrategyRun(
        user_id=user.id if user else None,
        name=req.name,
        symbol=req.symbol,
        strategy_type=req.strategy_type,
        config_json=json.dumps(req.model_dump()),
        metrics_json=json.dumps(result["metrics"]),
        equity_curve_json=json.dumps(result["equity_curve"]),
        trades_json=json.dumps(result["trades"]),
    )
    db.add(run_rec)
    await db.commit()
    await db.refresh(run_rec)

    return {
        "run_id": run_rec.id,
        "symbol": req.symbol,
        "data_source": mkt.get("source"),
        "freshness": mkt.get("freshness"),
        **result,
    }


@router.get("/history")
async def list_backtests(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(StrategyRun).order_by(StrategyRun.id.desc()).limit(20))
    runs = res.scalars().all()
    return {
        "runs": [
            {
                "id": r.id,
                "name": r.name,
                "symbol": r.symbol,
                "strategy_type": r.strategy_type,
                "metrics": json.loads(r.metrics_json),
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ]
    }
