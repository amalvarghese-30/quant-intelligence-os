"""Realistic Paper Fill Simulator: latency, partial fills, rejects, fees, and slippage."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class SimulatedFill:
    status: str  # FILLED | PARTIALLY_FILLED | REJECTED
    filled_qty: float
    remaining_qty: float
    fill_price: float
    slippage_cost: float
    fees: float
    simulated_latency_ms: int
    rejection_reason: Optional[str] = None


def simulate_fill(
    side: str,
    quantity: float,
    market_price: float,
    available_bar_volume: float = 1000.0,
    contract_multiplier: float = 100.0,
    slippage_bps: float = 5.0,
    latency_ms: int = 120,
    max_participation_rate: float = 0.25,
) -> SimulatedFill:
    if market_price <= 0 or quantity <= 0:
        return SimulatedFill(
            status="REJECTED",
            filled_qty=0.0,
            remaining_qty=quantity,
            fill_price=0.0,
            slippage_cost=0.0,
            fees=0.0,
            simulated_latency_ms=latency_ms,
            rejection_reason="Invalid price or quantity.",
        )

    max_fillable = max(1.0, available_bar_volume * max_participation_rate)
    filled = min(quantity, max_fillable)
    remaining = max(0.0, quantity - filled)
    status = "FILLED" if remaining == 0 else "PARTIALLY_FILLED"

    slip_frac = slippage_bps / 10000.0
    fill_px = market_price * (1.0 + slip_frac) if side.upper() == "BUY" else market_price * (1.0 - slip_frac)
    fill_px = round(fill_px, 4)

    notional = filled * contract_multiplier * fill_px
    slippage_cost = round(abs(fill_px - market_price) * filled * contract_multiplier, 2)
    brokerage = min(20.0, notional * 0.0003)
    exchange_taxes = notional * 0.0005
    fees = round(brokerage + exchange_taxes, 2)

    return SimulatedFill(
        status=status,
        filled_qty=filled,
        remaining_qty=remaining,
        fill_price=fill_px,
        slippage_cost=slippage_cost,
        fees=fees,
        simulated_latency_ms=latency_ms,
    )
