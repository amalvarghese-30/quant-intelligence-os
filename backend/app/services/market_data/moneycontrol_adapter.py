"""Reserved Moneycontrol MCX real-time fallback adapter.
Disabled/unimplemented until an authorized MCX futures/options feed/API is identified and validated.
Never substitutes an NSE/BSE-only scraper for MCX crude oil.
"""
from app.services.market_data.provider_base import (
    AdapterResult,
    DataRights,
    MarketDataAdapter,
    ProviderRole,
)


class MoneycontrolAdapter(MarketDataAdapter):
    provider_id = "moneycontrol_reserved"
    role = ProviderRole.RESERVED_DISABLED
    enabled = False
    data_rights = DataRights(
        automated_collection=False,
        internal_storage=False,
        algorithmic_decision_support=False,
        paper_trading=False,
        live_trading=False,
        ml_training=False,
        written_terms_ref="Reserved placeholder: no qualifying Moneycontrol MCX real-time API verified.",
    )

    def fetch_bars(self, symbol: str, exchange: str = "MCX", interval: str = "5m", n_bars: int = 100, expiry: str = "") -> AdapterResult:
        return AdapterResult(
            provider_id=self.provider_id,
            role=self.role,
            available=False,
            fresh=False,
            error="Moneycontrol MCX fallback is reserved/disabled: no authorized MCX real-time feed verified.",
            data_rights=self.data_rights,
        )
