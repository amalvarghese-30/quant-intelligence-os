"""Dedicated Crude Oil & Commodity Intelligence Service.
Follows the Crude Oil Trading Cheat Sheet specification:
- WTI, Brent, MCX Crude Oil / Mini (derived with USD/INR), Brent-WTI spread
- Futures term structure (Contango vs Backwardation, roll yield, rollover calendar)
- CFTC Commitments of Traders (COT) public Socrata API
- EIA inventory integration (when free EIA_API_KEY is configured) + surprise calculator
- Hypothetical scenario modeling (explicitly labeled as non-forecast)
"""
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
import yfinance as yf

from app.core.config import settings
from app.services.market_data import fetch_ohlcv
from app.services.provider_registry import Freshness, provider_registry

MONTH_CODES = ["F", "G", "H", "J", "K", "M", "N", "Q", "U", "V", "X", "Z"]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _upcoming_nymex_contracts(n: int = 6) -> List[Dict[str, str]]:
    now = datetime.now(timezone.utc)
    contracts = []
    m = now.month  # 1-12
    y = now.year
    for i in range(n):
        # Next delivery month starts at m+1
        dm = ((m + i) % 12) + 1
        dy = y + ((m + i) // 12)
        code = MONTH_CODES[dm - 1]
        yr2 = str(dy)[-2:]
        contracts.append({
            "contract": f"CL{code}{yr2}.NYM",
            "label": f"{MONTH_NAMES[dm - 1]} {dy}",
            "month": f"{dy}-{dm:02d}",
        })
    return contracts


def get_crude_dashboard() -> Dict[str, Any]:
    wti = fetch_ohlcv("WTI", "CL=F", period="3mo", interval="1d")
    brent = fetch_ohlcv("BRENT", "BZ=F", period="3mo", interval="1d")
    usdinr = fetch_ohlcv("USDINR", "USDINR=X", period="3mo", interval="1d")

    wti_px = wti.get("last_price")
    brent_px = brent.get("last_price")
    fx_px = usdinr.get("last_price")

    brent_wti_spread = round(brent_px - wti_px, 2) if (brent_px and wti_px) else None
    mcx_est_inr = round(wti_px * fx_px, 2) if (wti_px and fx_px) else None

    return {
        "benchmarks": {
            "wti": {
                "symbol": "WTI (CL=F)",
                "price": wti_px,
                "change": wti.get("change"),
                "pct_change": wti.get("pct_change"),
                "unit": "USD/bbl",
                "source": wti.get("source"),
                "freshness": wti.get("freshness"),
                "timestamp": wti.get("last_timestamp"),
                "candles": wti.get("candles", [])[-60:],
            },
            "brent": {
                "symbol": "Brent (BZ=F)",
                "price": brent_px,
                "change": brent.get("change"),
                "pct_change": brent.get("pct_change"),
                "unit": "USD/bbl",
                "source": brent.get("source"),
                "freshness": brent.get("freshness"),
                "timestamp": brent.get("last_timestamp"),
                "candles": brent.get("candles", [])[-60:],
            },
            "usdinr": {
                "symbol": "USD/INR",
                "price": fx_px,
                "change": usdinr.get("change"),
                "pct_change": usdinr.get("pct_change"),
                "unit": "INR/USD",
                "source": usdinr.get("source"),
                "freshness": usdinr.get("freshness"),
            },
            "mcx_crude_proxy": {
                "symbol": "MCX Crude Oil (100 bbl) / Mini (10 bbl)",
                "price_inr_per_bbl": mcx_est_inr,
                "standard_lot_value_inr": round(mcx_est_inr * 100, 2) if mcx_est_inr else None,
                "mini_lot_value_inr": round(mcx_est_inr * 10, 2) if mcx_est_inr else None,
                "source": "derived_wti_usdinr",
                "freshness": wti.get("freshness"),
                "note": "Derived from WTI × USD/INR. Confirm exact MCX quotes with exchange/broker.",
            },
        },
        "spreads": {
            "brent_wti_spread_usd": brent_wti_spread,
            "interpretation": (
                "Brent trading at a premium to WTI."
                if (brent_wti_spread is not None and brent_wti_spread > 0)
                else "WTI trading at parity or premium to Brent."
            ),
        },
    }


def get_futures_curve() -> Dict[str, Any]:
    """Fetch individual WTI forward contract prices to build the term structure."""
    contracts = _upcoming_nymex_contracts(6)
    curve_points = []
    for c in contracts:
        try:
            hist = yf.Ticker(c["contract"]).history(period="5d", interval="1d")
            if not hist.empty:
                px = round(float(hist["Close"].iloc[-1]), 2)
                vol = float(hist["Volume"].iloc[-1]) if "Volume" in hist else 0.0
                curve_points.append({
                    "contract": c["contract"],
                    "label": c["label"],
                    "month": c["month"],
                    "price": px,
                    "volume": vol,
                    "available": True,
                })
        except Exception:
            continue

    if len(curve_points) < 2:
        return {
            "available": False,
            "structure": "Unavailable",
            "points": curve_points,
            "front_next_spread": None,
            "annualized_roll_yield_pct": None,
            "note": "Insufficient forward contract quotes from Yahoo Finance to construct curve.",
        }

    front = curve_points[0]["price"]
    second = curve_points[1]["price"]
    spread = round(second - front, 2)
    # Positive roll yield for long position occurs in backwardation (front > second)
    monthly_roll_yield = ((front - second) / front) * 100.0 if front else 0.0
    annualized_roll_yield = round(monthly_roll_yield * 12.0, 2)

    if spread > 0.05:
        structure = "Contango"
        explanation = "Later contracts cost more than the front month (market well-supplied; rolling long positions incurs negative roll yield)."
    elif spread < -0.05:
        structure = "Backwardation"
        explanation = "Near contracts cost more than later months (tight physical supply; rolling long positions earns positive roll yield)."
    else:
        structure = "Flat"
        explanation = "Front and next-month contracts are near parity."

    return {
        "available": True,
        "structure": structure,
        "explanation": explanation,
        "front_contract": curve_points[0]["contract"],
        "front_price": front,
        "next_contract": curve_points[1]["contract"],
        "next_price": second,
        "front_next_spread": spread,
        "annualized_roll_yield_pct": annualized_roll_yield,
        "points": curve_points,
        "roll_rule_note": "Individual contract quotes shown separately from back-adjusted continuous series.",
        "source": "yfinance (NYMEX individual contracts)",
    }


def get_cftc_cot_crude() -> Dict[str, Any]:
    """Fetch CFTC Commitments of Traders (Disaggregated / Legacy) for WTI Crude Oil via public Socrata API."""
    url = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
    params = {
        "$where": "market_and_exchange_names like '%CRUDE OIL, LIGHT SWEET%'",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": 12,
    }
    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        if resp.status_code == 200:
            rows = resp.json()
            if rows:
                provider_registry.record_success("cftc", Freshness.EOD)
                formatted = []
                for r in rows:
                    nc_long = float(r.get("noncomm_positions_long_all", 0) or 0)
                    nc_short = float(r.get("noncomm_positions_short_all", 0) or 0)
                    comm_long = float(r.get("comm_positions_long_all", 0) or 0)
                    comm_short = float(r.get("comm_positions_short_all", 0) or 0)
                    oi = float(r.get("open_interest_all", 0) or 0)
                    formatted.append({
                        "date": r.get("report_date_as_yyyy_mm_dd", "")[:10],
                        "open_interest": oi,
                        "noncomm_long": nc_long,
                        "noncomm_short": nc_short,
                        "noncomm_net": nc_long - nc_short,
                        "comm_long": comm_long,
                        "comm_short": comm_short,
                        "comm_net": comm_long - comm_short,
                    })
                return {
                    "available": True,
                    "source": "CFTC Public Reporting API",
                    "contract": rows[0].get("market_and_exchange_names", "WTI Crude Oil"),
                    "records": list(reversed(formatted)),
                }
    except Exception as exc:
        provider_registry.record_failure("cftc", str(exc))

    return {
        "available": False,
        "source": "CFTC Public Reporting API",
        "records": [],
        "message": "CFTC COT feed temporarily unreachable. Use CSV import for offline COT data.",
    }


def get_eia_inventories() -> Dict[str, Any]:
    """Fetch EIA weekly crude inventories if free EIA_API_KEY is configured."""
    if not settings.EIA_API_KEY:
        return {
            "available": False,
            "source": "EIA Open Data API v2",
            "records": [],
            "message": "EIA_API_KEY is not configured. Register for a free key at eia.gov/opendata or enter Actual vs Consensus manually in the Surprise Calculator.",
        }
    url = "https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
    params = {
        "api_key": settings.EIA_API_KEY,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[series][]": "WCESTUS1",  # US Ending Stocks excluding SPR of Crude Oil
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 16,
    }
    try:
        resp = httpx.get(url, params=params, timeout=10.0)
        if resp.status_code == 200:
            data = resp.json().get("response", {}).get("data", [])
            provider_registry.record_success("eia", Freshness.EOD)
            records = [
                {"period": d.get("period"), "stocks_thousand_bbl": float(d.get("value", 0))}
                for d in reversed(data)
            ]
            for i in range(1, len(records)):
                records[i]["weekly_change_kbbl"] = round(
                    records[i]["stocks_thousand_bbl"] - records[i - 1]["stocks_thousand_bbl"], 1
                )
            return {"available": True, "source": "EIA Open Data API v2", "records": records}
    except Exception as exc:
        provider_registry.record_failure("eia", str(exc))

    return {"available": False, "source": "EIA Open Data API v2", "records": [], "message": "EIA request failed."}


def calculate_inventory_surprise(actual_change_mbbl: float, consensus_change_mbbl: Optional[float]) -> Dict[str, Any]:
    """Calculate EIA inventory surprise ONLY when both actual and consensus are genuinely provided."""
    if consensus_change_mbbl is None:
        return {
            "calculable": False,
            "message": "Consensus estimate is missing. Never substitute prior week data for missing consensus.",
        }
    surprise = round(actual_change_mbbl - consensus_change_mbbl, 3)
    if surprise > 0.5:
        bias = "Bearish surprise (larger build / smaller draw than expected)"
    elif surprise < -0.5:
        bias = "Bullish surprise (larger draw / smaller build than expected)"
    else:
        bias = "In-line with consensus"
    return {
        "calculable": True,
        "actual_mbbl": actual_change_mbbl,
        "consensus_mbbl": consensus_change_mbbl,
        "surprise_mbbl": surprise,
        "interpretation": bias,
    }


def run_crude_scenario(
    current_wti: float,
    current_usdinr: float,
    wti_shock_pct: float,
    usdinr_shock_pct: float,
    position_lots: float = 1.0,
    contract_type: str = "MCX_CRUDEOIL",
) -> Dict[str, Any]:
    """Hypothetical scenario P&L model for WTI / MCX Crude Oil. Not a forecast."""
    multiplier = 100.0 if contract_type == "MCX_CRUDEOIL" else (10.0 if contract_type == "MCX_CRUDEOILM" else 1000.0)
    new_wti = current_wti * (1.0 + wti_shock_pct / 100.0)
    new_fx = current_usdinr * (1.0 + usdinr_shock_pct / 100.0)

    if contract_type.startswith("MCX"):
        old_px = current_wti * current_usdinr
        new_px = new_wti * new_fx
        currency = "INR"
    else:
        old_px = current_wti
        new_px = new_wti
        currency = "USD"

    pnl = (new_px - old_px) * multiplier * position_lots
    return {
        "disclaimer": "HYPOTHETICAL SCENARIO MODEL ONLY — NOT A FORECAST.",
        "contract_type": contract_type,
        "multiplier": multiplier,
        "currency": currency,
        "base_wti_usd": round(current_wti, 2),
        "scenario_wti_usd": round(new_wti, 2),
        "base_usdinr": round(current_usdinr, 2),
        "scenario_usdinr": round(new_fx, 2),
        "base_contract_price": round(old_px, 2),
        "scenario_contract_price": round(new_px, 2),
        "estimated_pnl": round(pnl, 2),
    }
