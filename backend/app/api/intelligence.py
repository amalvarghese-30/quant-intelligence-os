"""Macro, News, Climate & Local AI Research Assistant API."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.instrument import Instrument
from app.services.ai_research_service import check_ollama_status, generate_research_report
from app.services.intelligence_service import fetch_climate_commodity_weather, fetch_macro_indicators, fetch_news

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


class AIResearchRequest(BaseModel):
    symbol: str = "WTI"
    question: str = "Summarize the current technical regime, key risks, and recent news."


@router.get("/macro")
async def get_macro():
    return fetch_macro_indicators()


@router.get("/news")
async def get_news(query: str = "crude oil OR stock market OR federal reserve OR RBI", limit: int = 20):
    return fetch_news(query=query, limit=limit)


@router.get("/climate")
async def get_climate():
    return fetch_climate_commodity_weather()


@router.get("/ollama-status")
async def ollama_status():
    return check_ollama_status()


@router.post("/ai-research")
async def run_ai_research(req: AIResearchRequest, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Instrument).where(Instrument.symbol == req.symbol))
    inst = res.scalar_one_or_none()
    yahoo_sym = inst.yahoo_symbol if inst else req.symbol
    is_mcx = req.symbol.startswith("MCX_CRUDE")
    return generate_research_report(req.symbol, yahoo_sym, req.question, is_mcx_crude=is_mcx)
