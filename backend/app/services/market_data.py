"""Market Data Service: yfinance, Stooq fallback, Parquet caching, DuckDB queries, CSV import.
Never fabricates fake live prices. Clearly labels freshness and source.
"""
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import io
import duckdb
import httpx
import pandas as pd
import yfinance as yf

from app.core.config import settings
from app.services.provider_registry import Freshness, provider_registry


def _parquet_path(symbol: str, interval: str) -> Path:
    safe = symbol.replace("=", "_").replace("^", "_").replace("/", "_").replace(":", "_")
    return Path(settings.PARQUET_DIR) / f"{safe}_{interval}.parquet"


def save_ohlcv_parquet(symbol: str, interval: str, df: pd.DataFrame) -> None:
    if df.empty:
        return
    path = _parquet_path(symbol, interval)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def load_ohlcv_parquet(symbol: str, interval: str) -> pd.DataFrame:
    path = _parquet_path(symbol, interval)
    if not path.exists():
        return pd.DataFrame()
    try:
        # Query via DuckDB for fast analytical reads over Parquet
        con = duckdb.connect()
        df = con.execute(f"SELECT * FROM read_parquet('{path.as_posix()}') ORDER BY timestamp ASC").df()
        con.close()
        return df
    except Exception:
        return pd.read_parquet(path)


def _normalize_yf_df(df: pd.DataFrame, source: str, unit: str = "") -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df.reset_index()
    ts_col = "Datetime" if "Datetime" in df.columns else ("Date" if "Date" in df.columns else df.columns[0])
    df = df.rename(
        columns={
            ts_col: "timestamp",
            "Open": "open",
            "High": "high",
            "Low": "low",
            "Close": "close",
            "Volume": "volume",
        }
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    for col in ("open", "high", "low", "close"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if "volume" not in df.columns:
        df["volume"] = 0.0
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["open", "high", "low", "close"])
    df["source"] = source
    df["retrieved_at"] = datetime.now(timezone.utc).isoformat()
    return df[["timestamp", "open", "high", "low", "close", "volume", "source", "retrieved_at"]]


def fetch_ohlcv(
    symbol: str,
    yahoo_symbol: str,
    period: str = "6mo",
    interval: str = "1d",
    is_mcx_crude: bool = False,
) -> Dict[str, Any]:
    """Fetch OHLCV data with Parquet caching and honest freshness/source metadata."""
    freshness = Freshness.DELAYED if interval in ("1m", "5m", "15m", "30m", "1h") else Freshness.EOD
    source = "yfinance"
    note = "Delayed public market data via Yahoo Finance."

    try:
        if is_mcx_crude:
            wti_df = yf.Ticker("CL=F").history(period=period, interval=interval)
            fx_df = yf.Ticker("USDINR=X").history(period=period, interval=interval)
            wti_norm = _normalize_yf_df(wti_df, "derived_wti_usdinr")
            fx_norm = _normalize_yf_df(fx_df, "derived_wti_usdinr")
            if not wti_norm.empty and not fx_norm.empty:
                fx_map = fx_norm.set_index("timestamp")["close"]
                last_fx = float(fx_norm["close"].iloc[-1])
                wti_norm["fx"] = wti_norm["timestamp"].map(fx_map).ffill().bfill().fillna(last_fx)
                for col in ("open", "high", "low", "close"):
                    wti_norm[col] = (wti_norm[col] * wti_norm["fx"]).round(2)
                df = wti_norm.drop(columns=["fx"])
                source = "derived_wti_usdinr"
                note = "Derived INR/bbl proxy (WTI CL=F × USD/INR). Verify exact MCX contract quotes before trading."
            else:
                df = pd.DataFrame()
        else:
            ticker = yf.Ticker(yahoo_symbol or symbol)
            raw = ticker.history(period=period, interval=interval)
            df = _normalize_yf_df(raw, "yfinance")

        if not df.empty:
            provider_registry.record_success("yfinance", freshness)
            save_ohlcv_parquet(symbol, interval, df)
            records = df.to_dict(orient="records")
            last = records[-1]
            prev = records[-2] if len(records) > 1 else last
            change = round(float(last["close"]) - float(prev["close"]), 4)
            pct_change = round((change / float(prev["close"])) * 100, 2) if float(prev["close"]) else 0.0
            return {
                "symbol": symbol,
                "interval": interval,
                "source": source,
                "freshness": freshness.value,
                "note": note,
                "last_price": float(last["close"]),
                "change": change,
                "pct_change": pct_change,
                "last_timestamp": last["timestamp"],
                "retrieved_at": last["retrieved_at"],
                "candles": records,
            }
    except Exception as exc:
        provider_registry.record_failure("yfinance", str(exc))

    # Fallback 1: Stooq for daily data
    if interval == "1d" and not is_mcx_crude:
        stooq_sym = yahoo_symbol.lower()
        if not stooq_sym.endswith(".us") and "=" not in stooq_sym and "." not in stooq_sym and not stooq_sym.startswith("^"):
            stooq_sym = f"{stooq_sym}.us"
        try:
            resp = httpx.get(f"https://stooq.com/q/d/l/?s={stooq_sym}&i=d", timeout=8.0)
            if resp.status_code == 200 and "Date,Open,High,Low,Close" in resp.text:
                sdf = pd.read_csv(io.StringIO(resp.text))
                sdf = sdf.rename(columns={"Date": "timestamp", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
                sdf["timestamp"] = pd.to_datetime(sdf["timestamp"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                if "volume" not in sdf.columns:
                    sdf["volume"] = 0.0
                sdf["source"] = "stooq"
                sdf["retrieved_at"] = datetime.now(timezone.utc).isoformat()
                sdf = sdf.tail(180)
                if not sdf.empty:
                    provider_registry.record_success("stooq", Freshness.EOD)
                    save_ohlcv_parquet(symbol, interval, sdf)
                    records = sdf.to_dict(orient="records")
                    last = records[-1]
                    prev = records[-2] if len(records) > 1 else last
                    change = round(float(last["close"]) - float(prev["close"]), 4)
                    pct_change = round((change / float(prev["close"])) * 100, 2) if float(prev["close"]) else 0.0
                    return {
                        "symbol": symbol,
                        "interval": interval,
                        "source": "stooq",
                        "freshness": Freshness.EOD.value,
                        "note": "EOD fallback via Stooq.",
                        "last_price": float(last["close"]),
                        "change": change,
                        "pct_change": pct_change,
                        "last_timestamp": last["timestamp"],
                        "retrieved_at": last["retrieved_at"],
                        "candles": records,
                    }
        except Exception as exc:
            provider_registry.record_failure("stooq", str(exc))

    # Fallback 2: Local Parquet cache (marked STALE)
    cached = load_ohlcv_parquet(symbol, interval)
    if not cached.empty:
        records = cached.to_dict(orient="records")
        last = records[-1]
        prev = records[-2] if len(records) > 1 else last
        change = round(float(last["close"]) - float(prev["close"]), 4)
        pct_change = round((change / float(prev["close"])) * 100, 2) if float(prev["close"]) else 0.0
        return {
            "symbol": symbol,
            "interval": interval,
            "source": f"{last.get('source', 'cache')} (cached)",
            "freshness": Freshness.STALE.value,
            "note": "Live/upstream feed unavailable; showing locally cached Parquet data.",
            "last_price": float(last["close"]),
            "change": change,
            "pct_change": pct_change,
            "last_timestamp": last["timestamp"],
            "retrieved_at": last.get("retrieved_at", ""),
            "candles": records,
        }

    # Honest Unavailable Response
    return {
        "symbol": symbol,
        "interval": interval,
        "source": "none",
        "freshness": Freshness.UNAVAILABLE.value,
        "note": "Data unavailable from free providers. Use CSV Import to load historical data.",
        "last_price": None,
        "change": None,
        "pct_change": None,
        "last_timestamp": None,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "candles": [],
    }


def import_csv_ohlcv(
    symbol: str,
    interval: str,
    csv_bytes: bytes,
    col_map: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Import user CSV OHLCV data into Parquet storage."""
    col_map = col_map or {}
    df = pd.read_csv(io.BytesIO(csv_bytes))
    rename_map = {}
    for target in ("timestamp", "open", "high", "low", "close", "volume"):
        src = col_map.get(target)
        if src and src in df.columns:
            rename_map[src] = target
        else:
            for c in df.columns:
                if c.strip().lower() in (target, "date", "datetime", "time") and target == "timestamp":
                    rename_map[c] = "timestamp"
                    break
                if c.strip().lower() == target:
                    rename_map[c] = target
                    break
    df = df.rename(columns=rename_map)
    required = {"timestamp", "open", "high", "low", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required CSV columns: {', '.join(sorted(missing))}")

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    for col in ("open", "high", "low", "close"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if "volume" not in df.columns:
        df["volume"] = 0.0
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0)
    df = df.dropna(subset=["open", "high", "low", "close"]).sort_values("timestamp")
    df["source"] = "csv_import"
    df["retrieved_at"] = datetime.now(timezone.utc).isoformat()
    df = df[["timestamp", "open", "high", "low", "close", "volume", "source", "retrieved_at"]]

    save_ohlcv_parquet(symbol, interval, df)
    provider_registry.record_success("csv_import", Freshness.HISTORICAL)
    return {"symbol": symbol, "interval": interval, "rows_imported": len(df)}
