"""Autonomous AI Autopilot Engine.
Combines:
1. Candlestick Pattern Recognition (Engulfing, Hammer, Shooting Star, Doji, Breakouts, MA Cross)
2. Quantitative Technicals & Regime Scoring (RSI, MACD, SMA, ADX, Volume Anomaly)
3. News Sentiment (GDELT / Public RSS)
4. God's Eye Global OSINT (Chokepoints, Disasters, Extreme Weather)
5. Optional Local Ollama AI Decision Validation
6. Automated Paper Execution & Open-Position SL/TP Exit Management (strictly virtual money)
"""
import asyncio
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.autopilot import AutopilotConfig, AutopilotDecision
from app.models.instrument import Instrument
from app.models.paper_trading import PaperPosition, VirtualAccount
from app.services.ai_research_service import check_ollama_status
from app.services.forecasting.chronos_service import chronos_service
from app.services.forecasting.feature_builder import build_forecast_features
from app.services.gods_eye_service import get_gods_eye_snapshot
from app.services.intelligence_service import fetch_news
from app.services.market_data import fetch_ohlcv
from app.services.paper_trading_engine import assert_paper_mode, execute_paper_order
from app.services.technicals import compute_indicators


def detect_candlestick_patterns(candles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Detect classical candlestick and price-action patterns from OHLCV bars."""
    if not candles or len(candles) < 22:
        return []

    patterns: List[Dict[str, Any]] = []
    prev = candles[-2]
    curr = candles[-1]

    po, ph, pl, pc = float(prev["open"]), float(prev["high"]), float(prev["low"]), float(prev["close"])
    co, ch, cl, cc = float(curr["open"]), float(curr["high"]), float(curr["low"]), float(curr["close"])

    body = abs(cc - co)
    rng = max(ch - cl, 1e-6)
    upper_wick = ch - max(co, cc)
    lower_wick = min(co, cc) - cl

    # Doji
    if body / rng < 0.12:
        patterns.append({"pattern": "Doji (Indecision)", "bias": "neutral", "weight": 0.0})

    # Bullish / Bearish Engulfing
    if pc < po and cc > co and co <= pc and cc >= po:
        patterns.append({"pattern": "Bullish Engulfing", "bias": "bullish", "weight": 0.25})
    elif pc > po and cc < co and co >= pc and cc <= po:
        patterns.append({"pattern": "Bearish Engulfing", "bias": "bearish", "weight": -0.25})

    # Hammer / Shooting Star
    if lower_wick >= 2.0 * max(body, 1e-6) and upper_wick <= 0.3 * rng:
        patterns.append({"pattern": "Hammer (Bullish Reversal)", "bias": "bullish", "weight": 0.20})
    elif upper_wick >= 2.0 * max(body, 1e-6) and lower_wick <= 0.3 * rng:
        patterns.append({"pattern": "Shooting Star (Bearish Reversal)", "bias": "bearish", "weight": -0.20})

    # 20-bar Breakout / Breakdown
    prior_20 = candles[-21:-1]
    max_20 = max(float(b["high"]) for b in prior_20)
    min_20 = min(float(b["low"]) for b in prior_20)
    if cc > max_20:
        patterns.append({"pattern": "20-Bar Resistance Breakout", "bias": "bullish", "weight": 0.30})
    elif cc < min_20:
        patterns.append({"pattern": "20-Bar Support Breakdown", "bias": "bearish", "weight": -0.30})

    return patterns


def evaluate_symbol_signals(
    symbol: str,
    yahoo_symbol: str,
    is_mcx_crude: bool,
    osint_signals: Dict[str, List[Dict[str, Any]]],
    use_patterns: bool = True,
    use_gods_eye: bool = True,
    use_ollama: bool = True,
    use_chronos: bool = True,
) -> Dict[str, Any]:
    """Compute multi-factor trading decision for a single instrument."""
    mkt = fetch_ohlcv(symbol, yahoo_symbol, period="3mo", interval="1d", is_mcx_crude=is_mcx_crude)
    candles = mkt.get("candles", [])
    tech = compute_indicators(candles)

    if not mkt.get("last_price") or not tech.get("available"):
        return {
            "symbol": symbol,
            "action": "HOLD",
            "confidence": 0.0,
            "composite_score": 0.0,
            "price": mkt.get("last_price"),
            "stop_loss": None,
            "take_profit": None,
            "patterns": [],
            "signals": {"error": "Insufficient market data"},
            "gods_eye_alerts": [],
            "reasoning": f"Skipped {symbol}: market data or technicals unavailable ({mkt.get('freshness')}).",
            "freshness": mkt.get("freshness", "unavailable"),
            "source": mkt.get("source", "none"),
        }

    price = float(mkt["last_price"])
    lat = tech["latest"]
    rsi = float(lat["rsi14"])
    macd = float(lat["macd"])
    macd_sig = float(lat["macd_signal"])
    sma20 = lat.get("sma20")
    sma50 = lat.get("sma50")
    atr = float(lat.get("atr14") or (price * 0.015))
    adx = float(lat.get("adx14") or 15.0)
    vol_z = float(lat.get("volume_zscore") or 0.0)

    # 1. Quantitative Technical Score [-0.55, +0.55]
    tech_score = 0.0
    if sma20 is not None:
        tech_score += 0.15 if price > sma20 else -0.15
    if sma20 is not None and sma50 is not None:
        tech_score += 0.15 if sma20 > sma50 else -0.15
    tech_score += 0.15 if macd > macd_sig else -0.15
    if rsi <= 32:
        tech_score += 0.15  # Oversold bounce bias
    elif rsi >= 72:
        tech_score -= 0.15  # Overbought pullback bias
    if adx >= 25 and vol_z > 1.2:
        tech_score *= 1.15

    # 2. Candlestick Pattern Score
    patterns = detect_candlestick_patterns(candles) if use_patterns else []
    pattern_score = sum(p["weight"] for p in patterns)

    # 3. News Sentiment Score
    news_res = fetch_news(query=symbol.replace(".NS", "").replace("_", " "), limit=4)
    articles = news_res.get("articles", [])
    news_score = 0.0
    for a in articles:
        if a["sentiment"] == "Positive":
            news_score += 0.06
        elif a["sentiment"] == "Negative":
            news_score -= 0.06
    news_score = max(-0.20, min(0.20, news_score))

    # 4. God's Eye OSINT Score
    geo_alerts = osint_signals.get(symbol, []) if use_gods_eye else []
    osint_score = 0.0
    if geo_alerts:
        max_risk = max(a["risk_score"] for a in geo_alerts)
        if symbol in ("WTI", "BRENT", "MCX_CRUDEOIL", "MCX_CRUDEOILM", "GOLD", "NATGAS"):
            osint_score = round(0.20 * max_risk, 3)  # Supply disruption / safe-haven bid
        else:
            osint_score = round(-0.15 * max_risk, 3)  # Risk-off headwind for equities

    # 5. Amazon Chronos Probabilistic Features (feature only, not standalone BUY/SELL)
    chronos_score = 0.0
    chronos_feats: Dict[str, Any] = {}
    if use_chronos and len(candles) >= 20:
        try:
            closes_hist = [float(c["close"]) for c in candles]
            fc = chronos_service.forecast_quantiles(closes_hist, horizon=6, bar_interval="1d")
            chronos_feats = build_forecast_features(fc)
            exp_ret = float(chronos_feats.get("expected_return_pct", 0.0))
            unc_w = float(chronos_feats.get("uncertainty_width_pct", 10.0))
            # Scale contribution by expected return, dampened when uncertainty band is very wide
            damp = max(0.3, min(1.0, 15.0 / max(unc_w, 1.0)))
            chronos_score = max(-0.25, min(0.25, (exp_ret / 5.0) * 0.25 * damp))
            chronos_feats["backend"] = fc.get("backend")
        except Exception:
            chronos_feats = {}

    composite = max(-1.0, min(1.0, tech_score + pattern_score + news_score + osint_score + chronos_score))
    confidence = round(min(0.95, abs(composite) + (0.10 if adx >= 22 else 0.0)), 3)

    if composite >= 0.25:
        action = "BUY"
        stop_loss = round(price - 1.5 * atr, 2)
        take_profit = round(price + 3.0 * atr, 2)
    elif composite <= -0.25:
        action = "SELL"
        stop_loss = round(price + 1.5 * atr, 2)
        take_profit = round(price - 3.0 * atr, 2)
    else:
        action = "HOLD"
        stop_loss = None
        take_profit = None

    reasoning_parts = [
        f"Regime={tech['regime']} (ADX={adx:.1f}, RSI={rsi:.1f}, MACD={'Bull' if macd > macd_sig else 'Bear'}).",
        f"Scores -> Tech:{tech_score:+.2f}, Patterns:{pattern_score:+.2f}, News:{news_score:+.2f}, God'sEye:{osint_score:+.2f}, Chronos:{chronos_score:+.2f}.",
    ]
    if chronos_feats:
        reasoning_parts.append(
            f"Chronos ({chronos_feats.get('backend')}): q10={chronos_feats.get('q10_terminal')}, q50={chronos_feats.get('q50_terminal')}, q90={chronos_feats.get('q90_terminal')} (exp={chronos_feats.get('expected_return_pct')}%)."
        )
    if patterns:
        reasoning_parts.append("Patterns: " + ", ".join(p["pattern"] for p in patterns) + ".")
    if geo_alerts:
        reasoning_parts.append("God's Eye OSINT: " + "; ".join(f"{g['node']} ({g['risk_level']})" for g in geo_alerts) + ".")

    # 5. Optional Local Ollama Confirmation (non-blocking)
    ollama_note = ""
    if use_ollama and action in ("BUY", "SELL"):
        ol = check_ollama_status()
        if ol["online"]:
            try:
                prompt = (
                    f"In 2 short sentences, review this automated paper-trade signal for {symbol} ({action} @ {price}, "
                    f"confidence {confidence}, SL {stop_loss}, TP {take_profit}). Evidence: {' '.join(reasoning_parts)}"
                )
                resp = httpx.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
                    timeout=12.0,
                )
                if resp.status_code == 200:
                    ollama_note = " | Ollama AI: " + resp.json().get("response", "").strip()[:240]
            except Exception:
                pass

    return {
        "symbol": symbol,
        "action": action,
        "confidence": confidence,
        "composite_score": round(composite, 3),
        "price": price,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "patterns": patterns,
        "signals": {
            "tech_score": round(tech_score, 3),
            "pattern_score": round(pattern_score, 3),
            "news_score": round(news_score, 3),
            "osint_score": round(osint_score, 3),
            "chronos_score": round(chronos_score, 3),
            "chronos": chronos_feats,
            "regime": tech["regime"],
            "rsi14": rsi,
            "adx14": adx,
            "atr14": round(atr, 4),
        },
        "gods_eye_alerts": geo_alerts,
        "reasoning": " ".join(reasoning_parts) + ollama_note,
        "freshness": mkt.get("freshness", "delayed"),
        "source": mkt.get("source", "yfinance"),
    }


async def run_autopilot_cycle(db: AsyncSession, account: VirtualAccount, config: AutopilotConfig) -> List[Dict[str, Any]]:
    """Run one full autonomous scan, exit-management, and paper-trade execution cycle."""
    assert_paper_mode()
    osint_snapshot = get_gods_eye_snapshot() if config.use_gods_eye else {"symbol_osint_signals": {}}
    osint_signals = osint_snapshot.get("symbol_osint_signals", {})

    symbols = [s.strip().upper() for s in config.watchlist_csv.split(",") if s.strip()]
    inst_res = await db.execute(select(Instrument).where(Instrument.symbol.in_(symbols)))
    inst_map = {i.symbol: i for i in inst_res.scalars().all()}

    # 1. Auto-manage exits for existing open positions
    if config.auto_manage_exits:
        pos_res = await db.execute(
            select(PaperPosition).where(PaperPosition.account_id == account.id, PaperPosition.is_open == True)  # noqa: E712
        )
        for pos in pos_res.scalars().all():
            inst = inst_map.get(pos.symbol)
            yahoo_sym = inst.yahoo_symbol if inst else pos.symbol
            mkt = fetch_ohlcv(pos.symbol, yahoo_sym, period="1mo", interval="1d", is_mcx_crude=pos.symbol.startswith("MCX_CRUDE"))
            px = mkt.get("last_price")
            if not px:
                continue
            px = float(px)
            # Trailing/fixed 3% SL or 6% TP check if no explicit SL stored
            pnl_pct = ((px - pos.avg_entry_price) / pos.avg_entry_price) * 100.0 * (1 if pos.side == "LONG" else -1)
            if pnl_pct <= -3.0 or pnl_pct >= 6.0:
                close_side = "SELL" if pos.side == "LONG" else "BUY"
                order = await execute_paper_order(
                    db=db,
                    account=account,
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
                    strategy_name="AI Autopilot Exit",
                    thesis=f"Auto-exit triggered at {pnl_pct:+.2f}% P&L",
                    data_source=mkt.get("source", "yfinance"),
                    freshness=mkt.get("freshness", "delayed"),
                )
                db.add(AutopilotDecision(
                    account_id=account.id,
                    symbol=pos.symbol,
                    action="CLOSE",
                    confidence=0.90,
                    composite_score=0.0,
                    price=px,
                    quantity=pos.quantity,
                    reasoning=f"Auto-managed exit ({pos.side}) at {pnl_pct:+.2f}% P&L.",
                    executed=(order.status == "FILLED"),
                    order_id=order.id,
                    status="EXECUTED" if order.status == "FILLED" else "RISK_BLOCKED",
                ))

    # 2. Evaluate watchlist and execute qualifying entries
    results: List[Dict[str, Any]] = []
    for sym in symbols:
        inst = inst_map.get(sym)
        yahoo_sym = inst.yahoo_symbol if inst else sym
        is_mcx = sym.startswith("MCX_CRUDE")
        ev = evaluate_symbol_signals(
            symbol=sym,
            yahoo_symbol=yahoo_sym,
            is_mcx_crude=is_mcx,
            osint_signals=osint_signals,
            use_patterns=config.use_patterns,
            use_gods_eye=config.use_gods_eye,
            use_ollama=config.use_ollama,
            use_chronos=getattr(config, "use_chronos", True),
        )

        # Skip if already holding an open position in same symbol
        existing_res = await db.execute(
            select(PaperPosition).where(
                PaperPosition.account_id == account.id,
                PaperPosition.symbol == sym,
                PaperPosition.is_open == True,  # noqa: E712
            )
        )
        has_open = existing_res.scalar_one_or_none() is not None

        executed = False
        order_id: Optional[int] = None
        status_label = "HOLD"
        qty = 0.0

        if ev["action"] in ("BUY", "SELL") and not has_open:
            if ev["confidence"] < config.min_confidence:
                status_label = "LOW_CONFIDENCE"
            else:
                px = float(ev["price"])
                sl = float(ev["stop_loss"] or px * 0.98)
                risk_per_unit = max(abs(px - sl), px * 0.01)
                total_equity = account.available_balance + account.used_margin
                risk_budget = total_equity * (config.risk_per_trade_pct / 100.0)
                mult = (inst.lot_size * inst.contract_multiplier) if inst else 1.0
                margin_pct = inst.margin_estimate_pct if inst else 100.0

                raw_qty = max(1.0, math_floor_qty(risk_budget / (risk_per_unit * mult)))
                # Cap notional so single trade fits within available balance
                max_afford = max(1.0, math_floor_qty((account.available_balance * 0.25) / (px * mult * (margin_pct / 100.0))))
                qty = min(raw_qty, max_afford)

                order = await execute_paper_order(
                    db=db,
                    account=account,
                    symbol=sym,
                    exchange=inst.exchange if inst else "CUSTOM",
                    asset_class=inst.asset_class if inst else "equity",
                    side=ev["action"],
                    order_type="MARKET",
                    quantity=qty,
                    market_price=px,
                    stop_loss=ev["stop_loss"],
                    take_profit=ev["take_profit"],
                    lot_size=inst.lot_size if inst else 1.0,
                    contract_multiplier=inst.contract_multiplier if inst else 1.0,
                    margin_pct=margin_pct,
                    strategy_name="AI Autopilot",
                    thesis=ev["reasoning"][:500],
                    data_source=ev["source"],
                    freshness=ev["freshness"],
                )
                order_id = order.id
                if order.status == "FILLED":
                    executed = True
                    status_label = "EXECUTED"
                else:
                    status_label = "RISK_BLOCKED"
                    ev["reasoning"] += f" | Risk Engine: {order.rejection_reason}"

        dec = AutopilotDecision(
            account_id=account.id,
            symbol=sym,
            action=ev["action"],
            confidence=ev["confidence"],
            composite_score=ev["composite_score"],
            price=ev["price"],
            stop_loss=ev["stop_loss"],
            take_profit=ev["take_profit"],
            quantity=qty,
            patterns_json=json.dumps(ev["patterns"]),
            signals_json=json.dumps(ev["signals"]),
            gods_eye_json=json.dumps(ev["gods_eye_alerts"]),
            reasoning=ev["reasoning"],
            executed=executed,
            order_id=order_id,
            status=status_label,
        )
        db.add(dec)
        results.append({**ev, "quantity": qty, "executed": executed, "order_id": order_id, "status": status_label})

    config.last_run_at = datetime.now(timezone.utc)
    await db.commit()
    return results


def math_floor_qty(val: float) -> float:
    return float(max(1, int(val)))


async def autopilot_scheduler_loop() -> None:
    """Background loop that runs enabled AutopilotConfig accounts automatically."""
    while True:
        try:
            async with AsyncSessionLocal() as db:
                res = await db.execute(select(AutopilotConfig).where(AutopilotConfig.enabled == True))  # noqa: E712
                configs = res.scalars().all()
                now = datetime.now(timezone.utc)
                for cfg in configs:
                    due = cfg.last_run_at is None or (now - cfg.last_run_at.replace(tzinfo=timezone.utc)).total_seconds() >= cfg.interval_seconds
                    if due:
                        acc_res = await db.execute(
                            select(VirtualAccount).where(VirtualAccount.id == cfg.account_id, VirtualAccount.is_archived == False)  # noqa: E712
                        )
                        acc = acc_res.scalar_one_or_none()
                        if acc and not acc.is_kill_switch_active:
                            await run_autopilot_cycle(db, acc, cfg)
        except Exception:
            pass
        await asyncio.sleep(30)
