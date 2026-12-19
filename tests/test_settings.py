from __future__ import annotations

from pathlib import Path

import pytest

from auto_trader.brokers import create_broker
from auto_trader.brokers.kis import KisBroker
from auto_trader.config.settings import (
    BrokerName,
    ConfigError,
    Secret,
    Settings,
    TradingEnv,
    ensure_paper_endpoint,
)

BASE_ENV = {
    "TRADING_ENV": "paper",
    "BROKER": "kis",
    "KIS_BASE_URL": "https://openapivts.koreainvestment.com:29443",
    "KIS_APP_KEY": "dummy-key",
    "KIS_APP_SECRET": "dummy-secret",
    "KIS_ACCOUNT_NO": "00000000-01",
    "KILL_SWITCH_FILE": "var/KILL_SWITCH",
    "RISK_MAX_ORDERS_PER_MINUTE": "10",
}


def test_from_env_paper() -> None:
    s = Settings.from_env(BASE_ENV)
    assert s.trading_env is TradingEnv.PAPER
    assert s.broker is BrokerName.KIS
    assert s.credentials.app_key.get() == "dummy-key"
    assert s.kill_switch_file == Path("var/KILL_SWITCH")
    assert s.risk.max_orders_per_minute == 10


def test_live_env_refused() -> None:
    with pytest.raises(ConfigError, match="paper"):
        Settings.from_env({**BASE_ENV, "TRADING_ENV": "live"})


@pytest.mark.parametrize(
    "url",
    [
        "https://openapi.koreainvestment.com:9443",
        "https://api.kiwoom.com",
        "wss://API.KIWOOM.COM:10000",
    ],
)
def test_live_endpoint_refused(url: str) -> None:
    with pytest.raises(ConfigError, match="live"):
        ensure_paper_endpoint(url)


def test_plain_http_refused() -> None:
    with pytest.raises(ConfigError, match="https"):
        ensure_paper_endpoint("http://mockapi.kiwoom.com")


def test_unknown_broker_refused() -> None:
    with pytest.raises(ConfigError, match="BROKER"):
        Settings.from_env({**BASE_ENV, "BROKER": "nh"})


def test_bad_risk_value_refused() -> None:
    with pytest.raises(ConfigError, match="max_symbol_weight"):
        Settings.from_env({**BASE_ENV, "RISK_MAX_SYMBOL_WEIGHT": "1.5"})


def test_secrets_never_in_repr() -> None:
    s = Settings.from_env(BASE_ENV)
    text = repr(s)
    assert "dummy-key" not in text
    assert "dummy-secret" not in text
    assert "00000000-01" not in text
    assert repr(Secret("x")) == "Secret('***')"


def test_factory_builds_stub_adapter() -> None:
    broker = create_broker(Settings.from_env(BASE_ENV))
    assert isinstance(broker, KisBroker)


def test_stub_requires_credentials() -> None:
    s = Settings.from_env({**BASE_ENV, "KIS_APP_KEY": ""})
    with pytest.raises(ConfigError, match="app_key"):
        create_broker(s)


async def test_stub_not_implemented() -> None:
    broker = create_broker(Settings.from_env(BASE_ENV))
    with pytest.raises(NotImplementedError):
        await broker.authenticate()
