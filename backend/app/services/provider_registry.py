"""Data Provider Registry & Quality Framework.
Enforces zero-cost, documented licensing, access-tier classification, and honest freshness tracking.
"""
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Optional
from app.core.config import settings


class AccessTier(str, Enum):
    PERMANENTLY_OPEN = "1_permanently_open"
    FREE_API_REGISTRATION = "2_free_api_registration"
    FREE_API_KEY = "3_free_api_key"
    DELAYED_PUBLIC = "4_delayed_public"
    DOWNLOADABLE_HISTORICAL = "5_downloadable_historical"
    UNAVAILABLE = "6_unavailable"
    PAID_RESTRICTED_DISABLED = "7_paid_restricted_disabled"


class Freshness(str, Enum):
    LIVE = "live"
    DELAYED = "delayed"
    EOD = "eod"
    HISTORICAL = "historical"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


@dataclass
class ProviderMeta:
    id: str
    name: str
    category: str  # MarketDataProvider, EconomicDataProvider, NewsProvider, CommodityDataProvider, ClimateDataProvider
    data_type: str
    retrieval_method: str
    auth_method: str
    access_tier: AccessTier
    is_free: bool
    rate_limit: str
    license: str
    attribution: str
    enabled: bool = True
    notes: str = ""
    latest_success: Optional[str] = None
    latest_failure: Optional[str] = None
    last_error: Optional[str] = None
    freshness: Freshness = Freshness.UNAVAILABLE

    def to_dict(self) -> dict:
        d = asdict(self)
        d["access_tier"] = self.access_tier.value
        d["freshness"] = self.freshness.value
        return d


class ProviderRegistry:
    def __init__(self) -> None:
        self._providers: Dict[str, ProviderMeta] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = [
            ProviderMeta(
                id="yfinance",
                name="Yahoo Finance (yfinance)",
                category="MarketDataProvider",
                data_type="Equities, Indices, Futures, FX, Crypto, Options Chains (US)",
                retrieval_method="yfinance Python library (public Yahoo endpoints)",
                auth_method="None",
                access_tier=AccessTier.DELAYED_PUBLIC,
                is_free=True,
                rate_limit="~2000 req/hr soft limit",
                license="Apache-2.0 (library); Yahoo data for personal/research use",
                attribution="Yahoo Finance",
                enabled=True,
                notes="15-min delayed or EOD depending on exchange. Not for commercial redistribution.",
            ),
            ProviderMeta(
                id="stooq",
                name="Stooq Market Data",
                category="MarketDataProvider",
                data_type="Global Indices, US/EU Equities, Commodities EOD CSV",
                retrieval_method="HTTP CSV download",
                auth_method="None",
                access_tier=AccessTier.DOWNLOADABLE_HISTORICAL,
                is_free=True,
                rate_limit="Fair use",
                license="Public EOD data for research",
                attribution="Stooq.com",
                enabled=True,
            ),
            ProviderMeta(
                id="csv_import",
                name="Manual CSV / Parquet Import",
                category="MarketDataProvider",
                data_type="OHLCV, Option Chains, Economic Series, Inventories",
                retrieval_method="User CSV upload & column mapping wizard",
                auth_method="Authenticated session",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Unlimited (local)",
                license="User-supplied data",
                attribution="User import",
                enabled=True,
                freshness=Freshness.HISTORICAL,
            ),
            ProviderMeta(
                id="fred",
                name="FRED / ALFRED (St. Louis Fed)",
                category="EconomicDataProvider",
                data_type="US & Global Macro Series, Treasury Yields, CPI, GDP, Oil Benchmarks",
                retrieval_method="REST JSON API / Public CSV fallback",
                auth_method="Free API key (optional for CSV fallback)",
                access_tier=AccessTier.FREE_API_KEY if settings.FRED_API_KEY else AccessTier.DOWNLOADABLE_HISTORICAL,
                is_free=True,
                rate_limit="120 req/min",
                license="Public Domain / Federal Reserve Bank of St. Louis",
                attribution="Federal Reserve Bank of St. Louis (FRED)",
                enabled=True,
                notes="Supports ALFRED vintage dates to reduce look-ahead bias.",
            ),
            ProviderMeta(
                id="worldbank",
                name="World Bank Open Data",
                category="EconomicDataProvider",
                data_type="GDP, Inflation, Trade, Macro Indicators (Global & India)",
                retrieval_method="REST JSON API v2",
                auth_method="None",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Fair use",
                license="CC-BY 4.0",
                attribution="World Bank Open Data",
                enabled=True,
            ),
            ProviderMeta(
                id="rbi_dbie",
                name="RBI Database on Indian Economy",
                category="EconomicDataProvider",
                data_type="India Repo Rate, Forex Reserves, CPI, Money Supply",
                retrieval_method="Public RSS / CSV import",
                auth_method="None",
                access_tier=AccessTier.DOWNLOADABLE_HISTORICAL,
                is_free=True,
                rate_limit="Fair use",
                license="Public Government Data (Reserve Bank of India)",
                attribution="Reserve Bank of India",
                enabled=True,
            ),
            ProviderMeta(
                id="eia",
                name="US Energy Information Administration (EIA)",
                category="CommodityDataProvider",
                data_type="Weekly Crude Inventories, Cushing Stocks, Refinery Utilization, Production",
                retrieval_method="EIA Open Data API v2",
                auth_method="Free API key (no credit card)",
                access_tier=AccessTier.FREE_API_KEY,
                is_free=True,
                rate_limit="Fair use",
                license="US Government Public Domain",
                attribution="U.S. Energy Information Administration (EIA)",
                enabled=bool(settings.EIA_API_KEY),
                notes="Set EIA_API_KEY in .env (free at eia.gov/opendata) for live weekly pulls; CSV import always available.",
            ),
            ProviderMeta(
                id="cftc",
                name="CFTC Commitments of Traders (COT)",
                category="CommodityDataProvider",
                data_type="Weekly Futures & Options Positioning (Managed Money, Commercials)",
                retrieval_method="Public Socrata API / Weekly CSV",
                auth_method="None",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Fair use",
                license="US Government Public Domain",
                attribution="U.S. Commodity Futures Trading Commission",
                enabled=True,
            ),
            ProviderMeta(
                id="gdelt",
                name="GDELT Project DOC 2.0",
                category="NewsProvider",
                data_type="Global News, Geopolitical & Commodity Event Monitoring",
                retrieval_method="REST JSON API",
                auth_method="None",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Fair use",
                license="Open Data (GDELT Project)",
                attribution="The GDELT Project",
                enabled=True,
            ),
            ProviderMeta(
                id="public_rss",
                name="Public Financial & Regulatory RSS Feeds",
                category="NewsProvider",
                data_type="SEC EDGAR, RBI Press Releases, Federal Reserve, Economic News",
                retrieval_method="RSS/Atom XML feeds",
                auth_method="None (User-Agent header for SEC EDGAR)",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="SEC: 10 req/sec max",
                license="Public feeds; links back to original publishers",
                attribution="Original Publisher / SEC / RBI / Fed",
                enabled=True,
            ),
            ProviderMeta(
                id="open_meteo",
                name="Open-Meteo Weather & Climate API",
                category="ClimateDataProvider",
                data_type="Temperature, Precipitation, Wind, Heating/Cooling Degree Days",
                retrieval_method="REST JSON API",
                auth_method="None",
                access_tier=AccessTier.PERMANENTLY_OPEN if settings.OPEN_METEO_NONCOMMERCIAL_OK else AccessTier.PAID_RESTRICTED_DISABLED,
                is_free=True,
                rate_limit="10,000 req/day (non-commercial)",
                license="CC-BY 4.0 (Non-commercial use only on free tier)",
                attribution="Open-Meteo.com",
                enabled=settings.OPEN_METEO_NONCOMMERCIAL_OK,
                notes="Automatically disabled if OPEN_METEO_NONCOMMERCIAL_OK=false.",
            ),
            ProviderMeta(
                id="gdacs",
                name="GDACS Global Disaster Alerts",
                category="ClimateDataProvider",
                data_type="Hurricanes, Cyclones, Floods, Earthquakes impacting energy/agri hubs",
                retrieval_method="Public RSS / GeoJSON",
                auth_method="None",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Fair use",
                license="Public UN/EC Joint Initiative",
                attribution="GDACS (UN OCHA / European Commission)",
                enabled=True,
            ),
            ProviderMeta(
                id="ollama",
                name="Ollama Local AI Inference",
                category="AIProvider",
                data_type="Local LLM Research Synthesis & Sentiment",
                retrieval_method="Local HTTP API (127.0.0.1:11434)",
                auth_method="None (Local)",
                access_tier=AccessTier.PERMANENTLY_OPEN,
                is_free=True,
                rate_limit="Local hardware bound",
                license="MIT (Ollama) + Model License",
                attribution="Local Ollama",
                enabled=True,
                notes="Platform continues functioning normally when Ollama is offline.",
            ),
            ProviderMeta(
                id="paid_polygon_bloomberg",
                name="Commercial Paid Feeds (Polygon / Bloomberg / Refinitiv)",
                category="MarketDataProvider",
                data_type="Tick-level paid institutional feeds",
                retrieval_method="Disabled",
                auth_method="Paid subscription",
                access_tier=AccessTier.PAID_RESTRICTED_DISABLED,
                is_free=False,
                rate_limit="N/A",
                license="Commercial — Disabled by Zero-Cost Policy",
                attribution="N/A",
                enabled=False,
                freshness=Freshness.UNAVAILABLE,
                notes="Permanently disabled under strict zero-cost policy.",
            ),
        ]
        for p in defaults:
            self._providers[p.id] = p

    def list_all(self) -> list[dict]:
        return [p.to_dict() for p in self._providers.values()]

    def get(self, provider_id: str) -> Optional[ProviderMeta]:
        return self._providers.get(provider_id)

    def record_success(self, provider_id: str, freshness: Freshness = Freshness.DELAYED) -> None:
        p = self._providers.get(provider_id)
        if p:
            p.latest_success = datetime.now(timezone.utc).isoformat()
            p.last_error = None
            p.freshness = freshness

    def record_failure(self, provider_id: str, error: str) -> None:
        p = self._providers.get(provider_id)
        if p:
            p.latest_failure = datetime.now(timezone.utc).isoformat()
            p.last_error = error[:300]
            p.freshness = Freshness.STALE if p.latest_success else Freshness.UNAVAILABLE


provider_registry = ProviderRegistry()
