"""Markets, Instruments, Technical Analysis, Screener, Watchlists, CSV Import & Alerts API."""
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.instrument import Instrument
from app.models.user import AlertNotification, AlertRule, User, Watchlist, WatchlistItem
from app.services.market_data import fetch_ohlcv, import_csv_ohlcv
from app.services.provider_registry import provider_registry
from app.services.technicals import compute_indicators

router = APIRouter(prefix="/api/markets", tags=["markets"])


@router.get("/providers")
async def list_providers():
    return {"providers": provider_registry.list_all()}


@router.get("/instruments")
async def list_instruments(
    asset_class: Optional[str] = None,
    exchange: Optional[str] = None,
    q: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Instrument)
    if asset_class:
        stmt = stmt.where(Instrument.asset_class == asset_class)
    if exchange:
        stmt = stmt.where(Instrument.exchange == exchange)
    res = await db.execute(stmt.order_by(Instrument.symbol))
    items = res.scalars().all()
    if q:
        ql = q.lower()
        items = [i for i in items if ql in i.symbol.lower() or ql in i.name.lower()]
    return {
        "instruments": [
            {
                "symbol": i.symbol,
                "yahoo_symbol": i.yahoo_symbol,
                "name": i.name,
                "exchange": i.exchange,
                "asset_class": i.asset_class,
                "currency": i.currency,
                "lot_size": i.lot_size,
                "contract_multiplier": i.contract_multiplier,
                "tick_size": i.tick_size,
                "tick_value": i.tick_value,
                "trading_hours": i.trading_hours,
                "settlement_method": i.settlement_method,
                "margin_estimate_pct": i.margin_estimate_pct,
                "margin_source": i.margin_source,
                "unit_label": i.unit_label,
                "data_source": i.data_source,
            }
            for i in items
        ]
    }


@router.get("/overview")
async def market_overview(db: AsyncSession = Depends(get_db)):
    key_symbols = ["NIFTY50", "BANKNIFTY", "WTI", "BRENT", "MCX_CRUDEOIL", "NATGAS", "GOLD", "SILVER", "USDINR", "SP500", "RELIANCE.NS", "AAPL"]
    res = await db.execute(select(Instrument).where(Instrument.symbol.in_(key_symbols)))
    inst_map = {i.symbol: i for i in res.scalars().all()}

    cards = []
    for sym in key_symbols:
        inst = inst_map.get(sym)
        if not inst:
            continue
        is_mcx = sym.startswith("MCX_CRUDE")
        data = fetch_ohlcv(inst.symbol, inst.yahoo_symbol, period="1mo", interval="1d", is_mcx_crude=is_mcx)
        cards.append({
            "symbol": inst.symbol,
            "name": inst.name,
            "exchange": inst.exchange,
            "asset_class": inst.asset_class,
            "currency": inst.currency,
            "price": data.get("last_price"),
            "change": data.get("change"),
            "pct_change": data.get("pct_change"),
            "source": data.get("source"),
            "freshness": data.get("freshness"),
            "timestamp": data.get("last_timestamp"),
        })

    available_cards = [c for c in cards if c["pct_change"] is not None]
    gainers = sorted(available_cards, key=lambda x: x["pct_change"], reverse=True)[:4]
    losers = sorted(available_cards, key=lambda x: x["pct_change"])[:4]
    return {"cards": cards, "gainers": gainers, "losers": losers}


@router.get("/instruments/{symbol}/analysis")
async def instrument_analysis(
    symbol: str,
    period: str = "6mo",
    interval: str = "1d",
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(Instrument).where(Instrument.symbol == symbol))
    inst = res.scalar_one_or_none()
    yahoo_sym = inst.yahoo_symbol if inst else symbol
    is_mcx = symbol.startswith("MCX_CRUDE")

    mkt = fetch_ohlcv(symbol, yahoo_sym, period=period, interval=interval, is_mcx_crude=is_mcx)
    tech = compute_indicators(mkt.get("candles", []))

    return {
        "instrument": {
            "symbol": symbol,
            "name": inst.name if inst else symbol,
            "exchange": inst.exchange if inst else "CUSTOM",
            "asset_class": inst.asset_class if inst else "equity",
            "currency": inst.currency if inst else "USD",
            "lot_size": inst.lot_size if inst else 1.0,
            "contract_multiplier": inst.contract_multiplier if inst else 1.0,
            "margin_estimate_pct": inst.margin_estimate_pct if inst else 100.0,
            "unit_label": inst.unit_label if inst else "unit",
        },
        "market_data": mkt,
        "technicals": tech,
    }


@router.get("/screener")
async def market_screener(
    asset_class: Optional[str] = None,
    rsi_below: Optional[float] = None,
    rsi_above: Optional[float] = None,
    regime: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Instrument)
    if asset_class:
        stmt = stmt.where(Instrument.asset_class == asset_class)
    res = await db.execute(stmt.limit(18))
    instruments = res.scalars().all()

    rows = []
    for inst in instruments:
        mkt = fetch_ohlcv(inst.symbol, inst.yahoo_symbol, period="3mo", interval="1d", is_mcx_crude=inst.symbol.startswith("MCX_CRUDE"))
        if not mkt.get("candles"):
            continue
        tech = compute_indicators(mkt["candles"])
        if not tech.get("available"):
            continue
        lat = tech["latest"]
        if rsi_below is not None and lat["rsi14"] > rsi_below:
            continue
        if rsi_above is not None and lat["rsi14"] < rsi_above:
            continue
        if regime and tech["regime"].lower() != regime.lower():
            continue
        rows.append({
            "symbol": inst.symbol,
            "name": inst.name,
            "exchange": inst.exchange,
            "asset_class": inst.asset_class,
            "currency": inst.currency,
            "price": mkt["last_price"],
            "pct_change": mkt["pct_change"],
            "rsi14": lat["rsi14"],
            "adx14": lat["adx14"],
            "hv20_pct": lat["hv20_pct"],
            "regime": tech["regime"],
            "freshness": mkt["freshness"],
        })

    return {
        "count": len(rows),
        "filters_applied": {"asset_class": asset_class, "rsi_below": rsi_below, "rsi_above": rsi_above, "regime": regime},
        "disclaimer": "Research screener only — not a proven profitable trading signal.",
        "results": rows,
    }


@router.post("/csv-import")
async def csv_import(
    symbol: str = Form(...),
    interval: str = Form("1d"),
    file: UploadFile = File(...),
):
    try:
        content = await file.read()
        result = import_csv_ohlcv(symbol.strip().upper(), interval, content)
        return result
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/watchlists")
async def get_watchlists(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Watchlist).where(Watchlist.user_id == user.id))
    wls = res.scalars().all()
    out = []
    for w in wls:
        items_res = await db.execute(select(WatchlistItem).where(WatchlistItem.watchlist_id == w.id))
        out.append({"id": w.id, "name": w.name, "symbols": [it.symbol for it in items_res.scalars().all()]})
    return {"watchlists": out}


class AlertCreate(BaseModel):
    symbol: str
    alert_type: str
    threshold: float
    message: str = ""


@router.get("/alerts")
async def get_alerts(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rules_res = await db.execute(select(AlertRule).where(AlertRule.user_id == user.id))
    notifs_res = await db.execute(select(AlertNotification).where(AlertNotification.user_id == user.id).order_by(AlertNotification.id.desc()).limit(30))
    return {
        "rules": [
            {"id": r.id, "symbol": r.symbol, "alert_type": r.alert_type, "threshold": r.threshold, "is_enabled": r.is_enabled}
            for r in rules_res.scalars().all()
        ],
        "notifications": [
            {"id": n.id, "category": n.category, "severity": n.severity, "title": n.title, "message": n.message, "is_read": n.is_read, "created_at": n.created_at.isoformat()}
            for n in notifs_res.scalars().all()
        ],
    }


@router.post("/alerts")
async def create_alert(req: AlertCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rule = AlertRule(user_id=user.id, symbol=req.symbol, alert_type=req.alert_type, threshold=req.threshold, message=req.message)
    db.add(rule)
    await db.commit()
    return {"id": rule.id, "status": "created"}
