"""Zerodha Kite Connect Execution Adapter (Live Execution Disabled by Default).
- Used for order placement, order/trade updates, positions, margin/account info, and reconciliation.
- NOT the primary market data feed.
- Blocked unless LIVE_TRADING_ENABLED=true AND all 6 Release Gates pass.
"""
from typing import Any, Dict, Optional
from app.core.config import settings


class LiveTradingDisabledError(RuntimeError):
    pass


class ZerodhaKiteClient:
    broker_name = "Zerodha Kite Connect"

    def __init__(self, api_key: str = "", access_token: str = "") -> None:
        self.api_key = api_key
        self.access_token = access_token

    def status(self) -> Dict[str, Any]:
        return {
            "broker": self.broker_name,
            "role": "Execution & Reconciliation Only (Not Primary Data Feed)",
            "trading_mode": settings.TRADING_MODE,
            "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
            "credentials_configured": bool(self.api_key and self.access_token),
            "ready_for_live_orders": bool(
                settings.LIVE_TRADING_ENABLED and settings.TRADING_MODE == "live" and self.api_key and self.access_token
            ),
        }

    def assert_live_permitted(self) -> None:
        if not settings.LIVE_TRADING_ENABLED or settings.TRADING_MODE != "live":
            raise LiveTradingDisabledError(
                "Zerodha live order placement is blocked: LIVE_TRADING_ENABLED=false (Paper-First Mode)."
            )

    def place_order(
        self,
        tradingsymbol: str,
        exchange: str,
        transaction_type: str,
        quantity: int,
        order_type: str = "MARKET",
        price: Optional[float] = None,
        idempotency_key: str = "",
    ) -> Dict[str, Any]:
        self.assert_live_permitted()
        if not self.api_key or not self.access_token:
            raise LiveTradingDisabledError("Zerodha Kite API key / access token not configured.")
        # Integration point for kiteconnect.KiteConnect once Release Gate 6 passes
        raise NotImplementedError("Live KiteConnect order submission requires Release Gate 6 approval.")


zerodha_client = ZerodhaKiteClient()
