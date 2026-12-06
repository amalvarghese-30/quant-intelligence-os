"""Source Router: TradingView (primary candidate) -> Moneycontrol (authorized fallback) -> HOLD.
Tracks provider state, freshness, instrument match, permission status, and emits audit events.
Never silently blends stale prices, different expiries, or mismatched contracts.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from app.services.market_data.data_quality import QualityReport, validate_bars
from app.services.market_data.moneycontrol_adapter import MoneycontrolAdapter
from app.services.market_data.provider_base import AdapterResult, MarketDataAdapter, NormalizedBar
from app.services.market_data.tradingview_data_adapter import TradingViewDataAdapter


@dataclass
class RouteDecision:
    state: str  # PRIMARY_ACTIVE | FALLBACK_ACTIVE | HOLD
    allow_new_strategy_decisions: bool
    active_provider: Optional[str]
    bars: List[NormalizedBar] = field(default_factory=list)
    quality: Optional[QualityReport] = None
    reason: str = ""
    audit_events: List[Dict[str, Any]] = field(default_factory=list)


class SourceRouter:
    def __init__(
        self,
        primary: Optional[MarketDataAdapter] = None,
        fallback: Optional[MarketDataAdapter] = None,
    ) -> None:
        self.primary = primary or TradingViewDataAdapter()
        self.fallback = fallback or MoneycontrolAdapter()
        self.audit_log: List[Dict[str, Any]] = []
        self.last_state: str = "HOLD"

    def _emit_audit(self, event_type: str, detail: str, provider_id: str = "") -> Dict[str, Any]:
        ev = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "provider_id": provider_id,
            "detail": detail,
        }
        self.audit_log.append(ev)
        self.audit_log = self.audit_log[-200:]
        return ev

    def route(
        self,
        symbol: str = "CRUDEOIL",
        exchange: str = "MCX",
        interval: str = "5m",
        expiry: str = "",
        n_bars: int = 100,
        max_staleness_seconds: float = 900.0,
    ) -> RouteDecision:
        events: List[Dict[str, Any]] = []

        # 1. Try Primary
        if self.primary.enabled:
            p_res: AdapterResult = self.primary.fetch_bars(symbol, exchange, interval, n_bars, expiry)
            if p_res.available and p_res.bars:
                qr = validate_bars(p_res.bars, symbol, exchange, expiry, max_staleness_seconds)
                if qr.passed:
                    if self.last_state != "PRIMARY_ACTIVE":
                        events.append(self._emit_audit("SWITCH_TO_PRIMARY", "Primary feed passed quality gates.", self.primary.provider_id))
                    self.last_state = "PRIMARY_ACTIVE"
                    return RouteDecision(
                        state="PRIMARY_ACTIVE",
                        allow_new_strategy_decisions=True,
                        active_provider=self.primary.provider_id,
                        bars=qr.valid_bars,
                        quality=qr,
                        reason="Primary feed active and validated.",
                        audit_events=events,
                    )
                events.append(self._emit_audit("PRIMARY_QUALITY_FAIL", "; ".join(qr.reasons), self.primary.provider_id))
            else:
                events.append(self._emit_audit("PRIMARY_UNAVAILABLE", p_res.error or "No bars", self.primary.provider_id))

        # 2. Try Authorized Fallback (only if enabled & passes same validation)
        if self.fallback.enabled:
            f_res: AdapterResult = self.fallback.fetch_bars(symbol, exchange, interval, n_bars, expiry)
            if f_res.available and f_res.bars:
                qr = validate_bars(f_res.bars, symbol, exchange, expiry, max_staleness_seconds)
                if qr.passed:
                    if self.last_state != "FALLBACK_ACTIVE":
                        events.append(self._emit_audit("SWITCH_TO_FALLBACK", "Fallback feed passed quality gates.", self.fallback.provider_id))
                    self.last_state = "FALLBACK_ACTIVE"
                    return RouteDecision(
                        state="FALLBACK_ACTIVE",
                        allow_new_strategy_decisions=True,
                        active_provider=self.fallback.provider_id,
                        bars=qr.valid_bars,
                        quality=qr,
                        reason="Fallback feed active and validated.",
                        audit_events=events,
                    )
                events.append(self._emit_audit("FALLBACK_QUALITY_FAIL", "; ".join(qr.reasons), self.fallback.provider_id))
            else:
                events.append(self._emit_audit("FALLBACK_UNAVAILABLE", f_res.error or "No bars", self.fallback.provider_id))
        else:
            events.append(self._emit_audit("FALLBACK_DISABLED", "Fallback adapter is reserved/disabled.", self.fallback.provider_id))

        # 3. Enter HOLD and block new strategy decisions
        if self.last_state != "HOLD":
            events.append(self._emit_audit("ENTER_HOLD", "Neither primary nor fallback feed is eligible/fresh. Blocking new strategy decisions."))
        self.last_state = "HOLD"
        return RouteDecision(
            state="HOLD",
            allow_new_strategy_decisions=False,
            active_provider=None,
            bars=[],
            quality=None,
            reason="HOLD: Neither primary nor authorized fallback MCX feed is eligible/fresh. New strategy decisions blocked.",
            audit_events=events,
        )


source_router = SourceRouter()
