"""Authoritative MCX Crude Oil Futures & Options Contract Master.
Never prices executable MCX contracts from WTI x USDINR indicative proxy.
Supports dynamic contract registration from exchange/Zerodha instrument dumps.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Dict, List, Optional


@dataclass
class McxContractSpec:
    instrument_token: str
    tradingsymbol: str
    name: str
    exchange: str
    instrument_type: str  # FUT | OPT
    expiry: str
    lot_size: int
    multiplier: float
    tick_size: float
    tick_value_inr: float
    strike: Optional[float] = None
    option_type: str = ""  # CE | PE | ""
    settlement_method: str = "Cash (INR)"
    source: str = "MCX Reference Spec (verify against broker instrument master)"
    is_authoritative_live_quote: bool = False
    allow_proxy_pricing_for_execution: bool = False
    updated_at_utc: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)


class McxContractMaster:
    def __init__(self) -> None:
        self._contracts: Dict[str, McxContractSpec] = {}
        self._seed_reference_specs()

    def _seed_reference_specs(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        specs = [
            McxContractSpec(
                instrument_token="MCX:CRUDEOIL:FUT:NEAR",
                tradingsymbol="CRUDEOIL",
                name="MCX Standard Crude Oil Futures (100 bbl)",
                exchange="MCX",
                instrument_type="FUT",
                expiry="NEAR_MONTH_VERIFY_EXCHANGE",
                lot_size=100,
                multiplier=100.0,
                tick_size=1.0,
                tick_value_inr=100.0,
                updated_at_utc=now_iso,
            ),
            McxContractSpec(
                instrument_token="MCX:CRUDEOILM:FUT:NEAR",
                tradingsymbol="CRUDEOILM",
                name="MCX Crude Oil Mini Futures (10 bbl)",
                exchange="MCX",
                instrument_type="FUT",
                expiry="NEAR_MONTH_VERIFY_EXCHANGE",
                lot_size=10,
                multiplier=10.0,
                tick_size=1.0,
                tick_value_inr=10.0,
                updated_at_utc=now_iso,
            ),
            McxContractSpec(
                instrument_token="MCX:CRUDEOIL:OPT:CE",
                tradingsymbol="CRUDEOIL_CE",
                name="MCX Standard Crude Oil Call Option on Futures",
                exchange="MCX",
                instrument_type="OPT",
                expiry="NEAR_MONTH_VERIFY_EXCHANGE",
                lot_size=100,
                multiplier=100.0,
                tick_size=1.0,
                tick_value_inr=100.0,
                strike=6000.0,
                option_type="CE",
                updated_at_utc=now_iso,
            ),
            McxContractSpec(
                instrument_token="MCX:CRUDEOIL:OPT:PE",
                tradingsymbol="CRUDEOIL_PE",
                name="MCX Standard Crude Oil Put Option on Futures",
                exchange="MCX",
                instrument_type="OPT",
                expiry="NEAR_MONTH_VERIFY_EXCHANGE",
                lot_size=100,
                multiplier=100.0,
                tick_size=1.0,
                tick_value_inr=100.0,
                strike=6000.0,
                option_type="PE",
                updated_at_utc=now_iso,
            ),
        ]
        for s in specs:
            self._contracts[s.instrument_token] = s

    def list_contracts(self) -> List[Dict]:
        return [c.to_dict() for c in self._contracts.values()]

    def get(self, token: str) -> Optional[McxContractSpec]:
        return self._contracts.get(token)

    def register_from_broker(self, spec: McxContractSpec) -> None:
        spec.allow_proxy_pricing_for_execution = False
        spec.updated_at_utc = datetime.now(timezone.utc).isoformat()
        self._contracts[spec.instrument_token] = spec


mcx_contract_master = McxContractMaster()
