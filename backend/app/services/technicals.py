"""Technical Indicators, Support/Resistance, Regime Classification & Plain-English Summary.
Pure quantitative computation — never invents indicators when data is missing.
"""
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd


def compute_indicators(candles: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not candles or len(candles) < 5:
        return {
            "available": False,
            "reason": "Insufficient price history (need at least 5 bars).",
            "indicators": {},
            "regime": "Uncertain",
            "summary": "Insufficient data to compute technical indicators.",
        }

    df = pd.DataFrame(candles)
    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    volume = df["volume"].astype(float) if "volume" in df else pd.Series(0.0, index=df.index)

    sma20 = close.rolling(20).mean()
    sma50 = close.rolling(50).mean()
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    macd_signal = macd.ewm(span=9, adjust=False).mean()
    macd_hist = macd - macd_signal

    # RSI(14)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi14 = 100 - (100 / (1 + rs))
    rsi14 = rsi14.fillna(50.0)

    # Bollinger Bands (20, 2)
    bb_mid = sma20
    bb_std = close.rolling(20).std()
    bb_upper = bb_mid + 2 * bb_std
    bb_lower = bb_mid - 2 * bb_std

    # ATR(14)
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    atr14 = tr.rolling(14).mean()

    # ADX(14)
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    atr_smooth = tr.rolling(14).mean().replace(0, np.nan)
    plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(14).mean() / atr_smooth
    minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(14).mean() / atr_smooth
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)).fillna(0.0)
    adx14 = dx.rolling(14).mean().fillna(0.0)

    # VWAP (cumulative over window)
    tp = (high + low + close) / 3.0
    cum_vol = volume.cumsum().replace(0, np.nan)
    vwap = (tp * volume).cumsum() / cum_vol

    # Historical Volatility (annualized 20-bar)
    log_ret = np.log(close / close.shift(1))
    hv20 = log_ret.rolling(20).std() * np.sqrt(252) * 100

    # Volume anomaly z-score
    vol_mean = volume.rolling(20).mean()
    vol_std = volume.rolling(20).std().replace(0, np.nan)
    vol_z = ((volume - vol_mean) / vol_std).fillna(0.0)

    # Support / Resistance (20-bar & 50-bar pivot levels)
    recent = df.tail(min(60, len(df)))
    support_20 = float(recent["low"].tail(20).min())
    resistance_20 = float(recent["high"].tail(20).max())
    support_60 = float(recent["low"].min())
    resistance_60 = float(recent["high"].max())

    last_close = float(close.iloc[-1])
    last_rsi = float(rsi14.iloc[-1])
    last_adx = float(adx14.iloc[-1])
    last_hv = float(hv20.iloc[-1]) if pd.notna(hv20.iloc[-1]) else None
    last_sma20 = float(sma20.iloc[-1]) if pd.notna(sma20.iloc[-1]) else None
    last_sma50 = float(sma50.iloc[-1]) if pd.notna(sma50.iloc[-1]) else None
    last_macd = float(macd.iloc[-1])
    last_macd_sig = float(macd_signal.iloc[-1])
    last_atr = float(atr14.iloc[-1]) if pd.notna(atr14.iloc[-1]) else None
    last_vol_z = float(vol_z.iloc[-1])

    # Transparent Rule-Based Regime Classification
    if len(candles) < 20:
        regime = "Uncertain"
    elif last_hv is not None and last_hv > 45.0:
        regime = "High volatility"
    elif last_adx >= 25.0:
        regime = "Trending"
    elif last_hv is not None and last_hv < 12.0 and last_adx < 20.0:
        regime = "Low volatility"
    elif last_adx < 20.0:
        regime = "Range-bound"
    else:
        regime = "Uncertain"

    # Plain-English computed summary (strictly factual, no speculation)
    notes = []
    if last_sma20 is not None:
        pos = "above" if last_close > last_sma20 else "below"
        notes.append(f"Price ({last_close:.2f}) is {pos} its 20-period SMA ({last_sma20:.2f}).")
    if last_rsi >= 70:
        notes.append(f"RSI(14) is {last_rsi:.1f} (overbought zone >= 70).")
    elif last_rsi <= 30:
        notes.append(f"RSI(14) is {last_rsi:.1f} (oversold zone <= 30).")
    else:
        notes.append(f"RSI(14) is neutral at {last_rsi:.1f}.")
    notes.append(
        f"MACD ({last_macd:.3f}) is {'above' if last_macd > last_macd_sig else 'below'} its signal line ({last_macd_sig:.3f})."
    )
    notes.append(f"Detected regime: {regime} (ADX={last_adx:.1f}" + (f", HV20={last_hv:.1f}%)." if last_hv else ")."))
    if last_vol_z > 2.0:
        notes.append(f"Volume spike detected (z-score {last_vol_z:.2f}).")

    def _series_list(s: pd.Series) -> List[Optional[float]]:
        return [round(float(x), 4) if pd.notna(x) else None for x in s]

    return {
        "available": True,
        "latest": {
            "close": round(last_close, 4),
            "sma20": round(last_sma20, 4) if last_sma20 is not None else None,
            "sma50": round(last_sma50, 4) if last_sma50 is not None else None,
            "rsi14": round(last_rsi, 2),
            "macd": round(last_macd, 4),
            "macd_signal": round(last_macd_sig, 4),
            "atr14": round(last_atr, 4) if last_atr is not None else None,
            "adx14": round(last_adx, 2),
            "hv20_pct": round(last_hv, 2) if last_hv is not None else None,
            "volume_zscore": round(last_vol_z, 2),
            "support_20": round(support_20, 4),
            "resistance_20": round(resistance_20, 4),
            "support_60": round(support_60, 4),
            "resistance_60": round(resistance_60, 4),
        },
        "series": {
            "timestamps": df["timestamp"].tolist(),
            "sma20": _series_list(sma20),
            "sma50": _series_list(sma50),
            "ema12": _series_list(ema12),
            "ema26": _series_list(ema26),
            "rsi14": _series_list(rsi14),
            "macd": _series_list(macd),
            "macd_signal": _series_list(macd_signal),
            "macd_hist": _series_list(macd_hist),
            "bb_upper": _series_list(bb_upper),
            "bb_lower": _series_list(bb_lower),
            "atr14": _series_list(atr14),
            "vwap": _series_list(vwap),
        },
        "regime": regime,
        "summary": " ".join(notes),
    }
