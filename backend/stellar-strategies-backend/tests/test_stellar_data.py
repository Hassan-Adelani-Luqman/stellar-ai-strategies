import base64

import pytest
import requests

from src import stellar_data
from src.stellar_data import DAY_MS, HOUR_MS, Candle


def crc16_xmodem(data):
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def is_valid_account_id(key):
    """Stellar public key (StrKey): base32 of version byte + 32-byte key + CRC16 checksum."""
    try:
        decoded = base64.b32decode(key)
    except (ValueError, TypeError):
        return False
    payload, checksum = decoded[:-2], decoded[-2:]
    return (len(key) == 56 and payload[0] == 6 << 3
            and crc16_xmodem(payload).to_bytes(2, "little") == checksum)


@pytest.mark.parametrize("asset", list(stellar_data.SUPPORTED_ASSETS.values()), ids=lambda a: a.code)
def test_issuers_are_valid_stellar_accounts(asset):
    assert asset.issuer is None or is_valid_account_id(asset.issuer)


def test_issuer_check_rejects_the_old_mistyped_yxlm_issuer():
    assert not is_valid_account_id("GARDNV3Q7YGT4AKSDF25LT32YSCCW67OPAW7RJTGPXE2KPNQ9MSHLQM6")


def test_asset_params():
    assets = stellar_data.SUPPORTED_ASSETS
    assert stellar_data._asset_params("base", assets["XLM"]) == {"base_asset_type": "native"}
    assert stellar_data._asset_params("base", assets["AQUA"])["base_asset_type"] == "credit_alphanum4"
    assert stellar_data._asset_params("counter", assets["yUSDC"]) == {
        "counter_asset_type": "credit_alphanum12",
        "counter_asset_code": "yUSDC",
        "counter_asset_issuer": assets["yUSDC"].issuer,
    }


class FakeResponse:
    def __init__(self, payload=None, status=200, headers=None):
        self.payload, self.status_code, self.headers = payload, status, headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self.payload


def test_fetch_candles_requests_whole_periods_and_parses(monkeypatch):
    calls = []

    def fake_get(url, params, timeout):
        calls.append((url, params))
        return FakeResponse({"_embedded": {"records": [
            {"timestamp": "1700000000000", "open": "1.0", "high": "1.2", "low": "0.9", "close": "1.1",
             "counter_volume": "250.5"},
        ]}})

    monkeypatch.setattr(stellar_data._session, "get", fake_get)
    now_ms = 10 * DAY_MS + 5 * HOUR_MS
    candles = stellar_data.fetch_candles(stellar_data.SUPPORTED_ASSETS["XLM"], DAY_MS, 3, now_ms=now_ms)

    assert candles == [Candle(1_700_000_000_000, 1.0, 1.2, 0.9, 1.1, 250.5)]
    url, params = calls[0]
    assert url.endswith("/trade_aggregations")
    assert params["end_time"] == 11 * DAY_MS  # end of the current, partial day
    assert params["start_time"] == 8 * DAY_MS
    assert params["counter_asset_code"] == "USDC"


def test_market_summary_from_hourly_candles(monkeypatch):
    candles = [Candle(0, 2.0, 2.0, 2.0, 2.0, 100.0), Candle(HOUR_MS, 2.0, 2.2, 2.0, 2.2, 50.0)]
    monkeypatch.setattr(stellar_data, "hourly_candles", lambda asset: candles)
    summary = stellar_data.market_summary(stellar_data.SUPPORTED_ASSETS["XLM"])
    assert summary["available"] is True
    assert summary["price_usd"] == 2.2
    assert summary["change_24h"] == pytest.approx(0.1)
    assert summary["volume_24h_usd"] == 150.0


def test_market_summary_without_trades_is_unavailable(monkeypatch):
    monkeypatch.setattr(stellar_data, "hourly_candles", lambda asset: [])
    summary = stellar_data.market_summary(stellar_data.SUPPORTED_ASSETS["MOBI"])
    assert summary["available"] is False
    assert "price_usd" not in summary


def test_failed_requests_are_reported_and_not_cached(monkeypatch):
    responses = iter([requests.ConnectionError("down"),
                      FakeResponse({"_embedded": {"records": []}})])

    def fake_get(url, params, timeout):
        response = next(responses)
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(stellar_data._session, "get", fake_get)
    asset = stellar_data.SUPPORTED_ASSETS["AQUA"]
    assert stellar_data.market_summary(asset)["note"] == stellar_data.FETCH_FAILED_NOTE
    # The failure wasn't cached: the next call reaches Horizon again.
    assert stellar_data.market_summary(asset)["note"] == "No trades against USDC in the last 24 hours."


def test_usdc_is_the_quote_currency():
    summary = stellar_data.market_summary(stellar_data.USDC)
    assert summary["price_usd"] == 1.0


def test_cache_reuses_values_until_they_expire(monkeypatch):
    cache = stellar_data.TTLCache()
    clock = iter([0.0, 0.5, 2.0])
    monkeypatch.setattr(stellar_data.time, "monotonic", lambda: next(clock))
    counter = iter(range(10))
    assert cache.get_or_compute("k", 1, lambda: next(counter)) == 0
    assert cache.get_or_compute("k", 1, lambda: next(counter)) == 0
    assert cache.get_or_compute("k", 1, lambda: next(counter)) == 1


LEDGERS = {"_embedded": {"records": [{"sequence": 1}]}}


def scripted_get(monkeypatch, script):
    """Replace HTTP GETs with `script[host]`: a list of responses or exceptions, used in order."""
    calls = []

    def fake_get(url, params, timeout):
        host = url.split("/")[2]
        calls.append(host)
        outcome = script[host].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(stellar_data._session, "get", fake_get)
    return calls


def test_horizon_urls_default_and_override(monkeypatch):
    monkeypatch.delenv("HORIZON_URLS", raising=False)
    assert stellar_data.horizon_urls() == ["https://horizon.stellar.org"]
    monkeypatch.setenv("HORIZON_URLS", " https://a.example/v1/KEY/ , ,https://b.example")
    assert stellar_data.horizon_urls() == ["https://a.example/v1/KEY", "https://b.example"]
    monkeypatch.setenv("HORIZON_URLS", " , ")
    assert stellar_data.horizon_urls() == ["https://horizon.stellar.org"]


@pytest.mark.parametrize("failure", [
    requests.ConnectionError("down"),
    requests.Timeout("slow"),
    FakeResponse(status=503),
    FakeResponse(status=429),
], ids=["connection", "timeout", "5xx", "429"])
def test_horizon_get_falls_back_to_the_next_server(monkeypatch, failure):
    monkeypatch.setenv("HORIZON_URLS", "https://a.example,https://b.example")
    calls = scripted_get(monkeypatch, {"a.example": [failure], "b.example": [FakeResponse(LEDGERS)]})
    assert stellar_data.horizon_get("/ledgers", {}) == LEDGERS
    assert calls == ["a.example", "b.example"]


def test_horizon_get_does_not_retry_client_errors(monkeypatch):
    monkeypatch.setenv("HORIZON_URLS", "https://a.example,https://b.example")
    calls = scripted_get(monkeypatch, {"a.example": [FakeResponse(status=400)], "b.example": []})
    with pytest.raises(requests.HTTPError):
        stellar_data.horizon_get("/trade_aggregations", {})
    assert calls == ["a.example"]


def test_rate_limited_server_is_skipped_until_its_cooldown_ends(monkeypatch):
    monkeypatch.setenv("HORIZON_URLS", "https://a.example,https://b.example")
    clock = [100.0]
    monkeypatch.setattr(stellar_data.time, "monotonic", lambda: clock[0])
    calls = scripted_get(monkeypatch, {
        "a.example": [FakeResponse(status=429, headers={"Retry-After": "10"}), FakeResponse(LEDGERS)],
        "b.example": [FakeResponse(LEDGERS), FakeResponse(LEDGERS)],
    })
    stellar_data.horizon_get("/ledgers", {})
    clock[0] = 109.0
    stellar_data.horizon_get("/ledgers", {})  # a.example is still cooling down
    clock[0] = 111.0
    stellar_data.horizon_get("/ledgers", {})  # cooldown over: back to the first server
    assert calls == ["a.example", "b.example", "b.example", "a.example"]


def test_rate_limit_cooldown_is_capped(monkeypatch):
    monkeypatch.setenv("HORIZON_URLS", "https://a.example")
    clock = [0.0]
    monkeypatch.setattr(stellar_data.time, "monotonic", lambda: clock[0])
    scripted_get(monkeypatch, {"a.example": [FakeResponse(status=429, headers={"Retry-After": "86400"}),
                                             FakeResponse(LEDGERS)]})
    with pytest.raises(stellar_data.HorizonUnavailable):
        stellar_data.horizon_get("/ledgers", {})
    clock[0] = stellar_data.RATE_LIMIT_COOLDOWN_SECONDS + 1
    assert stellar_data.horizon_get("/ledgers", {}) == LEDGERS


def test_all_servers_failing_is_reported_as_unavailable(monkeypatch):
    monkeypatch.setenv("HORIZON_URLS", "https://a.example,https://b.example")
    scripted_get(monkeypatch, {"a.example": [FakeResponse(status=500)] * 2,
                               "b.example": [requests.ConnectionError("down")] * 2})
    asset = stellar_data.SUPPORTED_ASSETS["AQUA"]
    assert stellar_data.market_summary(asset)["note"] == stellar_data.FETCH_FAILED_NOTE
    with pytest.raises(stellar_data.HorizonUnavailable, match="a.example: HTTP 500; b.example: ConnectionError"):
        stellar_data.horizon_get("/ledgers", {})
