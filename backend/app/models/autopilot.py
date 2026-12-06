"""Autonomous AI Autopilot configuration and decision log models."""
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AutopilotConfig(Base):
    __tablename__ = "autopilot_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), unique=True, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    interval_seconds: Mapped[int] = mapped_column(Integer, default=300)
    watchlist_csv: Mapped[str] = mapped_column(
        String(500),
        default="WTI,BRENT,MCX_CRUDEOIL,NIFTY50,RELIANCE.NS,GOLD,NATGAS,AAPL",
    )
    min_confidence: Mapped[float] = mapped_column(Float, default=0.58)
    risk_per_trade_pct: Mapped[float] = mapped_column(Float, default=1.5)
    use_ollama: Mapped[bool] = mapped_column(Boolean, default=True)
    use_gods_eye: Mapped[bool] = mapped_column(Boolean, default=True)
    use_patterns: Mapped[bool] = mapped_column(Boolean, default=True)
    use_chronos: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_manage_exits: Mapped[bool] = mapped_column(Boolean, default=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AutopilotDecision(Base):
    __tablename__ = "autopilot_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("virtual_accounts.id"), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)  # BUY | SELL | CLOSE | HOLD
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    composite_score: Mapped[float] = mapped_column(Float, default=0.0)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    take_profit: Mapped[float | None] = mapped_column(Float, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, default=0.0)
    patterns_json: Mapped[str] = mapped_column(Text, default="[]")
    signals_json: Mapped[str] = mapped_column(Text, default="{}")
    gods_eye_json: Mapped[str] = mapped_column(Text, default="[]")
    reasoning: Mapped[str] = mapped_column(Text, default="")
    executed: Mapped[bool] = mapped_column(Boolean, default=False)
    order_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="HOLD")  # EXECUTED, HOLD, RISK_BLOCKED, LOW_CONFIDENCE, ERROR
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
