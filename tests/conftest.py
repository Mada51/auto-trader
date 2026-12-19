from __future__ import annotations

from datetime import datetime

import pytest

from auto_trader.brokers.mock import MockBroker
from auto_trader.config.settings import RiskSettings
from auto_trader.core.clock import KST, FixedClock
from auto_trader.order.gateway import OrderGateway
from auto_trader.risk.manager import RiskManager

SAMSUNG = "005930"
KAKAO = "035720"


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(datetime(2026, 12, 21, 9, 0, tzinfo=KST))


@pytest.fixture
def risk_settings() -> RiskSettings:
    return RiskSettings(
        daily_loss_limit_krw=500_000,
        max_symbol_weight=0.2,
        max_gross_exposure=0.8,
        max_order_value_krw=3_000_000,
        max_orders_per_minute=3,
    )


@pytest.fixture
def broker(clock: FixedClock) -> MockBroker:
    return MockBroker(cash=10_000_000, prices={SAMSUNG: 70_000, KAKAO: 40_000}, clock=clock)


@pytest.fixture
def risk(risk_settings: RiskSettings, clock: FixedClock) -> RiskManager:
    return RiskManager(risk_settings, clock)


@pytest.fixture
def gateway(broker: MockBroker, risk: RiskManager) -> OrderGateway:
    return OrderGateway(broker, risk)
