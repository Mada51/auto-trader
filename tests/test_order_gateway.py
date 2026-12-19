from __future__ import annotations

import asyncio

import pytest

from auto_trader.brokers.mock import MockBroker
from auto_trader.core.models import OrderRequest, OrderStatus, OrderType, Side
from auto_trader.order import OrderGateway, OrderRejectedError
from auto_trader.risk import RiskManager, RiskViolation
from tests.conftest import KAKAO, SAMSUNG


async def test_submit_approved_order(gateway: OrderGateway, broker: MockBroker) -> None:
    ack = await gateway.submit(OrderRequest(SAMSUNG, Side.BUY, 10, OrderType.LIMIT, 70_000))
    assert ack.status is OrderStatus.FILLED
    account = await broker.get_account()
    assert account.positions[SAMSUNG].quantity == 10
    assert account.cash == 10_000_000 - 700_000
    assert len(await broker.get_executions()) == 1


async def test_rejected_order_never_reaches_broker(
    gateway: OrderGateway, broker: MockBroker
) -> None:
    with pytest.raises(OrderRejectedError) as exc:
        await gateway.submit(OrderRequest(SAMSUNG, Side.BUY, 100, OrderType.LIMIT, 70_000))
    assert RiskViolation.MAX_ORDER_VALUE in exc.value.decision.violations
    assert broker.placed_orders == []


async def test_kill_switch_blocks_everything(
    gateway: OrderGateway, broker: MockBroker, risk: RiskManager
) -> None:
    await gateway.submit(OrderRequest(SAMSUNG, Side.BUY, 10, OrderType.LIMIT, 70_000))
    risk.kill_switch.engage("manual")
    with pytest.raises(OrderRejectedError, match="kill_switch"):
        await gateway.submit(OrderRequest(SAMSUNG, Side.SELL, 10, OrderType.LIMIT, 70_000))
    assert len(broker.placed_orders) == 1


async def test_price_drop_trips_daily_loss(
    gateway: OrderGateway, broker: MockBroker, risk: RiskManager
) -> None:
    risk.start_day(await broker.get_account())
    await gateway.submit(OrderRequest(SAMSUNG, Side.BUY, 28, OrderType.LIMIT, 70_000))
    broker.set_price(SAMSUNG, 50_000)  # 28주 * -20,000 = -560,000 (한도 500,000)
    with pytest.raises(OrderRejectedError, match="kill_switch"):
        await gateway.submit(OrderRequest(KAKAO, Side.BUY, 1, OrderType.LIMIT, 40_000))
    assert risk.kill_switch.engaged


async def test_concurrent_submits_respect_limits(gateway: OrderGateway, broker: MockBroker) -> None:
    # 종목 비중 한도 20% = 2,000,000. 15주(1,050,000) 주문 3건을 동시에 보낸다.
    orders = [OrderRequest(SAMSUNG, Side.BUY, 15, OrderType.LIMIT, 70_000) for _ in range(3)]
    results = await asyncio.gather(*(gateway.submit(o) for o in orders), return_exceptions=True)
    accepted = [r for r in results if not isinstance(r, BaseException)]
    # 검증이 직렬화되므로 두 번째부터는 누적 2,100,000 > 2,000,000 으로 거부되어야 한다
    assert len(accepted) == 1
    assert len(broker.placed_orders) == 1
