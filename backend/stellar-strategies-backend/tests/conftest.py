import pytest

from src import stellar_data
from src.main import app
from src.stellar_data import DAY_MS, Candle

NOW_MS = 1_800_000_000_000  # a fixed "now" so tests don't depend on the clock
TODAY = NOW_MS // DAY_MS


def daily(closes, volume=1_000.0, last_day=TODAY, skip=()):
    """Daily candles ending on `last_day`, one per close, omitting the indexes in `skip`."""
    first_day = last_day - len(closes) + 1
    return [
        Candle(timestamp_ms=(first_day + i) * DAY_MS, open=close, high=close, low=close, close=close, usd_volume=volume)
        for i, close in enumerate(closes)
        if i not in skip
    ]


def zigzag(start, up, down, days):
    """Closes that alternately rise by `up` and fall by `down` (fractions)."""
    closes = [start]
    for i in range(days - 1):
        closes.append(closes[-1] * (1 + (up if i % 2 == 0 else -down)))
    return closes


@pytest.fixture(autouse=True)
def empty_cache():
    stellar_data.cache.clear()
    stellar_data._cooldown_until.clear()
    yield
    stellar_data.cache.clear()
    stellar_data._cooldown_until.clear()


@pytest.fixture
def client():
    return app.test_client()
