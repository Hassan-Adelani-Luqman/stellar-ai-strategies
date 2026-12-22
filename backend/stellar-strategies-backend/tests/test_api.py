import pytest
import requests

from conftest import NOW_MS, TODAY, daily, zigzag
from src.routes import api
from src.stellar_data import FETCH_FAILED_NOTE, MARKET_ASSETS, describe

PRICES = {"XLM": 0.1, "AQUA": 0.0002, "EURC": 1.07, "yUSDC": 1.0, "yXLM": 0.1, "VELO": 0.002, "LSP": 0.0001,
          "MOBI": 0.0004}


def fake_summary(asset):
    if asset.code == "USDC":
        return {**describe(asset), "available": True, "price_usd": 1.0}
    return {**describe(asset), "available": True, "price_usd": PRICES[asset.code], "change_24h": 0.01,
            "volume_24h_usd": 1000.0}


@pytest.fixture
def horizon(monkeypatch):
    """Replace Horizon with canned data; returns a dict of switches for failures."""
    switches = {"ledger_down": False, "daily_down": set()}

    def fake_network():
        if switches["ledger_down"]:
            return {"available": False, "note": FETCH_FAILED_NOTE}
        return {"available": True, "latest_ledger": 1, "closed_at": "2026-01-01T00:00:00Z", "operations": 5,
                "successful_transactions": 2, "base_fee_stroops": 100}

    def fake_daily(asset):
        if asset.code in switches["daily_down"]:
            raise requests.ConnectionError("down")
        return daily(zigzag(1.0, 0.03, 0.02, 60), last_day=TODAY)

    monkeypatch.setattr(api, "network_status", fake_network)
    monkeypatch.setattr(api, "market_summary", fake_summary)
    monkeypatch.setattr(api, "daily_candles", fake_daily)
    monkeypatch.setattr(api.time, "time", lambda: NOW_MS / 1000)
    return switches


def test_health(client):
    response = client.get("/api/ai/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_market_data_is_cacheable_by_the_cdn(client, horizon):
    response = client.get("/api/ai/market-data")
    assert response.status_code == 200
    assert [a["code"] for a in response.json["assets"]] == [a.code for a in MARKET_ASSETS]
    assert "s-maxage=60" in response.headers["Cache-Control"]


def test_market_data_with_a_failure_is_not_cached(client, horizon):
    horizon["ledger_down"] = True
    response = client.get("/api/ai/market-data")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"


def test_signals(client, horizon):
    response = client.get("/api/ai/signals")
    assert response.status_code == 200
    by_code = {s["code"]: s for s in response.json["signals"]}
    assert by_code["XLM"]["signal"] == "bullish"
    assert by_code["EURC"]["signal"] is None
    assert "Pegged" in by_code["EURC"]["note"]
    assert "disclaimer" in response.json
    assert "s-maxage=600" in response.headers["Cache-Control"]


def test_signals_report_failures_without_caching(client, horizon):
    horizon["daily_down"] = {"AQUA"}
    response = client.get("/api/ai/signals")
    aqua = next(s for s in response.json["signals"] if s["code"] == "AQUA")
    assert aqua["signal"] is None
    assert aqua["note"] == FETCH_FAILED_NOTE
    assert "failed" not in aqua
    assert response.headers["Cache-Control"] == "no-store"


def test_portfolio_analysis(client, horizon):
    response = client.post("/api/ai/portfolio-analysis",
                           json={"holdings": {"XLM": 1000, "USDC": 100, "AQUA": 0}, "risk_tolerance": "high"})
    assert response.status_code == 200
    body = response.json
    assert body["total_value_usd"] == pytest.approx(200)
    assert [p["code"] for p in body["positions"]] == ["XLM", "USDC"]
    assert body["positions"][0]["signal"] == "bullish"
    assert body["risk_tolerance"] == "high"
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("not json", "Send a JSON object"),
        ({"holdings": {}}, "holdings must map asset codes"),
        ({"holdings": {"BTC": 1}}, "Unsupported asset 'BTC'"),
        ({"holdings": {"XLM": -5}}, "must be a number of zero or more"),
        ({"holdings": {"XLM": True}}, "must be a number of zero or more"),
        ({"holdings": {"XLM": "10"}}, "must be a number of zero or more"),
        ({"holdings": {"XLM": 0}}, "above zero"),
        ({"holdings": {"XLM": 1}, "risk_tolerance": "extreme"}, "risk_tolerance must be one of"),
    ],
)
def test_portfolio_analysis_rejects_bad_input(client, horizon, body, message):
    if isinstance(body, str):
        response = client.post("/api/ai/portfolio-analysis", data=body, content_type="application/json")
    else:
        response = client.post("/api/ai/portfolio-analysis", json=body)
    assert response.status_code == 400
    assert message in response.json["message"]


@pytest.mark.parametrize("path", ["/api/ai/nope", "/api/users", "/"])
def test_unknown_paths_are_json_404s(client, path):
    response = client.get(path)
    assert response.status_code == 404
    assert response.json["error"] == "Not Found"


def test_unexpected_errors_do_not_leak_details(client, monkeypatch):
    def explode(*args):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(api, "parallel_map", explode)
    response = client.get("/api/ai/market-data")
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)
