"""AI Quantitative Research Assistant (Local Ollama + Multi-Agent Evidence Pipeline).
- Strictly uses local Ollama (zero paid inference).
- Gracefully degrades to deterministic quantitative evidence summary when Ollama is offline.
- Never invents prices, news, or financial calculations.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List
import httpx

from app.core.config import settings
from app.services.market_data import fetch_ohlcv
from app.services.technicals import compute_indicators
from app.services.intelligence_service import fetch_news
from app.services.provider_registry import Freshness, provider_registry


def check_ollama_status() -> Dict[str, Any]:
    try:
        r = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=3.0)
        if r.status_code == 200:
            models = [m.get("name") for m in r.json().get("models", [])]
            provider_registry.record_success("ollama", Freshness.LIVE)
            return {"online": True, "url": settings.OLLAMA_BASE_URL, "models": models, "configured_model": settings.OLLAMA_MODEL}
    except Exception as exc:
        provider_registry.record_failure("ollama", str(exc))
    return {"online": False, "url": settings.OLLAMA_BASE_URL, "models": [], "configured_model": settings.OLLAMA_MODEL}


def generate_research_report(
    symbol: str,
    yahoo_symbol: str,
    question: str,
    is_mcx_crude: bool = False,
) -> Dict[str, Any]:
    """Build a timestamped multi-agent evidence store and optionally synthesize with local Ollama."""
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Gather factual evidence from Quantitative & Intelligence layers
    mkt = fetch_ohlcv(symbol, yahoo_symbol, period="3mo", interval="1d", is_mcx_crude=is_mcx_crude)
    tech = compute_indicators(mkt.get("candles", []))
    news = fetch_news(query=symbol.replace(".NS", ""), limit=5)

    evidence_store = {
        "timestamp": now_iso,
        "market_data": {
            "symbol": symbol,
            "last_price": mkt.get("last_price"),
            "pct_change": mkt.get("pct_change"),
            "source": mkt.get("source"),
            "freshness": mkt.get("freshness"),
            "last_timestamp": mkt.get("last_timestamp"),
        },
        "technicals": {
            "available": tech.get("available"),
            "regime": tech.get("regime"),
            "latest": tech.get("latest", {}),
            "summary": tech.get("summary"),
        },
        "news_sentiment": {
            "count": news.get("count", 0),
            "headlines": [
                {"title": a["title"], "sentiment": a["sentiment"], "source": a["source"], "url": a["url"]}
                for a in news.get("articles", [])[:5]
            ],
        },
    }

    # 2. Specialist Agent Outputs (Evidence-grounded)
    missing_info: List[str] = []
    if not mkt.get("last_price"):
        missing_info.append("Real-time/historical price data is unavailable.")
    if not news.get("articles"):
        missing_info.append("No recent matching news articles found from GDELT/RSS.")

    risk_veto = False
    risk_note = "Standard research clearance."
    hv = tech.get("latest", {}).get("hv20_pct")
    if hv is not None and hv > 45.0:
        risk_veto = True
        risk_note = f"Risk Manager Caution: High historical volatility ({hv}% annualized). Position sizing must be reduced."
    elif mkt.get("freshness") in ("unavailable", "stale"):
        risk_veto = True
        risk_note = f"Risk Manager Veto: Data freshness is '{mkt.get('freshness')}'. Do not execute trades on stale/missing data."

    specialist_agents = [
        {"agent": "Technical Analysis Analyst", "finding": tech.get("summary", "N/A"), "regime": tech.get("regime")},
        {"agent": "News & Sentiment Analyst", "finding": f"{news.get('count', 0)} relevant articles retrieved; correlation does not imply causation."},
        {"agent": "Risk Manager", "finding": risk_note, "veto_triggered": risk_veto},
    ]

    # 3. Try local Ollama synthesis (falls back cleanly if offline)
    ollama_status = check_ollama_status()
    ai_synthesis = None
    ai_used = False

    if ollama_status["online"]:
        prompt = (
            f"You are a quantitative financial research reviewer. Answer the research question strictly using the provided JSON evidence. "
            f"Do NOT invent any prices, news, or numbers. Distinguish facts from assumptions and highlight uncertainty.\n\n"
            f"Question: {question}\n"
            f"Evidence JSON: {evidence_store}\n"
        )
        try:
            r = httpx.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False},
                timeout=float(settings.OLLAMA_TIMEOUT_SECONDS),
            )
            if r.status_code == 200:
                ai_synthesis = r.json().get("response", "").strip()
                ai_used = True
        except Exception:
            ai_used = False

    if not ai_synthesis:
        ai_synthesis = (
            "Local Ollama AI is currently offline or not configured. Showing deterministic quantitative evidence summary:\n"
            f"- Instrument: {symbol} | Last Price: {mkt.get('last_price')} ({mkt.get('freshness')}, source: {mkt.get('source')})\n"
            f"- Technical Regime: {tech.get('regime')} — {tech.get('summary')}\n"
            f"- Risk Manager Assessment: {risk_note}"
        )

    return {
        "label": "AI-GENERATED RESEARCH ANALYSIS — NOT FACTUAL MARKET DATA OR INVESTMENT ADVICE",
        "research_question": question,
        "symbol": symbol,
        "timestamp": now_iso,
        "ollama_used": ai_used,
        "ollama_model": settings.OLLAMA_MODEL if ai_used else None,
        "supporting_data": evidence_store,
        "specialist_agents": specialist_agents,
        "missing_information": missing_info,
        "risks_and_uncertainty": risk_note,
        "conclusion": ai_synthesis,
    }
