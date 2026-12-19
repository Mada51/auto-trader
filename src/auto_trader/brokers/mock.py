"""메모리 기반 가짜 브로커. 테스트용이며 실제 네트워크를 쓰지 않는다.

- 지정가 주문은 지정가에, 시장가 주문은 현재가에 즉시 전량 체결된다.
- 수수료·세금·슬리피지는 반영하지 않는다 (백테스트 엔진에서 별도로 다룬다).
"""

from __future__ import annotations

import itertools
from dataclasses import replace
from datetime import datetime

from auto_trader.brokers.base import Broker, BrokerError
from auto_trader.core.clock import Clock, SystemClock
from auto_trader.core.market import price_limits
from auto_trader.core.models import (
    AccountSnapshot,
    Execution,
    OrderAck,
    OrderRequest,
    OrderStatus,
    OrderType,
    Position,
    Quote,
    Side,
)


class MockBroker(Broker):
    name = "mock"

    def __init__(
        self,
        *,
        cash: int,
        prices: dict[str, int] | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._cash = cash
        self._prices: dict[str, int] = dict(prices or {})
        self._base_prices: dict[str, int] = dict(self._prices)
        self._positions: dict[str, Position] = {}
        self._executions: list[Execution] = []
        self._clock = clock or SystemClock()
        self._ids = itertools.count(1)
        self.authenticated = False
        self.placed_orders: list[OrderRequest] = []

    def set_price(self, symbol: str, price: int) -> None:
        self._prices[symbol] = price
        self._base_prices.setdefault(symbol, price)
        pos = self._positions.get(symbol)
        if pos:
            self._positions[symbol] = replace(pos, last_price=price)

    async def authenticate(self) -> None:
        self.authenticated = True

    async def get_quote(self, symbol: str) -> Quote:
        price = self._price(symbol)
        lower, upper = price_limits(self._base_prices[symbol])
        return Quote(symbol, price, upper, lower, self._clock.now())

    async def place_order(self, order: OrderRequest) -> OrderAck:
        self.placed_orders.append(order)
        price = order.limit_price
        if order.order_type is OrderType.MARKET or price is None:
            price = self._price(order.symbol)
        self._fill(order, price)
        order_id = f"M{next(self._ids):06d}"
        now = self._clock.now()
        self._executions.append(
            Execution(
                f"E{order_id}", order_id, order.symbol, order.side, order.quantity, price, now
            )
        )
        return OrderAck(order_id, order, OrderStatus.FILLED, now)

    async def cancel_order(self, order_id: str) -> None:
        raise BrokerError(f"order {order_id} already filled")

    async def get_account(self) -> AccountSnapshot:
        return AccountSnapshot(cash=self._cash, positions=dict(self._positions))

    async def get_executions(self, since: datetime | None = None) -> list[Execution]:
        return [e for e in self._executions if since is None or e.executed_at >= since]

    def _price(self, symbol: str) -> int:
        try:
            return self._prices[symbol]
        except KeyError:
            raise BrokerError(f"unknown symbol: {symbol}") from None

    def _fill(self, order: OrderRequest, price: int) -> None:
        amount = price * order.quantity
        last = self._prices.get(order.symbol, price)
        pos = self._positions.get(order.symbol)
        if order.side is Side.BUY:
            if amount > self._cash:
                raise BrokerError("insufficient cash")
            self._cash -= amount
            qty = (pos.quantity if pos else 0) + order.quantity
            cost = (pos.quantity * pos.avg_price if pos else 0) + amount
            self._positions[order.symbol] = Position(order.symbol, qty, cost // qty, last)
        else:
            if pos is None or order.quantity > pos.quantity:
                raise BrokerError("insufficient position")
            self._cash += amount
            remaining = pos.quantity - order.quantity
            if remaining:
                self._positions[order.symbol] = replace(pos, quantity=remaining)
            else:
                del self._positions[order.symbol]
