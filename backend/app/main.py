"""Quant Intelligence OS — FastAPI Application Entrypoint."""
import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import auth, autopilot, backtest, crude_oil, intelligence, markets, options, paper_trading, quantos_v2
from app.core.config import settings
from app.core.database import AsyncSessionLocal, init_db
from app.services.autopilot_engine import autopilot_scheduler_loop
from app.services.instrument_service import seed_instruments
from app.services.provider_registry import provider_registry


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_instruments(db)
    scheduler_task = asyncio.create_task(autopilot_scheduler_loop())
    try:
        yield
    finally:
        scheduler_task.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler_task


app = FastAPI(
    title=settings.APP_NAME,
    description=settings.APP_SUBTITLE,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(markets.router)
app.include_router(crude_oil.router)
app.include_router(options.router)
app.include_router(backtest.router)
app.include_router(intelligence.router)
app.include_router(paper_trading.router)
app.include_router(autopilot.router)
app.include_router(quantos_v2.router)


@app.get("/api/health")
async def health_check():
    db_ok = False
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "trading_mode": settings.TRADING_MODE,
        "live_trading_enabled": settings.LIVE_TRADING_ENABLED,
        "database_ok": db_ok,
        "providers_registered": len(provider_registry.list_all()),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
