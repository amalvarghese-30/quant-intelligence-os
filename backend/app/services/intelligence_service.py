"""Global Macro, News/Sentiment, and Climate/Weather Intelligence Services."""
from datetime import datetime, timezone
from typing import Any, Dict, List
import io
import feedparser
import httpx
import pandas as pd

from app.core.config import settings
from app.services.provider_registry import Freshness, provider_registry

POSITIVE_WORDS = {"surge", "rally", "gain", "growth", "beat", "bullish", "cut", "draw", "expansion", "strong", "record", "upgrade", "profit"}
NEGATIVE_WORDS = {"drop", "fall", "plunge", "recession", "bearish", "build", "sanction", "disruption", "crisis", "war", "downgrade", "loss", "inflation", "default", "miss"}


def classify_sentiment(text: str) -> Dict[str, Any]:
    words = {w.strip(".,!?:;\"'()").lower() for w in text.split()}
    pos = sorted(words & POSITIVE_WORDS)
    neg = sorted(words & NEGATIVE_WORDS)
    score = len(pos) - len(neg)
    if score > 0:
        label = "Positive"
    elif score < 0:
        label = "Negative"
    elif pos and neg:
        label = "Uncertain"
    else:
        label = "Neutral"
    confidence = min(0.95, 0.5 + 0.12 * abs(score))
    return {
        "sentiment": label,
        "confidence": round(confidence, 2),
        "supporting_keywords": {"positive": pos, "negative": neg},
        "method": "Local financial lexicon (FinBERT/Ollama upgradeable)",
    }


def extract_affected_instruments(text: str) -> List[str]:
    t = text.lower()
    affected = []
    rules = [
        (["crude", "oil", "opec", "brent", "wti", "hormuz", "refinery", "petroleum"], ["WTI", "BRENT", "MCX_CRUDEOIL", "ONGC.NS", "XOM"]),
        (["natural gas", "lng", "henry hub"], ["NATGAS"]),
        (["gold", "bullion"], ["GOLD"]),
        (["silver"], ["SILVER"]),
        (["copper"], ["COPPER"]),
        (["nifty", "sensex", "rbi", "india", "rupee", "inr"], ["NIFTY50", "BANKNIFTY", "USDINR"]),
        (["fed", "fomc", "treasury", "cpi", "s&p", "nasdaq"], ["SP500", "DXY"]),
        (["wheat", "corn", "soybean", "drought", "monsoon"], ["WHEAT", "CORN"]),
    ]
    for keywords, syms in rules:
        if any(k in t for k in keywords):
            for s in syms:
                if s not in affected:
                    affected.append(s)
    return affected


def fetch_news(query: str = "crude oil OR stock market OR federal reserve OR RBI", limit: int = 20) -> Dict[str, Any]:
    articles: List[Dict[str, Any]] = []
    seen_titles = set()

    # 1. GDELT DOC 2.0 API (Free, open)
    try:
        resp = httpx.get(
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params={"query": query, "mode": "ArtList", "maxrecords": str(min(limit, 25)), "format": "json"},
            timeout=10.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            for art in data.get("articles", []):
                title = (art.get("title") or "").strip()
                norm_title = title.lower()
                if not title or norm_title in seen_titles:
                    continue
                seen_titles.add(norm_title)
                sent = classify_sentiment(title)
                articles.append({
                    "title": title,
                    "url": art.get("url", ""),
                    "source": art.get("domain", "GDELT"),
                    "published_at": art.get("seendate", ""),
                    "country": art.get("sourcecountry", ""),
                    "sentiment": sent["sentiment"],
                    "confidence": sent["confidence"],
                    "affected_instruments": extract_affected_instruments(title),
                    "provider": "GDELT DOC 2.0",
                })
            provider_registry.record_success("gdelt", Freshness.DELAYED)
    except Exception as exc:
        provider_registry.record_failure("gdelt", str(exc))

    # 2. Public RSS Feeds (Federal Reserve & RBI)
    rss_feeds = [
        ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"),
        ("RBI Press Releases", "https://www.rbi.org.in/pressreleases_rss.xml"),
    ]
    for feed_name, feed_url in rss_feeds:
        try:
            r = httpx.get(feed_url, timeout=6.0, headers={"User-Agent": "QuantIntelligenceOS/1.0"})
            if r.status_code == 200:
                parsed = feedparser.parse(r.text)
                for entry in parsed.entries[:5]:
                    title = (entry.get("title") or "").strip()
                    if not title or title.lower() in seen_titles:
                        continue
                    seen_titles.add(title.lower())
                    sent = classify_sentiment(title)
                    articles.append({
                        "title": title,
                        "url": entry.get("link", ""),
                        "source": feed_name,
                        "published_at": entry.get("published", ""),
                        "country": "US" if "Federal" in feed_name else "India",
                        "sentiment": sent["sentiment"],
                        "confidence": sent["confidence"],
                        "affected_instruments": extract_affected_instruments(title),
                        "provider": "Public RSS",
                    })
                provider_registry.record_success("public_rss", Freshness.DELAYED)
        except Exception as exc:
            provider_registry.record_failure("public_rss", str(exc))

    return {
        "count": len(articles),
        "articles": articles[:limit],
        "note": "Correlation in news-to-market mapping does not imply causation.",
    }


def fetch_macro_indicators() -> Dict[str, Any]:
    """Fetch free macro indicators from FRED public CSV / API and World Bank Open Data."""
    series_list = [
        {"id": "CPIAUCSL", "name": "US CPI (All Urban Consumers)", "unit": "Index 1982-84=100", "category": "Inflation"},
        {"id": "DFF", "name": "US Effective Federal Funds Rate", "unit": "%", "category": "Central Bank"},
        {"id": "DGS10", "name": "US 10-Year Treasury Yield", "unit": "%", "category": "Rates"},
        {"id": "UNRATE", "name": "US Unemployment Rate", "unit": "%", "category": "Employment"},
        {"id": "DCOILWTICO", "name": "WTI Spot Crude (FRED)", "unit": "USD/bbl", "category": "Energy"},
    ]
    results = []
    for s in series_list:
        try:
            # FRED public graph CSV endpoint requires no API key!
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s['id']}"
            resp = httpx.get(url, timeout=8.0)
            if resp.status_code == 200 and "," in resp.text:
                df = pd.read_csv(io.StringIO(resp.text))
                df.columns = ["date", "value"]
                df["value"] = pd.to_numeric(df["value"], errors="coerce")
                df = df.dropna().tail(24)
                if not df.empty:
                    latest = float(df["value"].iloc[-1])
                    prev = float(df["value"].iloc[-2]) if len(df) > 1 else latest
                    results.append({
                        **s,
                        "latest_value": round(latest, 4),
                        "previous_value": round(prev, 4),
                        "change": round(latest - prev, 4),
                        "latest_date": str(df["date"].iloc[-1]),
                        "source": "FRED (St. Louis Fed)",
                        "history": [{"date": str(r["date"]), "value": round(float(r["value"]), 4)} for _, r in df.iterrows()],
                    })
                    provider_registry.record_success("fred", Freshness.EOD)
        except Exception as exc:
            provider_registry.record_failure("fred", str(exc))

    # World Bank India GDP / Inflation (Free API v2)
    wb_indicators = [
        ("IND", "FP.CPI.TOTL.ZG", "India CPI Inflation (Annual %)", "%", "Inflation"),
        ("IND", "NY.GDP.MKTP.KD.ZG", "India GDP Growth (Annual %)", "%", "GDP"),
    ]
    for country, ind_code, name, unit, cat in wb_indicators:
        try:
            r = httpx.get(
                f"https://api.worldbank.org/v2/country/{country}/indicator/{ind_code}?format=json&per_page=10",
                timeout=8.0,
            )
            if r.status_code == 200:
                payload = r.json()
                if isinstance(payload, list) and len(payload) > 1:
                    vals = [x for x in payload[1] if x.get("value") is not None]
                    if vals:
                        vals_sorted = sorted(vals, key=lambda x: x["date"])
                        latest = float(vals_sorted[-1]["value"])
                        prev = float(vals_sorted[-2]["value"]) if len(vals_sorted) > 1 else latest
                        results.append({
                            "id": f"WB_{country}_{ind_code}",
                            "name": name,
                            "unit": unit,
                            "category": cat,
                            "latest_value": round(latest, 2),
                            "previous_value": round(prev, 2),
                            "change": round(latest - prev, 2),
                            "latest_date": vals_sorted[-1]["date"],
                            "source": "World Bank Open Data",
                            "history": [{"date": x["date"], "value": round(float(x["value"]), 2)} for x in vals_sorted],
                        })
                        provider_registry.record_success("worldbank", Freshness.EOD)
        except Exception as exc:
            provider_registry.record_failure("worldbank", str(exc))

    return {"count": len(results), "indicators": results}


def fetch_climate_commodity_weather() -> Dict[str, Any]:
    """Fetch weather/climate data for key commodity hubs (Open-Meteo non-commercial + GDACS disasters)."""
    hubs = [
        {"name": "Cushing, OK (WTI Hub)", "lat": 35.98, "lon": -96.77, "commodity": "WTI Crude Oil"},
        {"name": "US Gulf Coast (Refining/Offshore)", "lat": 29.30, "lon": -94.79, "commodity": "Crude Oil & NatGas"},
        {"name": "Henry Hub, LA (NatGas)", "lat": 29.96, "lon": -92.04, "commodity": "Natural Gas"},
        {"name": "Iowa Corn Belt (US Agri)", "lat": 41.88, "lon": -93.10, "commodity": "Corn / Soybean"},
        {"name": "Central India (Kharif/Rabi)", "lat": 22.72, "lon": 75.86, "commodity": "Indian Agri / Monsoon"},
    ]
    weather_rows = []
    if settings.OPEN_METEO_NONCOMMERCIAL_OK:
        for h in hubs:
            try:
                r = httpx.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": h["lat"],
                        "longitude": h["lon"],
                        "current": "temperature_2m,precipitation,wind_speed_10m",
                        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
                        "forecast_days": 5,
                        "timezone": "UTC",
                    },
                    timeout=8.0,
                )
                if r.status_code == 200:
                    d = r.json()
                    cur = d.get("current", {})
                    weather_rows.append({
                        **h,
                        "temperature_c": cur.get("temperature_2m"),
                        "precipitation_mm": cur.get("precipitation"),
                        "wind_speed_kmh": cur.get("wind_speed_10m"),
                        "daily_forecast": d.get("daily", {}),
                        "source": "Open-Meteo (Non-Commercial License)",
                    })
                    provider_registry.record_success("open_meteo", Freshness.DELAYED)
            except Exception as exc:
                provider_registry.record_failure("open_meteo", str(exc))

    disasters = []
    try:
        r = httpx.get("https://www.gdacs.org/xml/rss.xml", timeout=8.0)
        if r.status_code == 200:
            parsed = feedparser.parse(r.text)
            for entry in parsed.entries[:8]:
                disasters.append({
                    "title": entry.get("title", ""),
                    "published": entry.get("published", ""),
                    "link": entry.get("link", ""),
                    "source": "GDACS",
                })
            provider_registry.record_success("gdacs", Freshness.DELAYED)
    except Exception as exc:
        provider_registry.record_failure("gdacs", str(exc))

    return {
        "open_meteo_enabled": settings.OPEN_METEO_NONCOMMERCIAL_OK,
        "license_note": "Open-Meteo free tier is restricted to non-commercial use.",
        "hubs": weather_rows,
        "disaster_alerts": disasters,
    }
