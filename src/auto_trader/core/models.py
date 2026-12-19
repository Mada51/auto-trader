"""브로커·전략·리스크가 공유하는 도메인 모델.

국내주식 가격은 원 단위 정수, 수량은 주 단위 정수로 다룬다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


class OrderType(StrEnum):
    LIMIT = "limit"
    MARKET = "market"


class OrderStatus(StrEnum):
    ACCEPTED = "accepted"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


@dataclass(frozen=True, slots=True)
class OrderRequest:
    symbol: str
    side: Side
    quantity: int
    order_type: OrderType = OrderType.LIMIT
    limit_price: int | None = None

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise ValueError("quantity must be positive")
        if self.order_type is OrderType.LIMIT and self.limit_price is None:
            raise ValueError("limit order requires limit_price")
        if self.order_type is OrderType.MARKET and self.limit_price is not None:
            raise ValueError("market order must not have limit_price")
        if self.limit_price is not None and self.limit_price <= 0:
            raise ValueError("limit_price must be positive")


@dataclass(frozen=True, slots=True)
class OrderAck:
    order_id: str
    request: OrderRequest
    status: OrderStatus
    accepted_at: datetime


@dataclass(frozen=True, slots=True)
class Quote:
    symbol: str
    price: int
    upper_limit: int
    lower_limit: int
    timestamp: datetime


@dataclass(frozen=True, slots=True)
class Position:
    symbol: str
    quantity: int
    avg_price: int
    last_price: int

    @property
    def market_value(self) -> int:
        return self.quantity * self.last_price


@dataclass(frozen=True, slots=True)
class AccountSnapshot:
    cash: int
    positions: dict[str, Position] = field(default_factory=dict)

    @property
    def positions_value(self) -> int:
        return sum(p.market_value for p in self.positions.values())

    @property
    def equity(self) -> int:
        return self.cash + self.positions_value

    def position_value(self, symbol: str) -> int:
        pos = self.positions.get(symbol)
        return pos.market_value if pos else 0


@dataclass(frozen=True, slots=True)
class Execution:
    execution_id: str
    order_id: str
    symbol: str
    side: Side
    quantity: int
    price: int
    executed_at: datetime
