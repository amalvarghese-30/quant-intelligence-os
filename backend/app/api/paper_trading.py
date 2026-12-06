"""Mandatory Paper Trading, Virtual Accounts, Risk Monitor, Journal, Replay & Performance API.
Strict isolation: TRADING_MODE=paper, LIVE_TRADING_ENABLED=false.
"""
import csv
import io
import math
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.instrument import Instrument
from app.models.paper_trading import (
    AccountLedger,
    PaperOrder,
    PaperPosition,
    RiskConfig,
    TradeJournalEntry,
    VirtualAccount,
)
from app.models.user import User
from app.services.market_data import fetch_ohlcv
from app.services.paper_trading_engine import assert_paper_mode, execute_paper_order

router = APIRouter(prefix="/api/paper", tags=["paper_trading"])


class CreateAccountRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = ""
    currency: str = "INR"  # INR | USD
    initial_capital: float = Field(100000.0, gt=0)


class CashActionRequest(BaseModel):
    amount: float = Field(..., gt=0)
    note: str = ""


class PlaceOrderRequest(BaseModel):
    account_id: int
    symbol: str
    side: str  # BUY | SELL
    order_type: str = "MARKET"  # MARKET | LIMIT | STOP_LOSS | STOP_LIMIT | BRACKET
    quantity: float = Field(..., gt=0)
    limit_price: Optional[float] = None
    trigger_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    slippage_bps: float = 5.0
    strategy_name: str = "Manual"
    thesis: str = ""
    # Optional replay/manual price override (explicitly marked simulated)
    simulated_price: Optional[float] = None
    option_type: str = ""
    strike: Optional[float] = None
    expiry: str = ""


class RiskConfigUpdate(BaseModel):
    max_risk_per_trade_pct: float = 2.0
    max_daily_loss: float = 5000.0
    max_drawdown_pct: float = 15.0
    max_position_size_pct: float = 25.0
    max_leverage: float = 5.0
    max_margin_utilization_pct: float = 80.0
    max_concurrent_positions: int = 10
    max_trades_per_day: int = 25
    require_stop_loss: bool = False


class JournalNoteUpdate(BaseModel):
    notes: str
    thesis: Optional[str] = None


async def _get_user_account(db: AsyncSession, user_id: int, account_id: int) -> VirtualAccount:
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


@router.get("/mode-status")
async def mode_status():
    return {
        "trading_mode": settings.TRADING_MODE,
        "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
        "banner": "PAPER TRADING — VIRTUAL MONEY",
        "isolation_enforced": settings.TRADING_MODE == "paper" and not settings.LIVE_TRADING_ENABLED,
    }


@router.get("/accounts")
async def list_accounts(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(VirtualAccount)
        .where(VirtualAccount.user_id == user.id, VirtualAccount.is_archived == False)  # noqa: E712
        .order_by(VirtualAccount.id.asc())
    )
    accounts = res.scalars().all()
    out = []
    for a in accounts:
        pos_res = await db.execute(
            select(PaperPosition).where(PaperPosition.account_id == a.id, PaperPosition.is_open == True)  # noqa: E712
        )
        open_positions = pos_res.scalars().all()
        unrealised = sum(p.unrealised_pnl for p in open_positions)
        equity = round(a.available_balance + a.used_margin + unrealised, 2)
        ret_pct = round(((equity - a.initial_capital) / a.initial_capital) * 100.0, 2) if a.initial_capital > 0 else 0.0
        out.append({
            "id": a.id,
            "name": a.name,
            "description": a.description,
            "currency": a.currency,
            "initial_capital": a.initial_capital,
            "available_balance": a.available_balance,
            "used_margin": a.used_margin,
            "realised_pnl": a.realised_pnl,
            "unrealised_pnl": round(unrealised, 2),
            "total_equity": equity,
            "total_return_pct": ret_pct,
            "total_fees_paid": a.total_fees_paid,
            "is_kill_switch_active": a.is_kill_switch_active,
            "kill_switch_reason": a.kill_switch_reason,
            "open_positions_count": len(open_positions),
            "created_at": a.created_at.isoformat(),
        })
    return {"accounts": out}


@router.post("/accounts")
async def create_account(
    req: CreateAccountRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    assert_paper_mode()
    curr = req.currency.upper() if req.currency.upper() in ("INR", "USD") else "INR"
    acc = VirtualAccount(
        user_id=user.id,
        name=req.name,
        description=req.description,
        currency=curr,
        initial_capital=req.initial_capital,
        available_balance=req.initial_capital,
    )
    db.add(acc)
    await db.flush()
    db.add(RiskConfig(account_id=acc.id))
    db.add(AccountLedger(
        account_id=acc.id,
        tx_type="INITIAL",
        amount=req.initial_capital,
        balance_after=req.initial_capital,
        note="Initial virtual capital",
    ))
    await db.commit()
    await db.refresh(acc)
    return {"id": acc.id, "name": acc.name, "currency": acc.currency, "initial_capital": acc.initial_capital}


@router.post("/accounts/{account_id}/deposit")
async def deposit_virtual_cash(
    account_id: int,
    req: CashActionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    acc = await _get_user_account(db, user.id, account_id)
    acc.available_balance = round(acc.available_balance + req.amount, 2)
    acc.initial_capital = round(acc.initial_capital + req.amount, 2)
    db.add(AccountLedger(
        account_id=acc.id,
        tx_type="DEPOSIT",
        amount=req.amount,
        balance_after=acc.available_balance,
        note=req.note or "Simulated virtual deposit",
    ))
    await db.commit()
    return {"available_balance": acc.available_balance, "initial_capital": acc.initial_capital}


@router.post("/accounts/{account_id}/withdraw")
async def withdraw_virtual_cash(
    account_id: int,
    req: CashActionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    acc = await _get_user_account(db, user.id, account_id)
    if req.amount > acc.available_balance:
        raise HTTPException(status_code=400, detail="Insufficient available virtual balance for withdrawal.")
    acc.available_balance = round(acc.available_balance - req.amount, 2)
    acc.initial_capital = round(max(0.0, acc.initial_capital - req.amount), 2)
    db.add(AccountLedger(
        account_id=acc.id,
        tx_type="WITHDRAWAL",
        amount=-req.amount,
        balance_after=acc.available_balance,
        note=req.note or "Simulated virtual withdrawal",
    ))
    await db.commit()
    return {"available_balance": acc.available_balance, "initial_capital": acc.initial_capital}


@router.post("/accounts/{account_id}/kill-switch")
async def toggle_kill_switch(
    account_id: int,
    activate: bool,
    reason: str = "User toggled kill switch",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    acc = await _get_user_account(db, user.id, account_id)
    acc.is_kill_switch_active = activate
    acc.kill_switch_reason = reason if activate else ""
    await db.commit()
    return {"account_id": acc.id, "is_kill_switch_active": acc.is_kill_switch_active, "reason": acc.kill_switch_reason}


@router.post("/accounts/{account_id}/reset")
async def reset_account(
    account_id: int,
    new_capital: Optional[float] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    acc = await _get_user_account(db, user.id, account_id)
    # Archive old account and create fresh one so history is preserved!
    acc.is_archived = True
    cap = new_capital if (new_capital and new_capital > 0) else acc.initial_capital
    fresh = VirtualAccount(
        user_id=user.id,
        name=acc.name,
        description=f"Reset from archived account #{acc.id}",
        currency=acc.currency,
        initial_capital=cap,
        available_balance=cap,
    )
    db.add(fresh)
    await db.flush()
    db.add(RiskConfig(account_id=fresh.id))
    db.add(AccountLedger(
        account_id=fresh.id,
        tx_type="RESET",
        amount=cap,
        balance_after=cap,
        note=f"Fresh virtual account after archiving #{acc.id}",
    ))
    await db.commit()
    await db.refresh(fresh)
    return {"archived_account_id": acc.id, "new_account_id": fresh.id, "initial_capital": cap}


@router.post("/orders")
async def place_paper_order(
    req: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    assert_paper_mode()
    acc = await _get_user_account(db, user.id, req.account_id)

    res = await db.execute(select(Instrument).where(Instrument.symbol == req.symbol))
    inst = res.scalar_one_or_none()
    exchange = inst.exchange if inst else "CUSTOM"
    asset_class = "option" if req.option_type else (inst.asset_class if inst else "equity")
    lot_size = inst.lot_size if inst else 1.0
    mult = inst.contract_multiplier if inst else 1.0
    margin_pct = inst.margin_estimate_pct if inst else 100.0
    yahoo_sym = inst.yahoo_symbol if inst else req.symbol

    if req.simulated_price is not None and req.simulated_price > 0:
        mkt_price = req.simulated_price
        source = "simulated_replay"
        freshness = "historical"
    else:
        mkt = fetch_ohlcv(req.symbol, yahoo_sym, period="1mo", interval="1d", is_mcx_crude=req.symbol.startswith("MCX_CRUDE"))
        if not mkt.get("last_price"):
            raise HTTPException(status_code=400, detail=f"No market price available for {req.symbol}. Provide a simulated_price or import CSV data.")
        mkt_price = float(mkt["last_price"])
        source = mkt["source"]
        freshness = mkt["freshness"]

    order = await execute_paper_order(
        db=db,
        account=acc,
        symbol=req.symbol,
        exchange=exchange,
        asset_class=asset_class,
        side=req.side,
        order_type=req.order_type,
        quantity=req.quantity,
        market_price=mkt_price,
        limit_price=req.limit_price,
        trigger_price=req.trigger_price,
        stop_loss=req.stop_loss,
        take_profit=req.take_profit,
        lot_size=lot_size,
        contract_multiplier=mult,
        margin_pct=margin_pct,
        slippage_bps=req.slippage_bps,
        strategy_name=req.strategy_name,
        thesis=req.thesis,
        data_source=source,
        freshness=freshness,
        option_type=req.option_type,
        strike=req.strike,
        expiry=req.expiry,
    )
    return {
        "order_id": order.id,
        "status": order.status,
        "symbol": order.symbol,
        "side": order.side,
        "quantity": order.quantity,
        "avg_fill_price": order.avg_fill_price,
        "fees": order.fees,
        "slippage": order.slippage,
        "is_simulated": order.is_simulated,
        "rejection_reason": order.rejection_reason,
    }


@router.get("/accounts/{account_id}/orders")
async def list_orders(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(PaperOrder).where(PaperOrder.account_id == account_id).order_by(PaperOrder.id.desc()))
    orders = res.scalars().all()
    return {
        "orders": [
            {
                "id": o.id,
                "symbol": o.symbol,
                "exchange": o.exchange,
                "asset_class": o.asset_class,
                "side": o.side,
                "order_type": o.order_type,
                "quantity": o.quantity,
                "price": o.price,
                "avg_fill_price": o.avg_fill_price,
                "fees": o.fees,
                "slippage": o.slippage,
                "status": o.status,
                "is_simulated": o.is_simulated,
                "data_source": o.data_source,
                "freshness": o.freshness,
                "rejection_reason": o.rejection_reason,
                "created_at": o.created_at.isoformat(),
                "filled_at": o.filled_at.isoformat() if o.filled_at else None,
            }
            for o in orders
        ]
    }


@router.post("/orders/{order_id}/cancel")
async def cancel_order(order_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(PaperOrder).where(PaperOrder.id == order_id))
    order = res.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")
    await _get_user_account(db, user.id, order.account_id)
    if order.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Cannot cancel order in status {order.status}.")
    order.status = "CANCELLED"
    await db.commit()
    return {"order_id": order.id, "status": order.status}


@router.get("/accounts/{account_id}/positions")
async def list_positions(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(PaperPosition).where(PaperPosition.account_id == account_id).order_by(PaperPosition.is_open.desc(), PaperPosition.id.desc()))
    positions = res.scalars().all()
    return {
        "positions": [
            {
                "id": p.id,
                "symbol": p.symbol,
                "exchange": p.exchange,
                "asset_class": p.asset_class,
                "side": p.side,
                "quantity": p.quantity,
                "lot_size": p.lot_size,
                "contract_multiplier": p.contract_multiplier,
                "avg_entry_price": p.avg_entry_price,
                "last_price": p.last_price,
                "margin_used": p.margin_used,
                "unrealised_pnl": p.unrealised_pnl,
                "realised_pnl": p.realised_pnl,
                "is_open": p.is_open,
                "opened_at": p.opened_at.isoformat(),
            }
            for p in positions
        ]
    }


@router.post("/positions/{position_id}/close")
async def close_position(
    position_id: int,
    simulated_price: Optional[float] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(PaperPosition).where(PaperPosition.id == position_id))
    pos = res.scalar_one_or_none()
    if not pos or not pos.is_open:
        raise HTTPException(status_code=404, detail="Open position not found.")
    acc = await _get_user_account(db, user.id, pos.account_id)
    close_side = "SELL" if pos.side == "LONG" else "BUY"

    inst_res = await db.execute(select(Instrument).where(Instrument.symbol == pos.symbol))
    inst = inst_res.scalar_one_or_none()
    yahoo_sym = inst.yahoo_symbol if inst else pos.symbol

    if simulated_price and simulated_price > 0:
        px = simulated_price
        src, fresh = "simulated_replay", "historical"
    else:
        mkt = fetch_ohlcv(pos.symbol, yahoo_sym, period="1mo", interval="1d", is_mcx_crude=pos.symbol.startswith("MCX_CRUDE"))
        px = float(mkt["last_price"]) if mkt.get("last_price") else pos.last_price
        src, fresh = mkt.get("source", "cache"), mkt.get("freshness", "stale")

    order = await execute_paper_order(
        db=db,
        account=acc,
        symbol=pos.symbol,
        exchange=pos.exchange,
        asset_class=pos.asset_class,
        side=close_side,
        order_type="MARKET",
        quantity=pos.quantity,
        market_price=px,
        lot_size=pos.lot_size,
        contract_multiplier=pos.contract_multiplier,
        margin_pct=100.0,
        data_source=src,
        freshness=fresh,
    )
    return {"closed": True, "order_id": order.id, "fill_price": order.avg_fill_price}


@router.get("/accounts/{account_id}/risk")
async def get_risk_config(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    acc = await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(RiskConfig).where(RiskConfig.account_id == account_id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = RiskConfig(account_id=account_id)
        db.add(cfg)
        await db.commit()
    return {
        "is_kill_switch_active": acc.is_kill_switch_active,
        "kill_switch_reason": acc.kill_switch_reason,
        "config": {
            "max_risk_per_trade_pct": cfg.max_risk_per_trade_pct,
            "max_daily_loss": cfg.max_daily_loss,
            "max_drawdown_pct": cfg.max_drawdown_pct,
            "max_position_size_pct": cfg.max_position_size_pct,
            "max_leverage": cfg.max_leverage,
            "max_margin_utilization_pct": cfg.max_margin_utilization_pct,
            "max_concurrent_positions": cfg.max_concurrent_positions,
            "max_trades_per_day": cfg.max_trades_per_day,
            "require_stop_loss": cfg.require_stop_loss,
        },
    }


@router.put("/accounts/{account_id}/risk")
async def update_risk_config(
    account_id: int,
    req: RiskConfigUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(RiskConfig).where(RiskConfig.account_id == account_id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = RiskConfig(account_id=account_id)
        db.add(cfg)
    for k, v in req.model_dump().items():
        setattr(cfg, k, v)
    await db.commit()
    return {"status": "updated"}


@router.get("/accounts/{account_id}/ledger")
async def get_ledger(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(AccountLedger).where(AccountLedger.account_id == account_id).order_by(AccountLedger.id.desc()).limit(100))
    return {
        "ledger": [
            {"id": l.id, "tx_type": l.tx_type, "amount": l.amount, "balance_after": l.balance_after, "reference_id": l.reference_id, "note": l.note, "created_at": l.created_at.isoformat()}
            for l in res.scalars().all()
        ]
    }


@router.get("/accounts/{account_id}/journal")
async def get_journal(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(TradeJournalEntry).where(TradeJournalEntry.account_id == account_id).order_by(TradeJournalEntry.id.desc()))
    entries = res.scalars().all()
    return {
        "entries": [
            {
                "id": e.id,
                "symbol": e.symbol,
                "side": e.side,
                "quantity": e.quantity,
                "entry_price": e.entry_price,
                "exit_price": e.exit_price,
                "entry_time": e.entry_time.isoformat(),
                "exit_time": e.exit_time.isoformat() if e.exit_time else None,
                "strategy_name": e.strategy_name,
                "thesis": e.thesis,
                "realised_pnl": e.realised_pnl,
                "fees": e.fees,
                "exit_reason": e.exit_reason,
                "notes": e.notes,
            }
            for e in entries
        ]
    }


@router.patch("/journal/{entry_id}")
async def update_journal_note(
    entry_id: int,
    req: JournalNoteUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(TradeJournalEntry).where(TradeJournalEntry.id == entry_id))
    entry = res.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    await _get_user_account(db, user.id, entry.account_id)
    entry.notes = req.notes
    if req.thesis is not None:
        entry.thesis = req.thesis
    await db.commit()
    return {"status": "updated"}


@router.get("/accounts/{account_id}/journal/export")
async def export_journal_csv(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await _get_user_account(db, user.id, account_id)
    res = await db.execute(select(TradeJournalEntry).where(TradeJournalEntry.account_id == account_id).order_by(TradeJournalEntry.id.asc()))
    entries = res.scalars().all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Symbol", "Side", "Qty", "EntryPrice", "ExitPrice", "EntryTime", "ExitTime", "Strategy", "RealisedPnL", "Fees", "Notes"])
    for e in entries:
        writer.writerow([e.id, e.symbol, e.side, e.quantity, e.entry_price, e.exit_price, e.entry_time.isoformat(), e.exit_time.isoformat() if e.exit_time else "", e.strategy_name, e.realised_pnl, e.fees, e.notes])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=journal_acc_{account_id}.csv"})


@router.get("/accounts/{account_id}/performance")
async def account_performance(account_id: int, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    acc = await _get_user_account(db, user.id, account_id)
    j_res = await db.execute(select(TradeJournalEntry).where(TradeJournalEntry.account_id == account_id, TradeJournalEntry.exit_price != None))  # noqa: E711
    closed = j_res.scalars().all()
    wins = [c.realised_pnl for c in closed if c.realised_pnl > 0]
    losses = [c.realised_pnl for c in closed if c.realised_pnl <= 0]
    win_rate = round((len(wins) / len(closed)) * 100.0, 2) if closed else 0.0
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    profit_factor = round(gross_win / gross_loss, 2) if gross_loss > 0 else (99.9 if gross_win > 0 else 0.0)
    return {
        "account_id": acc.id,
        "currency": acc.currency,
        "initial_capital": acc.initial_capital,
        "available_balance": acc.available_balance,
        "used_margin": acc.used_margin,
        "realised_pnl": acc.realised_pnl,
        "total_fees_paid": acc.total_fees_paid,
        "total_closed_trades": len(closed),
        "win_rate_pct": win_rate,
        "profit_factor": profit_factor,
        "avg_win": round(sum(wins) / len(wins), 2) if wins else 0.0,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else 0.0,
    }
