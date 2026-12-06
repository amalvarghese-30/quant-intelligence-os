"""Provider-neutral market data adapter contracts and data-rights permissions."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class ProviderRole(str, Enum):
    PRIMARY = "primary"
    FALLBACK = "fallback"
    EXPERIMENTAL = "experimental"
    RESERVED_DISABLED = "reserved_disabled"


@dataclass
class DataRights:
    automated_collection: bool = False
    internal_storage: bool = False
    algorithmic_decision_support: bool = False
    paper_trading: bool = False
    live_trading: bool = False
    ml_training: bool = False
    written_terms_ref: str = "Unverified — do not use for live trading or ML training without explicit permission."


@dataclass
class NormalizedBar:
    symbol: str
    exchange: str
    expiry: str
    interval: str
    timestamp_utc: str
    received_at_utc: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    open_interest: float = 0.0
    source: str = ""
    is_executable: bool = False
    instrument_type: str = "FUT"  # FUT | OPT | EQ | IDX
    strike: Optional[float] = None
    option_type: str = ""  # CE | PE | ""


@dataclass
class AdapterResult:
    provider_id: str
    role: ProviderRole
    available: bool
    fresh: bool
    bars: List[NormalizedBar] = field(default_factory=list)
    latency_ms: Optional[float] = None
    error: Optional[str] = None
    data_rights: DataRights = field(default_factory=DataRights)
    metadata: Dict[str, Any] = field(default_factory=dict)


class MarketDataAdapter:
    """Base contract for all QuantOS market data providers."""

    provider_id: str = "base"
    role: ProviderRole = ProviderRole.EXPERIMENTAL
    enabled: bool = False
    data_rights: DataRights = DataRights()

    def fetch_bars(
        self,
        symbol: str,
        exchange: str = "MCX",
        interval: str = "5m",
        n_bars: int = 100,
        expiry: str = "",
    ) -> AdapterResult:
        raise NotImplementedError

    def health(self) -> Dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "role": self.role.value,
            "enabled": self.enabled,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "data_rights": {
                "automated_collection": self.data_rights.automated_collection,
                "ml_training": self.data_rights.ml_training,
                "live_trading": self.data_rights.live_trading,
                "written_terms_ref": self.data_rights.written_terms_ref,
            },
        }
