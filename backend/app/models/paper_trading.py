"""Paper trading, virtual accounts, orders, positions, risk config, and trade journal models."""
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VirtualAccount(Base):
    __tablename__ = "virtual_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    currency: Mapped[str] = mapped_column(String(10), default="INR")  # INR | USD
    initial_capital: Mapped[float] = mapped_column(Float, nullable=False, default=100000.0)
    available_balance: Mapped[float] = mapped_column(Float, nullable=False, default=100000.0)
    used_margin: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    realised_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_fees_paid: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_kill_switch_active: Mapped[bool] = mapped_column(Boolean, default=False)
    kill_switch_reason: Mapped[str] = mapped_column(String(255), default="")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AccountLedger(Base):
    __tablename__ = "account_ledger"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), nullable=False, index=True)
    tx_type: Mapped[str] = mapped_column(String(40), nullable=False)  # INITIAL, DEPOSIT, WITHDRAWAL, FEE, REALIZED_PNL, MARGIN_LOCK, MARGIN_RELEASE, SETTLEMENT, RESET
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    balance_after: Mapped[float] = mapped_column(Float, nullable=False)
    reference_id: Mapped[str] = mapped_column(String(80), default="")
    note: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PaperOrder(Base):
    __tablename__ = "paper_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(30), default="NSE")
    asset_class: Mapped[str] = mapped_column(String(30), default="equity")  # equity, future, option, commodity
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # BUY | SELL
    order_type: Mapped[str] = mapped_column(String(20), nullable=False)  # MARKET | LIMIT | STOP_LOSS | STOP_LIMIT | BRACKET
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    lot_size: Mapped[float] = mapped_column(Float, default=1.0)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    trigger_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    leg_group_id: Mapped[str] = mapped_column(String(64), default="")
    option_type: Mapped[str] = mapped_column(String(10), default="")  # CE/CALL | PE/PUT | ""
    strike: Mapped[float | None] = mapped_column(Float, nullable=True)
    expiry: Mapped[str] = mapped_column(String(20), default="")
    status: Mapped[str] = mapped_column(String(25), default="PENDING", index=True)  # PENDING, PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED, EXPIRED
    filled_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    avg_fill_price: Mapped[float] = mapped_column(Float, default=0.0)
    fees: Mapped[float] = mapped_column(Float, default=0.0)
    slippage: Mapped[float] = mapped_column(Float, default=0.0)
    strategy_name: Mapped[str] = mapped_column(String(100), default="Manual")
    thesis: Mapped[str] = mapped_column(Text, default="")
    data_source: Mapped[str] = mapped_column(String(60), default="yfinance")
    freshness: Mapped[str] = mapped_column(String(30), default="delayed")
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    rejection_reason: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PaperPosition(Base):
    __tablename__ = "paper_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(30), default="NSE")
    asset_class: Mapped[str] = mapped_column(String(30), default="equity")
    side: Mapped[str] = mapped_column(String(10), nullable=False)  # LONG | SHORT
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    lot_size: Mapped[float] = mapped_column(Float, default=1.0)
    contract_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    avg_entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    last_price: Mapped[float] = mapped_column(Float, nullable=False)
    option_type: Mapped[str] = mapped_column(String(10), default="")
    strike: Mapped[float | None] = mapped_column(Float, nullable=True)
    expiry: Mapped[str] = mapped_column(String(20), default="")
    margin_used: Mapped[float] = mapped_column(Float, default=0.0)
    unrealised_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    realised_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    delta: Mapped[float] = mapped_column(Float, default=0.0)
    gamma: Mapped[float] = mapped_column(Float, default=0.0)
    theta: Mapped[float] = mapped_column(Float, default=0.0)
    vega: Mapped[float] = mapped_column(Float, default=0.0)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RiskConfig(Base):
    __tablename__ = "risk_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), unique=True, nullable=False)
    max_risk_per_trade_pct: Mapped[float] = mapped_column(Float, default=2.0)
    max_daily_loss: Mapped[float] = mapped_column(Float, default=5000.0)
    max_drawdown_pct: Mapped[float] = mapped_column(Float, default=15.0)
    max_position_size_pct: Mapped[float] = mapped_column(Float, default=25.0)
    max_leverage: Mapped[float] = mapped_column(Float, default=5.0)
    max_margin_utilization_pct: Mapped[float] = mapped_column(Float, default=80.0)
    max_concurrent_positions: Mapped[int] = mapped_column(Integer, default=10)
    max_trades_per_day: Mapped[int] = mapped_column(Integer, default=25)
    require_stop_loss: Mapped[bool] = mapped_column(Boolean, default=False)


class TradeJournalEntry(Base):
    __tablename__ = "trade_journal"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), nullable=False, index=True)
    order_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    side: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    entry_price: Mapped[float] = mapped_column(Float, nullable=False)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    strategy_name: Mapped[str] = mapped_column(String(100), default="Manual")
    thesis: Mapped[str] = mapped_column(Text, default="")
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    target_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    realised_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    fees: Mapped[float] = mapped_column(Float, default=0.0)
    exit_reason: Mapped[str] = mapped_column(String(120), default="")
    notes: Mapped[str] = mapped_column(Text, default="")


class StrategyRun(Base):
    __tablename__ = "strategy_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False)
    strategy_type: Mapped[str] = mapped_column(String(60), nullable=False)
    config_json: Mapped[str] = mapped_column(Text, nullable=False)
    metrics_json: Mapped[str] = mapped_column(Text, nullable=False)
    equity_curve_json: Mapped[str] = mapped_column(Text, nullable=False)
    trades_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
