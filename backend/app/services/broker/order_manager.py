"""Idempotent Order Manager for Paper & Future Broker Execution."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, Optional
import uuid


@dataclass
class ManagedOrder:
    client_order_id: str
    symbol: str
    exchange: str
    side: str
    quantity: int
    order_type: str
    status: str = "CREATED"
    broker_order_id: Optional[str] = None
    created_at_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class OrderManager:
    def __init__(self) -> None:
        self._orders: Dict[str, ManagedOrder] = {}

    def register_idempotent(
        self,
        symbol: str,
        exchange: str,
        side: str,
        quantity: int,
        order_type: str = "MARKET",
        client_order_id: Optional[str] = None,
    ) -> ManagedOrder:
        cid = client_order_id or f"qos-{uuid.uuid4().hex[:12]}"
        if cid in self._orders:
            return self._orders[cid]
        ord_obj = ManagedOrder(
            client_order_id=cid,
            symbol=symbol,
            exchange=exchange,
            side=side,
            quantity=quantity,
            order_type=order_type,
        )
        self._orders[cid] = ord_obj
        return ord_obj

    def get(self, client_order_id: str) -> Optional[ManagedOrder]:
        return self._orders.get(client_order_id)


order_manager = OrderManager()
