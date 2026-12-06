"""Autonomous AI Autopilot & God's Eye OSINT API."""
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.autopilot import AutopilotConfig, AutopilotDecision
from app.models.paper_trading import VirtualAccount
from app.models.user import User
from app.services.autopilot_engine import run_autopilot_cycle
from app.services.gods_eye_service import get_gods_eye_snapshot

router = APIRouter(prefix="/api/autopilot", tags=["autopilot"])


class AutopilotConfigUpdate(BaseModel):
    enabled: bool = False
    interval_seconds: int = Field(300, ge=60, le=86400)
    watchlist_csv: str = "WTI,BRENT,MCX_CRUDEOIL,NIFTY50,RELIANCE.NS,GOLD,NATGAS,AAPL"
    min_confidence: float = Field(0.58, ge=0.2, le=0.95)
    risk_per_trade_pct: float = Field(1.5, ge=0.25, le=10.0)
    use_ollama: bool = True
    use_gods_eye: bool = True
    use_patterns: bool = True
    use_chronos: bool = True
    auto_manage_exits: bool = True


async def _get_acc(db: AsyncSession, user_id: int, account_id: int) -> VirtualAccount:
    res = await db.execute(
        select(VirtualAccount).where(
            VirtualAccount.id == account_id,
            VirtualAccount.user_id == user_id,
            VirtualAccount.is_archived == False,  # noqa: E712
        )
    )
    acc = res.scalar_one_or_none()
    if not acc:
        raise HTTPException(status_code=404, detail="Virtual account not found.")
    return acc


@router.get("/gods-eye")
async def gods_eye_snapshot():
    return get_gods_eye_snapshot()


@router.get("/config/{account_id}")
async def get_autopilot_config(
    account_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_acc(db, user.id, account_id)
    res = await db.execute(select(AutopilotConfig).where(AutopilotConfig.account_id == account_id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = AutopilotConfig(account_id=account_id)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return {
        "account_id": cfg.account_id,
        "enabled": cfg.enabled,
        "interval_seconds": cfg.interval_seconds,
        "watchlist_csv": cfg.watchlist_csv,
        "min_confidence": cfg.min_confidence,
        "risk_per_trade_pct": cfg.risk_per_trade_pct,
        "use_ollama": cfg.use_ollama,
        "use_gods_eye": cfg.use_gods_eye,
        "use_patterns": cfg.use_patterns,
        "use_chronos": getattr(cfg, "use_chronos", True),
        "auto_manage_exits": cfg.auto_manage_exits,
        "last_run_at": cfg.last_run_at.isoformat() if cfg.last_run_at else None,
    }


@router.put("/config/{account_id}")
async def update_autopilot_config(
    account_id: int,
    req: AutopilotConfigUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_acc(db, user.id, account_id)
    res = await db.execute(select(AutopilotConfig).where(AutopilotConfig.account_id == account_id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = AutopilotConfig(account_id=account_id)
        db.add(cfg)
    for k, v in req.model_dump().items():
        setattr(cfg, k, v)
    await db.commit()
    return {"status": "updated", "enabled": cfg.enabled}


@router.post("/run/{account_id}")
async def trigger_autopilot_run(
    account_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    acc = await _get_acc(db, user.id, account_id)
    res = await db.execute(select(AutopilotConfig).where(AutopilotConfig.account_id == account_id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = AutopilotConfig(account_id=account_id)
        db.add(cfg)
        await db.flush()
    results = await run_autopilot_cycle(db, acc, cfg)
    return {"account_id": account_id, "decisions_count": len(results), "results": results}


@router.get("/decisions/{account_id}")
async def list_autopilot_decisions(
    account_id: int,
    limit: int = 50,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_acc(db, user.id, account_id)
    res = await db.execute(
        select(AutopilotDecision)
        .where(AutopilotDecision.account_id == account_id)
        .order_by(AutopilotDecision.id.desc())
        .limit(min(limit, 100))
    )
    rows = res.scalars().all()
    return {
        "decisions": [
            {
                "id": d.id,
                "symbol": d.symbol,
                "action": d.action,
                "confidence": d.confidence,
                "composite_score": d.composite_score,
                "price": d.price,
                "stop_loss": d.stop_loss,
                "take_profit": d.take_profit,
                "quantity": d.quantity,
                "patterns": json.loads(d.patterns_json or "[]"),
                "signals": json.loads(d.signals_json or "{}"),
                "gods_eye_alerts": json.loads(d.gods_eye_json or "[]"),
                "reasoning": d.reasoning,
                "executed": d.executed,
                "order_id": d.order_id,
                "status": d.status,
                "created_at": d.created_at.isoformat(),
            }
            for d in rows
        ]
    }
