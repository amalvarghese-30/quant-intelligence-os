"""Paper Trading & Risk Management Engine.
Strict isolation: TRADING_MODE=paper, LIVE_TRADING_ENABLED=false.
Risk checks cannot be bypassed before order entry.
"""
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.paper_trading import (
    AccountLedger,
    PaperOrder,
    PaperPosition,
    RiskConfig,
    TradeJournalEntry,
    VirtualAccount,
)
from app.models.user import AlertNotification


def assert_paper_mode() -> None:
    if settings.TRADING_MODE != "paper" or settings.LIVE_TRADING_ENABLED:
        raise RuntimeError("Live trading is strictly disabled in this release. Only paper trading is permitted.")


def compute_simulated_fees(notional: float, asset_class: str, currency: str) -> float:
    """Realistic simulated brokerage + exchange/STT/stamp charges."""
    if currency == "INR":
        brokerage = min(20.0, notional * 0.0003)
        exchange_taxes = notional * (0.0005 if asset_class in ("future", "option", "commodity") else 0.001)
        return round(brokerage + exchange_taxes, 2)
    # USD
    return round(max(1.0, notional * 0.0005), 2)


async def evaluate_pre_trade_risk(
    db: AsyncSession,
    account: VirtualAccount,
    symbol: str,
    side: str,
    quantity: float,
    price: float,
    lot_size: float,
    contract_multiplier: float,
    margin_pct: float,
    stop_loss: Optional[float],
) -> Dict[str, Any]:
    """Independent Risk Engine gatekeeper. Returns {allowed: bool, reason: str}."""
    if account.is_kill_switch_active:
        return {"allowed": False, "reason": f"KILL SWITCH ACTIVE: {account.kill_switch_reason or 'Trading halted by risk engine.'}"}

    res = await db.execute(select(RiskConfig).where(RiskConfig.account_id == account.id))
    cfg = res.scalar_one_or_none()
    if not cfg:
        cfg = RiskConfig(account_id=account.id)
        db.add(cfg)
        await db.flush()

    if cfg.require_stop_loss and stop_loss is None:
        return {"allowed": False, "reason": "Risk rule requires a Stop-Loss on every order."}

    notional = abs(quantity * lot_size * contract_multiplier * price)
    required_margin = notional * (margin_pct / 100.0)
    total_equity = account.available_balance + account.used_margin

    # Check if closing an existing opposite position (allow risk-reducing trades!)
    pos_res = await db.execute(
        select(PaperPosition).where(
            PaperPosition.account_id == account.id,
            PaperPosition.symbol == symbol,
            PaperPosition.is_open == True,  # noqa: E712
        )
    )
    existing_pos = pos_res.scalar_one_or_none()
    is_reducing = existing_pos and (
        (existing_pos.side == "LONG" and side == "SELL")
        or (existing_pos.side == "SHORT" and side == "BUY")
    )
    if is_reducing:
        return {"allowed": True, "reason": "Risk-reducing order permitted.", "required_margin": 0.0}

    if required_margin > account.available_balance:
        return {
            "allowed": False,
            "reason": f"Insufficient virtual margin/cash. Required: {required_margin:.2f}, Available: {account.available_balance:.2f}",
        }

    if total_equity > 0:
        pos_pct = (notional / total_equity) * 100.0
        if pos_pct > cfg.max_position_size_pct * cfg.max_leverage:
            return {
                "allowed": False,
                "reason": f"Position notional ({pos_pct:.1f}% of equity) exceeds max position/leverage limit.",
            }
        new_margin_util = ((account.used_margin + required_margin) / total_equity) * 100.0
        if new_margin_util > cfg.max_margin_utilization_pct:
            return {
                "allowed": False,
                "reason": f"Margin utilization ({new_margin_util:.1f}%) would exceed limit ({cfg.max_margin_utilization_pct}%).",
            }

        dd_pct = ((account.initial_capital - total_equity) / account.initial_capital) * 100.0 if account.initial_capital > 0 else 0.0
        if dd_pct >= cfg.max_drawdown_pct:
            account.is_kill_switch_active = True
            account.kill_switch_reason = f"Portfolio drawdown ({dd_pct:.2f}%) breached max limit ({cfg.max_drawdown_pct}%)."
            return {"allowed": False, "reason": account.kill_switch_reason}

    # Concurrent positions check
    open_count_res = await db.execute(
        select(func.count(PaperPosition.id)).where(
            PaperPosition.account_id == account.id,
            PaperPosition.is_open == True,  # noqa: E712
        )
    )
    open_count = open_count_res.scalar() or 0
    if open_count >= cfg.max_concurrent_positions and not existing_pos:
        return {"allowed": False, "reason": f"Max concurrent positions ({cfg.max_concurrent_positions}) reached."}

    # Daily trades check
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_orders_res = await db.execute(
        select(func.count(PaperOrder.id)).where(
            PaperOrder.account_id == account.id,
            PaperOrder.created_at >= today_start,
        )
    )
    today_orders = today_orders_res.scalar() or 0
    if today_orders >= cfg.max_trades_per_day:
        return {"allowed": False, "reason": f"Max trades per day ({cfg.max_trades_per_day}) reached."}

    return {"allowed": True, "reason": "Passed all risk checks.", "required_margin": round(required_margin, 2)}


async def execute_paper_order(
    db: AsyncSession,
    account: VirtualAccount,
    symbol: str,
    exchange: str,
    asset_class: str,
    side: str,
    order_type: str,
    quantity: float,
    market_price: float,
    limit_price: Optional[float] = None,
    trigger_price: Optional[float] = None,
    stop_loss: Optional[float] = None,
    take_profit: Optional[float] = None,
    lot_size: float = 1.0,
    contract_multiplier: float = 1.0,
    margin_pct: float = 100.0,
    slippage_bps: float = 5.0,
    strategy_name: str = "Manual",
    thesis: str = "",
    data_source: str = "yfinance",
    freshness: str = "delayed",
    option_type: str = "",
    strike: Optional[float] = None,
    expiry: str = "",
) -> PaperOrder:
    """Place and simulate execution of a paper order."""
    assert_paper_mode()
    side = side.upper()
    order_type = order_type.upper()

    ref_price = limit_price if (order_type == "LIMIT" and limit_price) else market_price
    risk = await evaluate_pre_trade_risk(
        db, account, symbol, side, quantity, ref_price, lot_size, contract_multiplier, margin_pct, stop_loss
    )

    order = PaperOrder(
        account_id=account.id,
        symbol=symbol,
        exchange=exchange,
        asset_class=asset_class,
        side=side,
        order_type=order_type,
        quantity=quantity,
        lot_size=lot_size,
        price=limit_price,
        trigger_price=trigger_price,
        stop_loss=stop_loss,
        take_profit=take_profit,
        option_type=option_type,
        strike=strike,
        expiry=expiry,
        strategy_name=strategy_name,
        thesis=thesis,
        data_source=data_source,
        freshness=freshness,
        is_simulated=True,
    )

    if not risk["allowed"]:
        order.status = "REJECTED"
        order.rejection_reason = risk["reason"]
        db.add(order)
        db.add(AlertNotification(
            user_id=account.user_id,
            category="RISK",
            severity="CRITICAL",
            title=f"Paper Order Rejected ({symbol})",
            message=risk["reason"],
        ))
        await db.commit()
        await db.refresh(order)
        return order

    # Determine if order fills immediately or stays PENDING
    should_fill_now = order_type == "MARKET"
    if order_type == "LIMIT" and limit_price is not None:
        if (side == "BUY" and market_price <= limit_price) or (side == "SELL" and market_price >= limit_price):
            should_fill_now = True

    if not should_fill_now:
        order.status = "PENDING"
        db.add(order)
        await db.commit()
        await db.refresh(order)
        return order

    return await _fill_order(db, account, order, market_price, contract_multiplier, margin_pct, slippage_bps)


async def _fill_order(
    db: AsyncSession,
    account: VirtualAccount,
    order: PaperOrder,
    market_price: float,
    contract_multiplier: float,
    margin_pct: float,
    slippage_bps: float,
) -> PaperOrder:
    slip_frac = slippage_bps / 10000.0
    fill_px = market_price * (1.0 + slip_frac) if order.side == "BUY" else market_price * (1.0 - slip_frac)
    fill_px = round(fill_px, 4)

    units = order.quantity * order.lot_size * contract_multiplier
    notional = units * fill_px
    fees = compute_simulated_fees(notional, order.asset_class, account.currency)

    order.status = "FILLED"
    order.filled_quantity = order.quantity
    order.avg_fill_price = fill_px
    order.fees = fees
    order.slippage = round(abs(fill_px - market_price) * units, 2)
    order.filled_at = datetime.now(timezone.utc)
    db.add(order)
    await db.flush()

    # Deduct fees
    account.available_balance = round(account.available_balance - fees, 2)
    account.total_fees_paid = round(account.total_fees_paid + fees, 2)
    db.add(AccountLedger(
        account_id=account.id,
        tx_type="FEE",
        amount=-fees,
        balance_after=account.available_balance,
        reference_id=f"ORD-{order.id}",
        note=f"Simulated fees for {order.side} {order.quantity} {order.symbol}",
    ))

    # Update or create position
    pos_res = await db.execute(
        select(PaperPosition).where(
            PaperPosition.account_id == account.id,
            PaperPosition.symbol == order.symbol,
            PaperPosition.is_open == True,  # noqa: E712
        )
    )
    pos = pos_res.scalar_one_or_none()
    req_margin = round(notional * (margin_pct / 100.0), 2)

    if not pos:
        new_pos = PaperPosition(
            account_id=account.id,
            symbol=order.symbol,
            exchange=order.exchange,
            asset_class=order.asset_class,
            side="LONG" if order.side == "BUY" else "SHORT",
            quantity=order.quantity,
            lot_size=order.lot_size,
            contract_multiplier=contract_multiplier,
            avg_entry_price=fill_px,
            last_price=fill_px,
            option_type=order.option_type,
            strike=order.strike,
            expiry=order.expiry,
            margin_used=req_margin,
            unrealised_pnl=0.0,
            is_open=True,
        )
        account.available_balance = round(account.available_balance - req_margin, 2)
        account.used_margin = round(account.used_margin + req_margin, 2)
        db.add(new_pos)
        db.add(AccountLedger(
            account_id=account.id,
            tx_type="MARGIN_LOCK",
            amount=-req_margin,
            balance_after=account.available_balance,
            reference_id=f"ORD-{order.id}",
            note=f"Margin locked for {new_pos.side} {order.symbol}",
        ))
        db.add(TradeJournalEntry(
            account_id=account.id,
            order_id=order.id,
            symbol=order.symbol,
            side=new_pos.side,
            quantity=order.quantity,
            entry_price=fill_px,
            strategy_name=order.strategy_name,
            thesis=order.thesis,
            stop_loss=order.stop_loss,
            target_price=order.take_profit,
            fees=fees,
        ))
    else:
        same_dir = (pos.side == "LONG" and order.side == "BUY") or (pos.side == "SHORT" and order.side == "SELL")
        if same_dir:
            total_qty = pos.quantity + order.quantity
            pos.avg_entry_price = round(((pos.avg_entry_price * pos.quantity) + (fill_px * order.quantity)) / total_qty, 4)
            pos.quantity = total_qty
            pos.last_price = fill_px
            pos.margin_used = round(pos.margin_used + req_margin, 2)
            account.available_balance = round(account.available_balance - req_margin, 2)
            account.used_margin = round(account.used_margin + req_margin, 2)
        else:
            close_qty = min(pos.quantity, order.quantity)
            mult = pos.lot_size * pos.contract_multiplier
            if pos.side == "LONG":
                pnl = (fill_px - pos.avg_entry_price) * close_qty * mult
            else:
                pnl = (pos.avg_entry_price - fill_px) * close_qty * mult
            pnl = round(pnl, 2)
            release_margin = round(pos.margin_used * (close_qty / pos.quantity), 2)

            account.used_margin = round(max(0.0, account.used_margin - release_margin), 2)
            account.available_balance = round(account.available_balance + release_margin + pnl, 2)
            account.realised_pnl = round(account.realised_pnl + pnl, 2)

            pos.realised_pnl = round(pos.realised_pnl + pnl, 2)
            pos.margin_used = round(max(0.0, pos.margin_used - release_margin), 2)
            pos.quantity = round(pos.quantity - close_qty, 6)
            pos.last_price = fill_px

            db.add(AccountLedger(
                account_id=account.id,
                tx_type="REALIZED_PNL",
                amount=pnl + release_margin,
                balance_after=account.available_balance,
                reference_id=f"ORD-{order.id}",
                note=f"Closed {close_qty} {pos.symbol} @ {fill_px} (P&L: {pnl:+.2f})",
            ))

            # Update journal entry
            j_res = await db.execute(
                select(TradeJournalEntry).where(
                    TradeJournalEntry.account_id == account.id,
                    TradeJournalEntry.symbol == pos.symbol,
                    TradeJournalEntry.exit_price == None,  # noqa: E711
                ).order_by(TradeJournalEntry.id.desc())
            )
            j_entry = j_res.scalar_one_or_none()
            if j_entry:
                j_entry.exit_price = fill_px
                j_entry.exit_time = datetime.now(timezone.utc)
                j_entry.realised_pnl = round(j_entry.realised_pnl + pnl, 2)
                j_entry.fees = round(j_entry.fees + fees, 2)
                j_entry.exit_reason = "Manual / Simulated Close"

            if pos.quantity <= 1e-6:
                pos.quantity = 0.0
                pos.is_open = False
                pos.unrealised_pnl = 0.0
                pos.closed_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(order)
    return order
