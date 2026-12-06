"""Experimental WebSocket compatibility adapter for Tekyyy/tvscraper.
Personal, non-commercial use only; MCX crude futures support is unverified.
Disabled by default and never used as the MCX production adapter.
"""
from app.services.market_data.provider_base import (
    AdapterResult,
    DataRights,
    MarketDataAdapter,
    ProviderRole,
)


class TradingViewStreamAdapter(MarketDataAdapter):
    provider_id = "tvscraper_experimental"
    role = ProviderRole.EXPERIMENTAL
    enabled = False
    data_rights = DataRights(
        automated_collection=False,
        internal_storage=False,
        algorithmic_decision_support=False,
        paper_trading=False,
        live_trading=False,
        ml_training=False,
        written_terms_ref="Tekyyy/tvscraper: personal, non-commercial use only; MCX crude futures unverified.",
    )

    def fetch_bars(self, symbol: str, exchange: str = "MCX", interval: str = "5m", n_bars: int = 100, expiry: str = "") -> AdapterResult:
        return AdapterResult(
            provider_id=self.provider_id,
            role=self.role,
            available=False,
            fresh=False,
            error="tvscraper compatibility experiment is disabled by default (MCX crude support unverified).",
            data_rights=self.data_rights,
        )
