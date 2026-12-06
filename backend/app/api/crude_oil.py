"""Crude Oil Intelligence Workstation API."""
from typing import Optional
from fastapi import APIRouter
from pydantic import BaseModel

from app.services.crude_oil_service import (
    calculate_inventory_surprise,
    get_cftc_cot_crude,
    get_crude_dashboard,
    get_eia_inventories,
    get_futures_curve,
    run_crude_scenario,
)

router = APIRouter(prefix="/api/crude", tags=["crude_oil"])


class SurpriseRequest(BaseModel):
    actual_change_mbbl: float
    consensus_change_mbbl: Optional[float] = None


class ScenarioRequest(BaseModel):
    current_wti: float
    current_usdinr: float
    wti_shock_pct: float
    usdinr_shock_pct: float
    position_lots: float = 1.0
    contract_type: str = "MCX_CRUDEOIL"


@router.get("/dashboard")
async def crude_dashboard():
    return get_crude_dashboard()


@router.get("/curve")
async def crude_futures_curve():
    return get_futures_curve()


@router.get("/cot")
async def crude_cftc_cot():
    return get_cftc_cot_crude()


@router.get("/eia")
async def crude_eia_inventories():
    return get_eia_inventories()


@router.post("/surprise")
async def crude_inventory_surprise(req: SurpriseRequest):
    return calculate_inventory_surprise(req.actual_change_mbbl, req.consensus_change_mbbl)


@router.post("/scenario")
async def crude_scenario(req: ScenarioRequest):
    return run_crude_scenario(
        req.current_wti,
        req.current_usdinr,
        req.wti_shock_pct,
        req.usdinr_shock_pct,
        req.position_lots,
        req.contract_type,
    )
