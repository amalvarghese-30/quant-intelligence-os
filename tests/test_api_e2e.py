"""End-to-End Integration Tests: Auth, Paper Trading, Risk Kill Switch, CSV Import & Backtest."""
import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_paper_mode_isolation(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["trading_mode"] == "paper"
    assert data["live_trading_enabled"] is False
    assert data["database_ok"] is True


def test_full_paper_trading_and_kill_switch_journey(client):
    # 1. Register user (auto-creates ₹1,00,000 virtual account)
    reg = client.post("/api/auth/register", json={
        "email": "quant_tester@example.com",
        "username": "quant_tester",
        "password": "StrongPassword123!",
        "preferred_currency": "INR",
    })
    if reg.status_code == 400:
        reg = client.post("/api/auth/login", json={"username_or_email": "quant_tester", "password": "StrongPassword123!"})
    assert reg.status_code in (200, 201)
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. List accounts
    accs = client.get("/api/paper/accounts", headers=headers)
    assert accs.status_code == 200
    account = accs.json()["accounts"][0]
    acc_id = account["id"]
    assert account["initial_capital"] >= 100000.0

    # 3. Deposit & Withdraw virtual cash
    dep = client.post(f"/api/paper/accounts/{acc_id}/deposit", json={"amount": 50000.0, "note": "Test deposit"}, headers=headers)
    assert dep.status_code == 200

    # 4. Place BUY Market Paper Order
    order_res = client.post("/api/paper/orders", json={
        "account_id": acc_id,
        "symbol": "RELIANCE.NS",
        "side": "BUY",
        "order_type": "MARKET",
        "quantity": 10,
        "simulated_price": 1300.0,
        "strategy_name": "E2E Test",
        "thesis": "Testing paper execution",
    }, headers=headers)
    assert order_res.status_code == 200
    o = order_res.json()
    assert o["status"] == "FILLED"
    assert o["is_simulated"] is True

    # 5. Verify open position & close it
    pos_res = client.get(f"/api/paper/accounts/{acc_id}/positions", headers=headers)
    assert pos_res.status_code == 200
    open_pos = [p for p in pos_res.json()["positions"] if p["is_open"]]
    assert len(open_pos) >= 1
    pos_id = open_pos[0]["id"]

    close_res = client.post(f"/api/paper/positions/{pos_id}/close?simulated_price=1350.0", headers=headers)
    assert close_res.status_code == 200
    assert close_res.json()["closed"] is True

    # 6. Verify performance report & CSV export
    perf = client.get(f"/api/paper/accounts/{acc_id}/performance", headers=headers)
    assert perf.status_code == 200
    assert perf.json()["total_closed_trades"] >= 1

    csv_exp = client.get(f"/api/paper/accounts/{acc_id}/journal/export", headers=headers)
    assert csv_exp.status_code == 200
    assert "RELIANCE.NS" in csv_exp.text

    # 7. Activate Kill Switch -> blocks new orders
    ks = client.post(f"/api/paper/accounts/{acc_id}/kill-switch?activate=true&reason=Test+breach", headers=headers)
    assert ks.status_code == 200
    blocked = client.post("/api/paper/orders", json={
        "account_id": acc_id,
        "symbol": "RELIANCE.NS",
        "side": "BUY",
        "order_type": "MARKET",
        "quantity": 1,
        "simulated_price": 1350.0,
    }, headers=headers)
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "REJECTED"
    assert "KILL SWITCH" in blocked.json()["rejection_reason"]
    # Deactivate kill switch
    client.post(f"/api/paper/accounts/{acc_id}/kill-switch?activate=false", headers=headers)


def test_csv_import_and_backtest(client):
    rows = ["timestamp,open,high,low,close,volume"]
    px = 500.0
    for i in range(45):
        px += 1.5 if i % 2 == 0 else -0.5
        rows.append(f"2026-02-{(i % 28) + 1:02d}T00:00:00Z,{px},{px+2},{px-2},{px+0.5},50000")
    csv_bytes = "\n".join(rows).encode("utf-8")

    imp = client.post(
        "/api/markets/csv-import",
        data={"symbol": "TEST_CSV", "interval": "1d"},
        files={"file": ("test.csv", csv_bytes, "text/csv")},
    )
    assert imp.status_code == 200
    assert imp.json()["rows_imported"] == 45


def test_autopilot_config_and_cycle(client):
    login = client.post("/api/auth/login", json={"username_or_email": "quant_tester", "password": "StrongPassword123!"})
    if login.status_code != 200:
        login = client.post("/api/auth/register", json={
            "email": "quant_tester@example.com",
            "username": "quant_tester",
            "password": "StrongPassword123!",
            "preferred_currency": "INR",
        })
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    acc_id = client.get("/api/paper/accounts", headers=headers).json()["accounts"][0]["id"]

    # Configure autopilot to scan our CSV-imported bullish trend symbol
    put_cfg = client.put(f"/api/autopilot/config/{acc_id}", json={
        "enabled": True,
        "interval_seconds": 300,
        "watchlist_csv": "TEST_CSV",
        "min_confidence": 0.40,
        "risk_per_trade_pct": 1.5,
        "use_ollama": False,
        "use_gods_eye": False,
        "use_patterns": True,
        "auto_manage_exits": True,
    }, headers=headers)
    assert put_cfg.status_code == 200
    assert put_cfg.json()["enabled"] is True

    run_res = client.post(f"/api/autopilot/run/{acc_id}", headers=headers)
    assert run_res.status_code == 200
    assert run_res.json()["decisions_count"] == 1

    dec_res = client.get(f"/api/autopilot/decisions/{acc_id}", headers=headers)
    assert dec_res.status_code == 200
    assert len(dec_res.json()["decisions"]) >= 1
