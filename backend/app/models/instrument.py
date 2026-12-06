"""Instrument registry model."""
from datetime import datetime, timezone
from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Instrument(Base):
    __tablename__ = "instruments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    symbol: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    yahoo_symbol: Mapped[str] = mapped_column(String(50), default="")
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    exchange: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    asset_class: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # equity, index, future, commodity, forex, crypto
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="USD")
    contract_month: Mapped[str] = mapped_column(String(20), default="")
    expiry_date: Mapped[str] = mapped_column(String(20), default="")
    lot_size: Mapped[float] = mapped_column(Float, default=1.0)
    contract_multiplier: Mapped[float] = mapped_column(Float, default=1.0)
    tick_size: Mapped[float] = mapped_column(Float, default=0.01)
    tick_value: Mapped[float] = mapped_column(Float, default=0.01)
    trading_hours: Mapped[str] = mapped_column(String(100), default="")
    settlement_method: Mapped[str] = mapped_column(String(40), default="Cash")
    margin_estimate_pct: Mapped[float] = mapped_column(Float, default=100.0)
    margin_source: Mapped[str] = mapped_column(String(120), default="Configurable estimate")
    unit_label: Mapped[str] = mapped_column(String(40), default="unit")
    data_source: Mapped[str] = mapped_column(String(60), default="yfinance")
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
