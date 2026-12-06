"""God's Eye Global Situational Awareness & OSINT Layer.
Inspired by gods-eye-view: aggregates geospatial chokepoints, Open-Meteo weather anomalies,
GDACS disaster alerts, and GDELT geopolitical/shipping disruption events.
Supplementary OSINT context — not a financial price feed.
"""
from datetime import datetime, timezone
from typing import Any, Dict, List
import feedparser
import httpx

from app.core.config import settings
from app.services.intelligence_service import classify_sentiment
from app.services.provider_registry import Freshness, provider_registry

STRATEGIC_NODES = [
    {
        "id": "hormuz",
        "name": "Strait of Hormuz",
        "region": "Middle East",
        "lat": 26.56,
        "lon": 56.25,
        "category": "Maritime Chokepoint",
        "affected_symbols": ["WTI", "BRENT", "MCX_CRUDEOIL", "MCX_CRUDEOILM", "ONGC.NS", "XOM"],
        "keywords": ["hormuz", "iran", "tanker", "persian gulf", "opec"],
    },
    {
        "id": "red_sea",
        "name": "Red Sea / Bab el-Mandeb",
        "region": "Red Sea",
        "lat": 12.58,
        "lon": 43.33,
        "category": "Shipping Chokepoint",
        "affected_symbols": ["WTI", "BRENT", "MCX_CRUDEOIL", "GOLD"],
        "keywords": ["red sea", "houthi", "suez", "shipping", "vessel"],
    },
    {
        "id": "us_gulf",
        "name": "US Gulf Coast Refining",
        "region": "North America",
        "lat": 29.30,
        "lon": -94.79,
        "category": "Energy Infrastructure",
        "affected_symbols": ["WTI", "NATGAS", "XOM"],
        "keywords": ["gulf coast", "hurricane", "refinery", "texas", "louisiana"],
    },
    {
        "id": "cushing",
        "name": "Cushing, OK (WTI Hub)",
        "region": "North America",
        "lat": 35.98,
        "lon": -96.77,
        "category": "Storage Hub",
        "affected_symbols": ["WTI", "MCX_CRUDEOIL"],
        "keywords": ["cushing", "eia", "crude inventory", "pipeline"],
    },
    {
        "id": "mumbai_offshore",
        "name": "Mumbai / Arabian Sea",
        "region": "India",
        "lat": 19.07,
        "lon": 72.87,
        "category": "Financial & Energy Hub",
        "affected_symbols": ["NIFTY50", "BANKNIFTY", "RELIANCE.NS", "ONGC.NS", "USDINR", "MCX_CRUDEOIL"],
        "keywords": ["india", "rbi", "mumbai", "mcx", "nifty", "rupee"],
    },
    {
        "id": "malacca",
        "name": "Strait of Malacca",
        "region": "Southeast Asia",
        "lat": 2.50,
        "lon": 101.20,
        "category": "Maritime Chokepoint",
        "affected_symbols": ["BRENT", "GOLD", "COPPER", "AAPL"],
        "keywords": ["malacca", "south china sea", "taiwan", "shipping"],
    },
    {
        "id": "iowa_agri",
        "name": "US Corn & Grain Belt",
        "region": "North America",
        "lat": 41.88,
        "lon": -93.10,
        "category": "Agricultural Hub",
        "affected_symbols": ["CORN", "WHEAT"],
        "keywords": ["drought", "corn", "wheat", "usda", "harvest"],
    },
]


def get_gods_eye_snapshot() -> Dict[str, Any]:
    """Build live global situational awareness snapshot across chokepoints, weather, disasters, and GDELT OSINT."""
    # 1. Fetch GDELT geopolitical/disruption headlines
    gdelt_events: List[Dict[str, Any]] = []
    try:
        r = httpx.get(
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params={
                "query": "(hormuz OR \"red sea\" OR opec OR sanctions OR pipeline OR hurricane OR refinery OR \"central bank\")",
                "mode": "ArtList",
                "maxrecords": "20",
                "format": "json",
            },
            timeout=8.0,
        )
        if r.status_code == 200:
            for art in r.json().get("articles", []):
                title = (art.get("title") or "").strip()
                if title:
                    sent = classify_sentiment(title)
                    gdelt_events.append({
                        "title": title,
                        "url": art.get("url", ""),
                        "source": art.get("domain", "GDELT"),
                        "seen_at": art.get("seendate", ""),
                        "sentiment": sent["sentiment"],
                    })
            provider_registry.record_success("gdelt", Freshness.DELAYED)
    except Exception as exc:
        provider_registry.record_failure("gdelt", str(exc))

    # 2. Fetch GDACS disaster alerts
    disasters: List[Dict[str, Any]] = []
    try:
        r = httpx.get("https://www.gdacs.org/xml/rss.xml", timeout=8.0)
        if r.status_code == 200:
            parsed = feedparser.parse(r.text)
            for entry in parsed.entries[:10]:
                disasters.append({
                    "title": entry.get("title", ""),
                    "published": entry.get("published", ""),
                    "link": entry.get("link", ""),
                })
            provider_registry.record_success("gdacs", Freshness.DELAYED)
    except Exception as exc:
        provider_registry.record_failure("gdacs", str(exc))

    # 3. Evaluate each strategic node with Open-Meteo weather + GDELT keyword hits
    nodes_out = []
    symbol_osint_signals: Dict[str, List[Dict[str, Any]]] = {}

    for node in STRATEGIC_NODES:
        weather = None
        extreme_weather = False
        if settings.OPEN_METEO_NONCOMMERCIAL_OK:
            try:
                wr = httpx.get(
                    "https://api.open-meteo.com/v1/forecast",
                    params={
                        "latitude": node["lat"],
                        "longitude": node["lon"],
                        "current": "temperature_2m,precipitation,wind_speed_10m",
                        "timezone": "UTC",
                    },
                    timeout=5.0,
                )
                if wr.status_code == 200:
                    cur = wr.json().get("current", {})
                    wind = float(cur.get("wind_speed_10m") or 0)
                    precip = float(cur.get("precipitation") or 0)
                    temp = float(cur.get("temperature_2m") or 0)
                    extreme_weather = wind >= 45.0 or precip >= 15.0 or temp <= -10.0 or temp >= 44.0
                    weather = {"temp_c": temp, "wind_kmh": wind, "precip_mm": precip, "extreme": extreme_weather}
                    provider_registry.record_success("open_meteo", Freshness.DELAYED)
            except Exception:
                pass

        matched_events = [
            ev for ev in gdelt_events if any(kw in ev["title"].lower() for kw in node["keywords"])
        ]
        matched_disasters = [
            d for d in disasters if any(kw in d["title"].lower() for kw in node["keywords"] + [node["region"].lower()])
        ]

        risk_score = min(1.0, 0.25 * len(matched_events) + 0.4 * len(matched_disasters) + (0.35 if extreme_weather else 0.0))
        risk_level = "HIGH" if risk_score >= 0.6 else ("ELEVATED" if risk_score >= 0.25 else "NORMAL")

        node_obj = {
            **node,
            "weather": weather,
            "matched_events_count": len(matched_events),
            "matched_events": matched_events[:4],
            "matched_disasters": matched_disasters[:3],
            "risk_score": round(risk_score, 2),
            "risk_level": risk_level,
        }
        nodes_out.append(node_obj)

        if risk_score > 0:
            for sym in node["affected_symbols"]:
                symbol_osint_signals.setdefault(sym, []).append({
                    "node": node["name"],
                    "risk_level": risk_level,
                    "risk_score": round(risk_score, 2),
                    "reason": (
                        f"{len(matched_events)} geopolitical/OSINT hits, "
                        f"{len(matched_disasters)} disaster alerts"
                        + (", extreme weather" if extreme_weather else "")
                    ),
                })

    return {
        "label": "GOD'S EYE OSINT — SUPPLEMENTARY GLOBAL SITUATIONAL AWARENESS (NOT A PRICE FEED)",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "nodes": nodes_out,
        "gdelt_events": gdelt_events[:12],
        "disasters": disasters[:8],
        "symbol_osint_signals": symbol_osint_signals,
    }
