"""Tests for QuantOS Updated Implementation Plan (MCX, Source Router, Chronos, Paper Fill, Zerodha Gate)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.main import app
from app.services.broker.zerodha_client import LiveTradingDisabledError, zerodha_client
from app.services.forecasting.chronos_service import chronos_service
from app.services.forecasting.feature_builder import build_forecast_features
from app.services.forecasting.forecast_evaluator import evaluate_forecasts
from app.services.market_data.data_quality import validate_bars
from app.services.market_data.provider_base import AdapterResult, MarketDataAdapter, NormalizedBar, ProviderRole
from app.services.market_data.source_router import SourceRouter
from app.services.mcx.contract_master import mcx_contract_master
from app.services.paper.fill_simulator import simulate_fill


def _make_bar(ts: datetime, close: float = 6000.0, symbol: str = "CRUDEOIL", exchange: str = "MCX") -> NormalizedBar:
    return NormalizedBar(
        symbol=symbol,
        exchange=exchange,
        expiry="2026-12-19",
        interval="5m",
        timestamp_utc=ts.isoformat(),
        received_at_utc=ts.isoformat(),
        open=close - 5.0,
        high=close + 10.0,
        low=close - 10.0,
        close=close,
        volume=500.0,
        source="test",
    )


def test_data_quality_gates_and_staleness():
    now = datetime.now(timezone.utc)
    fresh_bars = [_make_bar(now - timedelta(minutes=10)), _make_bar(now - timedelta(minutes=5)), _make_bar(now - timedelta(minutes=5))]
    qr = validate_bars(fresh_bars, "CRUDEOIL", "MCX", now_utc=now)
    assert qr.passed is True
    assert qr.duplicates_removed == 1

    # Stale bar (> 900s) must fail
    stale_bars = [_make_bar(now - timedelta(hours=2))]
    qr_stale = validate_bars(stale_bars, "CRUDEOIL", "MCX", now_utc=now)
    assert qr_stale.passed is False
    assert qr_stale.stale is True

    # Mismatched contract must be rejected
    bad_bars = [_make_bar(now - timedelta(minutes=2), symbol="NIFTY", exchange="NSE")]
    qr_bad = validate_bars(bad_bars, "CRUDEOIL", "MCX", now_utc=now)
    assert qr_bad.passed is False
    assert qr_bad.rejected_count == 1


def test_source_router_failover_and_hold():
    now = datetime.now(timezone.utc)

    class FailingAdapter(MarketDataAdapter):
        provider_id = "primary_fail"
        role = ProviderRole.PRIMARY
        enabled = True

        def fetch_bars(self, symbol, exchange="MCX", interval="5m", n_bars=100, expiry=""):
            return AdapterResult(provider_id=self.provider_id, role=self.role, available=False, fresh=False, error="Outage")

    class HealthyFallback(MarketDataAdapter):
        provider_id = "fallback_ok"
        role = ProviderRole.FALLBACK
        enabled = True

        def fetch_bars(self, symbol, exchange="MCX", interval="5m", n_bars=100, expiry=""):
            return AdapterResult(
                provider_id=self.provider_id,
                role=self.role,
                available=True,
                fresh=True,
                bars=[_make_bar(now - timedelta(minutes=2))],
            )

    # Primary fails -> switches to Fallback
    r1 = SourceRouter(primary=FailingAdapter(), fallback=HealthyFallback()).route("CRUDEOIL", "MCX")
    assert r1.state == "FALLBACK_ACTIVE"
    assert r1.allow_new_strategy_decisions is True

    # Both fail -> enters HOLD and blocks new strategy decisions
    r2 = SourceRouter(primary=FailingAdapter()).route("CRUDEOIL", "MCX")
    assert r2.state == "HOLD"
    assert r2.allow_new_strategy_decisions is False


def test_mcx_contract_master_blocks_proxy_execution():
    contracts = mcx_contract_master.list_contracts()
    assert len(contracts) >= 4
    for c in contracts:
        assert c["allow_proxy_pricing_for_execution"] is False


def test_chronos_shadow_forecast_and_evaluator():
    closes = [6000.0 + i * 2.5 for i in range(40)]
    fc = chronos_service.forecast_quantiles(closes, horizon=6, bar_interval="5m")
    assert fc["shadow_only"] is True
    assert len(fc["quantiles"]["q50"]) == 6

    feats = build_forecast_features(fc)
    assert feats["shadow_only"] is True
    assert "not_standalone_order" in feats["feature_role"]

    ev = evaluate_forecasts(
        actuals=[102.0, 104.0, 103.0],
        q10_preds=[99.0, 101.0, 100.0],
        q50_preds=[101.5, 103.5, 102.5],
        q90_preds=[105.0, 107.0, 106.0],
        prev_closes=[100.0, 102.0, 104.0],
    )
    assert ev["calibration_coverage_pct"] == 100.0
    assert ev["quantile_loss"]["mean"] >= 0.0


def test_paper_fill_simulator_and_zerodha_gate():
    fill = simulate_fill("BUY", quantity=10, market_price=6000.0, available_bar_volume=20.0, max_participation_rate=0.25)
    assert fill.status == "PARTIALLY_FILLED"
    assert fill.filled_qty == 5.0
    assert fill.fees > 0

    with pytest.raises(LiveTradingDisabledError):
        zerodha_client.place_order("CRUDEOIL", "MCX", "BUY", 1)


def test_quantos_v2_api_endpoints():
    with TestClient(app) as client:
        g = client.get("/api/quantos/release-gates")
        assert g.status_code == 200
        assert g.json()["live_trading_enabled"] is False
        assert len(g.json()["gates"]) == 6

        c = client.get("/api/quantos/mcx/contracts")
        assert c.status_code == 200
        assert len(c.json()["contracts"]) >= 4

        r = client.post("/api/quantos/router/evaluate?symbol=CRUDEOIL&exchange=MCX&interval=5m")
        assert r.status_code == 200
        assert r.json()["state"] in ("PRIMARY_ACTIVE", "FALLBACK_ACTIVE", "HOLD")

        fc = client.post("/api/quantos/forecast/shadow", json={"symbol": "MCX_CRUDE_OPTION", "option_type": "CE", "strike": 7750, "days_to_expiry": 14, "market_option_price": 220, "actual_futures_price": 7730})
        assert fc.status_code == 200
        data = fc.json()
        assert data["option_forecast"] is not None
        assert abs(data["option_forecast"]["current_option_price_inr"] - 220.0) < 1.0
        assert data["option_forecast"]["option_q10_inr"] <= data["option_forecast"]["option_q50_inr"] <= data["option_forecast"]["option_q90_inr"]

        csv_chain = b"strike,ce_ltp,pe_ltp,ce_oi,pe_oi\n7700,250,195,1200,900\n7750,220,215,1500,1100\n"
        imp = client.post("/api/quantos/mcx/option-chain-import?underlying_price=7730&days_to_expiry=14", files={"file": ("mcx_chain.csv", csv_chain, "text/csv")})
        assert imp.status_code == 200
        assert imp.json()["rows_imported"] == 2
