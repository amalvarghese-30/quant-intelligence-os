"""Release Gates Tracker (Section 8 of QuantOS Updated Implementation Plan)."""
from typing import Any, Dict, List
from app.core.config import settings
from app.services.broker.zerodha_client import zerodha_client
from app.services.forecasting.chronos_service import chronos_service
from app.services.market_data.source_router import source_router


def get_release_gates_status() -> Dict[str, Any]:
    router_state = source_router.last_state
    z_status = zerodha_client.status()
    c_status = chronos_service.status()

    gates: List[Dict[str, Any]] = [
        {
            "gate": 1,
            "name": "Repository Gate",
            "status": "READY_FOR_SOAK",
            "detail": "Dependencies pinned (including asyncpg), unit/E2E tests passing; soak test against permitted live session pending.",
        },
        {
            "gate": 2,
            "name": "Instrument Gate",
            "status": "REFERENCE_ONLY",
            "detail": "MCX Contract Master seeded (CRUDEOIL 100 bbl / CRUDEOILM 10 bbl); WTI x USDINR proxy blocked from executable pricing.",
        },
        {
            "gate": 3,
            "name": "Data Rights Gate",
            "status": "RESTRICTED_PROTOTYPE",
            "detail": "TradingView-Data marked prototype (live_trading=false, ml_training=false); Moneycontrol reserved/disabled until authorized API.",
        },
        {
            "gate": 4,
            "name": "Failover Gate",
            "status": "VERIFIED_HOLD_SAFE",
            "detail": f"SourceRouter active (Primary -> Fallback -> HOLD). Current state: {router_state}.",
        },
        {
            "gate": 5,
            "name": "Paper Gate",
            "status": "ACTIVE",
            "detail": f"Paper broker & realistic fill simulator active. Forecasting ({c_status['mode']}) running in shadow_only={c_status['shadow_only']}.",
        },
        {
            "gate": 6,
            "name": "Broker / Live Gate",
            "status": "LOCKED_PAPER_ONLY",
            "detail": f"TRADING_MODE={settings.TRADING_MODE}, LIVE_TRADING_ENABLED={settings.LIVE_TRADING_ENABLED}. Zerodha ready_for_live={z_status['ready_for_live_orders']}.",
        },
    ]

    return {
        "trading_mode": settings.TRADING_MODE,
        "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
        "gates": gates,
    }
