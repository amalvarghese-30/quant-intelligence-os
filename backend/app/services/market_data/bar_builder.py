"""Completed 1m / 5m bar builder for CPU-bounded completed-bar inference."""
from typing import List
import pandas as pd
from app.services.market_data.provider_base import NormalizedBar


def resample_to_5m(bars_1m: List[NormalizedBar]) -> List[NormalizedBar]:
    """Aggregate completed 1-minute NormalizedBars into 5-minute completed bars."""
    if not bars_1m:
        return []
    df = pd.DataFrame([
        {
            "ts": pd.to_datetime(b.timestamp_utc, utc=True),
            "open": b.open,
            "high": b.high,
            "low": b.low,
            "close": b.close,
            "volume": b.volume,
            "open_interest": b.open_interest,
        }
        for b in bars_1m
    ]).set_index("ts").sort_index()

    agg = df.resample("5min").agg({
        "open": "first",
        "high": "max",
        "low": "min",
        "close": "last",
        "volume": "sum",
        "open_interest": "last",
    }).dropna(subset=["open", "high", "low", "close"])

    ref = bars_1m[-1]
    out: List[NormalizedBar] = []
    for ts, row in agg.iterrows():
        out.append(
            NormalizedBar(
                symbol=ref.symbol,
                exchange=ref.exchange,
                expiry=ref.expiry,
                interval="5m",
                timestamp_utc=ts.isoformat(),
                received_at_utc=ref.received_at_utc,
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
                open_interest=float(row["open_interest"]),
                source=ref.source,
                is_executable=ref.is_executable,
                instrument_type=ref.instrument_type,
                strike=ref.strike,
                option_type=ref.option_type,
            )
        )
    return out
